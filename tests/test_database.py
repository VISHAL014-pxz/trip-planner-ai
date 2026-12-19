"""Tests for SQLite database persistence and trip history CRUD."""

from __future__ import annotations

from pathlib import Path

from database.db import TripDatabase
from tests.fixtures import make_sample_plan


def test_save_get_list_stats_and_delete(tmp_path: Path) -> None:
    db_file = tmp_path / "test_smarttrip.db"
    db = TripDatabase(db_file)

    plan1 = make_sample_plan(budget_inr=30000.0, estimated_total_inr=25000.0)
    plan2 = make_sample_plan(budget_inr=20000.0, estimated_total_inr=24000.0)
    plan2.request.destination = "Goa"
    plan2.coordinator_status = "Budget Advisory"

    id1 = db.save_trip(plan1)
    id2 = db.save_trip(plan2)
    assert id1 > 0
    assert id2 > id1

    loaded = db.get_trip(id1)
    assert loaded is not None
    assert loaded.trip_id == id1
    assert loaded.request.destination == "Jaipur"
    assert len(loaded.agent_traces) == 2

    logs = db.get_agent_logs(id1)
    assert len(logs) == 2
    assert logs[0].agent_name == "Research Agent"

    all_trips = db.list_trips()
    assert len(all_trips) == 2
    assert all_trips[0].id == id2  # Newest first

    filtered = db.list_trips(search_query="Jaipur")
    assert len(filtered) == 1
    assert filtered[0].id == id1

    stats = db.get_stats()
    assert stats["total_trips"] == 2
    assert stats["unique_destinations"] == 2
    assert stats["within_budget_count"] == 1

    assert db.delete_trip(id1) is True
    assert db.get_trip(id1) is None
    assert db.get_agent_logs(id1) == []
    assert db.delete_trip(9999) is False
