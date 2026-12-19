"""API endpoint tests for SmartTrip AI FastAPI adapter."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

import api_server
from database.db import TripDatabase
from tests.fixtures import make_sample_plan


def test_health_and_agents_endpoints(tmp_path: Path, monkeypatch) -> None:
    db_path = tmp_path / "test_api.db"
    db = TripDatabase(db_path)
    monkeypatch.setattr(api_server, "_get_db", lambda: db)

    client = TestClient(api_server.app)

    health = client.get("/api/v1/health")
    assert health.status_code == 200
    body = health.json()
    assert body["database"] == "connected"
    assert "default_model" in body

    agents = client.get("/api/v1/agents/status")
    assert agents.status_code == 200
    agent_list = agents.json()["agents"]
    assert len(agent_list) == 5
    assert all(a["implemented"] is True for a in agent_list)

    gemini_cfg = client.get("/api/v1/settings/gemini")
    assert gemini_cfg.status_code == 200
    assert "supported_models" in gemini_cfg.json()


def test_trips_crud_and_export(tmp_path: Path, monkeypatch) -> None:
    db_path = tmp_path / "test_trips.db"
    db = TripDatabase(db_path)
    sample = make_sample_plan()
    trip_id = db.save_trip(sample)
    monkeypatch.setattr(api_server, "_get_db", lambda: db)

    client = TestClient(api_server.app)

    listing = client.get("/api/v1/trips")
    assert listing.status_code == 200
    trips = listing.json()["trips"]
    assert len(trips) == 1
    assert trips[0]["id"] == trip_id

    detail = client.get(f"/api/v1/trips/{trip_id}")
    assert detail.status_code == 200
    assert detail.json()["itinerary"]["trip_title"] == sample.itinerary.trip_title

    md_export = client.get(f"/api/v1/trips/{trip_id}/export?format=md")
    assert md_export.status_code == 200
    assert sample.itinerary.trip_title in md_export.text

    json_export = client.get(f"/api/v1/trips/{trip_id}/export?format=json")
    assert json_export.status_code == 200

    deleted = client.delete(f"/api/v1/trips/{trip_id}")
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] is True

    missing = client.get(f"/api/v1/trips/{trip_id}")
    assert missing.status_code == 404
