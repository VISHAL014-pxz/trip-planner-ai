"""SQLite database repository for SmartTrip AI."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from models.schemas import AgentTraceEntry, TripPlanResult, TripSummary


class TripDatabase:
    """Manages trip history and agent execution trace logs in SQLite."""

    def __init__(self, db_path: Path | str) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_db()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_db(self) -> None:
        """Create database tables and indexes if they do not exist."""
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS trips (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    origin TEXT NOT NULL,
                    destination TEXT NOT NULL,
                    start_date TEXT NOT NULL,
                    num_days INTEGER NOT NULL,
                    num_travellers INTEGER NOT NULL,
                    budget_inr REAL NOT NULL,
                    estimated_cost_inr REAL NOT NULL,
                    preferences_json TEXT NOT NULL,
                    transport_preference TEXT NOT NULL,
                    coordinator_status TEXT NOT NULL,
                    revisions_count INTEGER NOT NULL DEFAULT 0,
                    plan_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS agent_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    trip_id INTEGER NOT NULL,
                    pass_number INTEGER NOT NULL,
                    agent_name TEXT NOT NULL,
                    status TEXT NOT NULL,
                    duration_ms INTEGER NOT NULL,
                    summary TEXT NOT NULL,
                    details_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (trip_id) REFERENCES trips(id) ON DELETE CASCADE
                );
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_trips_created_at ON trips(created_at DESC);"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_agent_logs_trip_id ON agent_logs(trip_id);"
            )

    def save_trip(self, plan: TripPlanResult) -> int:
        """Persist a complete trip plan and its agent execution logs, returning trip_id."""
        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO trips (
                    origin, destination, start_date, num_days, num_travellers,
                    budget_inr, estimated_cost_inr, preferences_json,
                    transport_preference, coordinator_status, revisions_count,
                    plan_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    plan.request.origin,
                    plan.request.destination,
                    plan.request.start_date,
                    plan.request.num_days,
                    plan.request.num_travellers,
                    plan.request.total_budget_inr,
                    plan.budget.estimated_total_inr,
                    json.dumps(plan.request.preferences),
                    plan.request.transport_preference,
                    plan.coordinator_status,
                    plan.revisions_performed,
                    plan.model_dump_json(),
                    plan.created_at,
                ),
            )
            trip_id = int(cursor.lastrowid)

            for trace in plan.agent_traces:
                conn.execute(
                    """
                    INSERT INTO agent_logs (
                        trip_id, pass_number, agent_name, status,
                        duration_ms, summary, details_json, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        trip_id,
                        trace.pass_number,
                        trace.agent_name,
                        trace.status,
                        trace.duration_ms,
                        trace.summary,
                        json.dumps(trace.details),
                        trace.timestamp,
                    ),
                )

        return trip_id

    def get_trip(self, trip_id: int) -> TripPlanResult | None:
        """Fetch a full TripPlanResult by ID."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id, plan_json FROM trips WHERE id = ?;", (trip_id,)
            ).fetchone()
            if row is None:
                return None
            plan = TripPlanResult.model_validate_json(row["plan_json"])
            plan.trip_id = int(row["id"])
            return plan

    def list_trips(self, search_query: str = "", limit: int = 100) -> list[TripSummary]:
        """List saved trips ordered newest-first, optionally filtered by destination or origin."""
        query = search_query.strip()
        with self._connect() as conn:
            if query:
                pattern = f"%{query}%"
                rows = conn.execute(
                    """
                    SELECT id, origin, destination, start_date, num_days, num_travellers,
                           budget_inr, estimated_cost_inr, preferences_json,
                           transport_preference, coordinator_status, revisions_count, created_at
                    FROM trips
                    WHERE destination LIKE ? OR origin LIKE ?
                    ORDER BY id DESC
                    LIMIT ?;
                    """,
                    (pattern, pattern, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT id, origin, destination, start_date, num_days, num_travellers,
                           budget_inr, estimated_cost_inr, preferences_json,
                           transport_preference, coordinator_status, revisions_count, created_at
                    FROM trips
                    ORDER BY id DESC
                    LIMIT ?;
                    """,
                    (limit,),
                ).fetchall()

        summaries: list[TripSummary] = []
        for row in rows:
            summaries.append(
                TripSummary(
                    id=int(row["id"]),
                    origin=row["origin"],
                    destination=row["destination"],
                    start_date=row["start_date"],
                    num_days=int(row["num_days"]),
                    num_travellers=int(row["num_travellers"]),
                    budget_inr=float(row["budget_inr"]),
                    estimated_cost_inr=float(row["estimated_cost_inr"]),
                    transport_preference=row["transport_preference"],
                    preferences=json.loads(row["preferences_json"]),
                    coordinator_status=row["coordinator_status"],
                    revisions_count=int(row["revisions_count"]),
                    created_at=row["created_at"],
                )
            )
        return summaries

    def get_agent_logs(self, trip_id: int) -> list[AgentTraceEntry]:
        """Load stored agent execution trace entries for a saved trip."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT pass_number, agent_name, status, duration_ms, summary, details_json, created_at
                FROM agent_logs
                WHERE trip_id = ?
                ORDER BY id ASC;
                """,
                (trip_id,),
            ).fetchall()

        return [
            AgentTraceEntry(
                pass_number=int(row["pass_number"]),
                agent_name=row["agent_name"],
                status=row["status"],
                duration_ms=int(row["duration_ms"]),
                summary=row["summary"],
                details=json.loads(row["details_json"]),
                timestamp=row["created_at"],
            )
            for row in rows
        ]

    def delete_trip(self, trip_id: int) -> bool:
        """Delete a saved trip and its cascaded agent logs."""
        with self._connect() as conn:
            cursor = conn.execute("DELETE FROM trips WHERE id = ?;", (trip_id,))
            return cursor.rowcount > 0

    def get_stats(self) -> dict[str, float | int]:
        """Aggregate dashboard summary statistics across saved trips."""
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT
                    COUNT(*) AS total_trips,
                    COUNT(DISTINCT LOWER(destination)) AS unique_destinations,
                    COALESCE(AVG(budget_inr), 0.0) AS avg_budget_inr,
                    COALESCE(SUM(CASE WHEN estimated_cost_inr <= budget_inr THEN 1 ELSE 0 END), 0) AS within_budget_count
                FROM trips;
                """
            ).fetchone()

        return {
            "total_trips": int(row["total_trips"]),
            "unique_destinations": int(row["unique_destinations"]),
            "avg_budget_inr": round(float(row["avg_budget_inr"]), 2),
            "within_budget_count": int(row["within_budget_count"]),
        }
