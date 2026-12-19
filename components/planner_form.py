"""Travel planning form component with live multi-agent orchestration."""

from __future__ import annotations

from datetime import date, timedelta

import streamlit as st

from agents.coordinator_agent import CoordinatorAgent
from components.styles import format_inr
from config import AppConfig
from database.db import TripDatabase
from models.schemas import TripRequest
from services.gemini_service import (
    GeminiAuthError,
    GeminiConfigurationError,
    GeminiError,
    GeminiRateLimitError,
    GeminiResponseError,
    GeminiService,
    GeminiServiceError,
)
from services.geocoding_service import GeocodingService

PREFERENCE_OPTIONS = [
    "Heritage & Culture",
    "Food & Culinary",
    "Nature & Scenic",
    "Adventure & Outdoors",
    "Beaches & Relaxation",
    "Relaxation & Wellness",
    "Shopping & Markets",
    "Nightlife",
    "Photography",
    "Spiritual & Temples",
    "Family-Friendly",
]

TRANSPORT_OPTIONS = [
    "Flexible (Best Value)",
    "Train",
    "Flight",
    "Bus",
    "Cab / Private Car",
    "Self-Drive / Road Trip",
]

PACING_OPTIONS = ["Relaxed", "Balanced", "Packed"]


def render_planner_form(config: AppConfig, db: TripDatabase) -> None:
    """Render the SmartTrip AI user input form and execute the 5-agent workflow."""
    st.title("Plan a New Trip")
    st.caption(
        "Enter your journey parameters below. Five collaborative Gemini AI agents will research, "
        "budget, schedule, map, and audit your trip automatically."
    )

    if not config.has_valid_api_key_format:
        st.warning(
            "**Gemini API key not configured.** Add `GEMINI_API_KEY=...` to your `.env` file "
            "or paste a session key in the **Gemini API Settings** sidebar before generating a trip.",
            icon="🔑",
        )

    prefill = st.session_state.get("prefill_request", {})
    default_origin = prefill.get("origin", "Bengaluru")
    default_dest = prefill.get("destination", "Jaipur")
    default_days = int(prefill.get("num_days", 4))
    default_travellers = int(prefill.get("num_travellers", 2))
    default_budget = int(prefill.get("total_budget_inr", 35000))
    default_prefs = [p for p in prefill.get("preferences", ["Heritage & Culture", "Food & Culinary"]) if p in PREFERENCE_OPTIONS]
    if not default_prefs:
        default_prefs = ["Heritage & Culture", "Food & Culinary"]
    default_transport = prefill.get("transport_preference", "Train")
    if default_transport not in TRANSPORT_OPTIONS:
        default_transport = TRANSPORT_OPTIONS[0]
    default_pacing = prefill.get("pacing", "Balanced")
    if default_pacing not in PACING_OPTIONS:
        default_pacing = "Balanced"
    default_notes = prefill.get("extra_notes", "")

    raw_date = prefill.get("start_date")
    try:
        default_date = date.fromisoformat(raw_date) if raw_date else date.today() + timedelta(days=14)
    except ValueError:
        default_date = date.today() + timedelta(days=14)

    with st.form("trip_planner_form", border=True):
        col1, col2 = st.columns(2)
        with col1:
            origin = st.text_input(
                "Starting Location *",
                value=default_origin,
                placeholder="e.g., Bengaluru, Mumbai, New Delhi",
            )
            start_date = st.date_input(
                "Travel Start Date *",
                value=default_date,
                min_value=date.today(),
            )
            num_travellers = st.number_input(
                "Number of Travellers *",
                min_value=1,
                max_value=20,
                value=default_travellers,
                step=1,
            )
            transport_preference = st.selectbox(
                "Transport Preference *",
                options=TRANSPORT_OPTIONS,
                index=TRANSPORT_OPTIONS.index(default_transport),
            )

        with col2:
            destination = st.text_input(
                "Destination *",
                value=default_dest,
                placeholder="e.g., Jaipur, Goa, Munnar, Udaipur, Tokyo",
            )
            num_days = st.number_input(
                "Number of Days *",
                min_value=1,
                max_value=21,
                value=default_days,
                step=1,
            )
            total_budget_inr = st.number_input(
                "Total Budget in INR (₹) *",
                min_value=1000,
                max_value=10000000,
                value=default_budget,
                step=1000,
                help="Combined estimated budget for all travellers in Indian Rupees (INR).",
            )
            pacing = st.selectbox(
                "Daily Pacing",
                options=PACING_OPTIONS,
                index=PACING_OPTIONS.index(default_pacing),
            )

        preferences = st.multiselect(
            "Travel Preferences",
            options=PREFERENCE_OPTIONS,
            default=default_prefs,
            help="Select all interests the Research and Itinerary agents should prioritize.",
        )

        extra_notes = st.text_area(
            "Additional Notes or Constraints (Optional)",
            value=default_notes,
            placeholder="e.g., Vegetarian dining only, travelling with parents, prefer early morning sightseeing...",
            height=80,
        )

        submitted = st.form_submit_button(
            "Generate Travel Plan",
            type="primary",
            width="stretch",
        )

    st.caption(
        f"Current budget target preview: **{format_inr(total_budget_inr)}** "
        f"({format_inr(total_budget_inr / max(1, num_travellers))} per traveller · "
        f"{format_inr(total_budget_inr / max(1, num_days))} per day)."
    )

    if not submitted:
        return

    # Input validation
    if not origin.strip() or not destination.strip():
        st.error("Please enter both a starting location and a destination.")
        return
    if origin.strip().lower() == destination.strip().lower():
        st.warning("Starting location and destination are the same — planning a local staycation / city exploration.")

    try:
        trip_request = TripRequest(
            origin=origin.strip(),
            destination=destination.strip(),
            start_date=start_date.isoformat(),
            num_days=int(num_days),
            num_travellers=int(num_travellers),
            total_budget_inr=float(total_budget_inr),
            preferences=list(preferences) if preferences else ["General Sightseeing", "Local Food"],
            transport_preference=transport_preference,
            pacing=pacing,
            extra_notes=extra_notes.strip(),
        )
    except Exception as exc:
        st.error(f"Invalid trip inputs: {exc}")
        return

    gemini = GeminiService(
        api_key=config.gemini_api_key,
        model=config.gemini_model,
        request_timeout_seconds=config.request_timeout_seconds,
    )
    geocoder = GeocodingService(user_agent=config.geocoding_user_agent)
    coordinator = CoordinatorAgent(
        gemini=gemini,
        geocoder=geocoder,
        max_revisions=config.max_coordinator_revisions,
    )

    with st.status(f"Running SmartTrip AI 5-Agent Pipeline ({config.gemini_model})...", expanded=True) as status_box:
        log_placeholder = st.empty()
        progress_lines: list[str] = []

        def on_progress(agent_name: str, message: str) -> None:
            progress_lines.append(f"**{agent_name}:** {message}")
            log_placeholder.markdown("\n\n".join(progress_lines))
            status_box.update(label=f"{agent_name} working...", state="running")

        try:
            plan = coordinator.run(trip_request, progress_callback=on_progress)
            if gemini.model != config.gemini_model:
                st.session_state["session_gemini_model"] = gemini.model
            trip_id = db.save_trip(plan)
            plan.trip_id = trip_id

            status_box.update(
                label=f"Trip plan ready! ({plan.coordinator_status})",
                state="complete",
                expanded=False,
            )

            st.session_state["active_trip"] = plan
            st.session_state["active_trip_id"] = trip_id
            st.session_state.pop("prefill_request", None)
            st.session_state["current_page"] = "Trip Dashboard"
            st.rerun()

        except GeminiConfigurationError as exc:
            status_box.update(label="API Key Configuration Required", state="error")
            st.error(str(exc), icon="🔑")
        except GeminiAuthError as exc:
            status_box.update(label="Gemini Authentication Failed", state="error")
            st.error(str(exc), icon="🚫")
        except GeminiRateLimitError as exc:
            status_box.update(label="Gemini Rate Limit / Quota Reached", state="error")
            st.error(str(exc), icon="⏳")
        except (GeminiResponseError, GeminiServiceError, GeminiError) as exc:
            status_box.update(label="Gemini API Error", state="error")
            st.error(str(exc), icon="⚠️")
        except Exception as exc:
            status_box.update(label="Unexpected Planning Failure", state="error")
            st.error(f"An unexpected error occurred while generating your trip: {exc}")
