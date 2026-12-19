"""FastAPI adapter exposing SmartTrip AI's multi-agent backend to the TripMind AI frontend."""

from __future__ import annotations

import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from agents.coordinator_agent import CoordinatorAgent
from config import SUPPORTED_GEMINI_MODELS, load_config
from database.db import TripDatabase
from models.schemas import TripPlanResult, TripRequest
from services.export_service import trip_to_json, trip_to_markdown
from services.gemini_service import GeminiService

app = FastAPI(
    title="SmartTrip AI × TripMind API",
    version="1.0.0",
    description="REST API wrapping SmartTrip AI's 5-agent travel planner and SQLite persistence.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class GeminiTestRequest(BaseModel):
    model: str | None = None
    api_key: str | None = None


class PlanTripPayload(BaseModel):
    request: TripRequest
    model: str | None = None
    api_key: str | None = None


class JobEvent(BaseModel):
    timestamp: str
    stage: str
    message: str


class JobState(BaseModel):
    job_id: str
    status: str = "running"  # running | completed | failed
    current_stage: str = "Research Agent"
    message: str = "Initializing multi-agent pipeline..."
    progress_pct: int = 5
    events: list[JobEvent] = Field(default_factory=list)
    trip_id: int | None = None
    error: str | None = None


_jobs_lock = threading.Lock()
_jobs: dict[str, JobState] = {}
_latest_job_id: str | None = None

_STAGE_PROGRESS = {
    "Research Agent": 20,
    "Budget Agent": 40,
    "Itinerary Agent": 65,
    "Route Agent": 82,
    "AI Coordinator Agent": 95,
}


def _get_db() -> TripDatabase:
    cfg = load_config()
    return TripDatabase(cfg.database_path)


@app.get("/api/v1/health")
def health_check() -> dict[str, Any]:
    cfg = load_config()
    db_status = "connected"
    try:
        db = TripDatabase(cfg.database_path)
        db.list_trips(limit=1)
    except Exception:
        db_status = "error"

    return {
        "status": "ok" if db_status == "connected" else "degraded",
        "database": db_status,
        "has_api_key": cfg.has_valid_api_key_format,
        "default_model": cfg.gemini_model,
    }


@app.get("/api/v1/settings/gemini")
def get_gemini_settings() -> dict[str, Any]:
    cfg = load_config()
    return {
        "default_model": cfg.gemini_model,
        "supported_models": SUPPORTED_GEMINI_MODELS,
        "has_env_key": cfg.has_valid_api_key_format,
    }


@app.post("/api/v1/settings/gemini/test")
def test_gemini_connection(payload: GeminiTestRequest) -> dict[str, Any]:
    cfg = load_config(
        override_api_key=(payload.api_key or "").strip() or None,
        override_model=(payload.model or "").strip() or None,
    )
    svc = GeminiService(api_key=cfg.gemini_api_key, model=cfg.gemini_model)
    ok, msg, resolved_model, available = svc.test_connection_detailed()
    return {
        "ok": ok,
        "message": msg,
        "resolved_model": resolved_model,
        "available_models": available,
    }


@app.get("/api/v1/agents/status")
def get_agents_status() -> dict[str, Any]:
    with _jobs_lock:
        active_job = _jobs.get(_latest_job_id) if _latest_job_id else None

    agent_defs = [
        ("research", "Research Agent", "Researches attractions, dining, seasonal weather, and local tips."),
        ("budget", "Budget Agent", "Calculates realistic INR budgets across transport, stay, food & activities."),
        ("itinerary", "Itinerary Agent", "Designs a day-wise time-slotted schedule clustered by neighborhood."),
        ("route", "Route Agent", "Optimizes daily stop order with Haversine math and map routing."),
        ("coordinator", "AI Coordinator Agent", "Audits budget & schedule quality and triggers regeneration if needed."),
    ]

    agents_out: list[dict[str, Any]] = []
    for agent_id, name, purpose in agent_defs:
        status = "Idle"
        current_task: str | None = None
        if active_job and active_job.status == "running":
            if active_job.current_stage == name:
                status = "Running"
                current_task = active_job.message
            else:
                completed_stages = {e.stage for e in active_job.events}
                if name in completed_stages:
                    status = "Completed"
        elif active_job and active_job.status == "completed":
            status = "Completed"
        elif active_job and active_job.status == "failed" and active_job.current_stage == name:
            status = "Failed"
            current_task = active_job.error

        agents_out.append(
            {
                "id": agent_id,
                "name": name,
                "purpose": purpose,
                "status": status,
                "implemented": True,
                "current_task": current_task,
                "duration_ms": None,
            }
        )

    return {"agents": agents_out}


def _run_planning_job(job_id: str, payload: PlanTripPayload) -> None:
    cfg = load_config(
        override_api_key=(payload.api_key or "").strip() or None,
        override_model=(payload.model or "").strip() or None,
    )
    db = TripDatabase(cfg.database_path)
    gemini = GeminiService(
        api_key=cfg.gemini_api_key,
        model=cfg.gemini_model,
        cache_path=cfg.database_path.parent / "gemini_cache.db",
    )
    coordinator = CoordinatorAgent(gemini=gemini, max_revisions=cfg.max_coordinator_revisions)

    def on_progress(stage: str, msg: str) -> None:
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with _jobs_lock:
            job = _jobs.get(job_id)
            if job is None:
                return
            job.current_stage = stage
            job.message = msg
            job.progress_pct = max(job.progress_pct, _STAGE_PROGRESS.get(stage, job.progress_pct))
            job.events.append(JobEvent(timestamp=now, stage=stage, message=msg))

    try:
        plan = coordinator.run(payload.request, progress_callback=on_progress)
        trip_id = db.save_trip(plan)
        with _jobs_lock:
            job = _jobs.get(job_id)
            if job:
                job.status = "completed"
                job.progress_pct = 100
                job.trip_id = trip_id
                job.message = "Itinerary generated and saved."
    except Exception as exc:
        with _jobs_lock:
            job = _jobs.get(job_id)
            if job:
                job.status = "failed"
                job.error = str(exc)
                job.message = f"Planning failed: {exc}"


@app.post("/api/v1/trips/plan")
def start_plan_trip(payload: PlanTripPayload) -> dict[str, str]:
    global _latest_job_id
    job_id = str(uuid.uuid4())
    with _jobs_lock:
        _jobs[job_id] = JobState(job_id=job_id)
        _latest_job_id = job_id

    thread = threading.Thread(target=_run_planning_job, args=(job_id, payload), daemon=True)
    thread.start()
    return {"job_id": job_id}


@app.get("/api/v1/trips/jobs/{job_id}")
def get_plan_job(job_id: str) -> JobState:
    with _jobs_lock:
        job = _jobs.get(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Planning job not found.")
        return job


@app.get("/api/v1/trips")
def list_trips(q: str = Query(default=""), limit: int = Query(default=100, ge=1, le=500)) -> dict[str, Any]:
    db = _get_db()
    trips = db.list_trips(search_query=q, limit=limit)
    return {"trips": [t.model_dump() for t in trips]}


@app.get("/api/v1/trips/{trip_id}")
def get_trip(trip_id: int) -> TripPlanResult:
    db = _get_db()
    plan = db.get_trip(trip_id)
    if plan is None:
        raise HTTPException(status_code=404, detail=f"Trip {trip_id} not found.")
    return plan


@app.delete("/api/v1/trips/{trip_id}")
def delete_trip(trip_id: int) -> dict[str, bool]:
    db = _get_db()
    deleted = db.delete_trip(trip_id)
    if not deleted:
        raise HTTPException(status_code=404, detail=f"Trip {trip_id} not found.")
    return {"deleted": True}


@app.get("/api/v1/trips/{trip_id}/export")
def export_trip(trip_id: int, format: str = Query(default="md", pattern="^(md|json)$")) -> Response:
    db = _get_db()
    plan = db.get_trip(trip_id)
    if plan is None:
        raise HTTPException(status_code=404, detail=f"Trip {trip_id} not found.")

    if format == "json":
        return Response(
            content=trip_to_json(plan),
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="smarttrip-{trip_id}.json"'},
        )
    return PlainTextResponse(
        content=trip_to_markdown(plan),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="smarttrip-{trip_id}.md"'},
    )


_FRONTEND_DIST = Path(__file__).resolve().parent / "frontend" / "dist"
if _FRONTEND_DIST.is_dir():
    app.mount("/", StaticFiles(directory=str(_FRONTEND_DIST), html=True), name="frontend")
