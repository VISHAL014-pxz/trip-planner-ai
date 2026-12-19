"""UI smoke tests for SmartTrip AI using Streamlit's AppTest harness."""

from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

from database.db import TripDatabase
from tests.fixtures import make_sample_plan


def test_streamlit_app_renders_all_views_cleanly(tmp_path: Path, monkeypatch) -> None:
    db_path = tmp_path / "ui_test.db"
    monkeypatch.setenv("SMARTTRIP_ENV_PATH", str(tmp_path / "nonexistent.env"))
    monkeypatch.setenv("DATABASE_PATH", str(db_path))
    monkeypatch.setenv("GEMINI_API_KEY", "")

    # Pre-seed SQLite with a complete sample trip so Dashboard & History render real records
    db = TripDatabase(db_path)
    trip_id = db.save_trip(make_sample_plan())

    app_file = Path(__file__).resolve().parent.parent / "app.py"
    at = AppTest.from_file(str(app_file), default_timeout=25)
    at.run()
    assert not at.exception

    # 1. Home page renders hero and metrics
    assert any("SmartTrip AI" in h.value for h in at.markdown)

    # 2. Click Plan a New Trip CTA button to jump to Plan Trip
    plan_btn = next(b for b in at.button if b.key == "cta_plan_trip")
    plan_btn.click().run()
    assert not at.exception
    assert at.session_state["current_page"] == "Plan Trip"
    assert any("Plan a New Trip" in t.value for t in at.title)

    # 3. Navigate to Trip Dashboard with active trip loaded
    loaded = db.get_trip(trip_id)
    at.session_state["active_trip"] = loaded
    at.session_state["active_trip_id"] = trip_id
    at.session_state["current_page"] = "Trip Dashboard"
    at.run()
    assert not at.exception

    # Switch map view mode to Origin -> Destination Corridor
    map_radio = next(r for r in at.radio if r.key == "map_view_mode")
    map_radio.set_value("Origin → Destination Corridor").run()
    assert not at.exception

    # 4. Navigate to Trip History
    at.session_state["current_page"] = "Trip History"
    at.run()
    assert not at.exception
    assert any("Trip History" in t.value for t in at.title)
    assert any("Jaipur" in h.value for h in at.markdown)
