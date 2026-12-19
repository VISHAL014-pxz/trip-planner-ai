"""Enterprise overview landing page for SmartTrip AI."""

from __future__ import annotations

import streamlit as st

from components.styles import esc, format_inr, status_badge_html
from database.db import TripDatabase

AGENT_PIPELINE = [
    (
        "STEP 01",
        "Research Agent",
        "Collects destination intelligence, seasonal context, key attractions, dining options, and local advisories.",
    ),
    (
        "STEP 02",
        "Budget Agent",
        "Structures estimated INR allocations across transport, accommodation, meals, activities, and contingency.",
    ),
    (
        "STEP 03",
        "Itinerary Agent",
        "Generates logical day-by-day schedules organized by neighborhood proximity and traveller preferences.",
    ),
    (
        "STEP 04",
        "Route Agent",
        "Sequences stops using Haversine distance optimization and builds interactive multi-day route maps.",
    ),
    (
        "STEP 05",
        "AI Coordinator",
        "Audits budget compliance and schedule integrity across agents, regenerating plans when constraints fail.",
    ),
]


def render_landing_page(db: TripDatabase) -> None:
    """Render the clean SmartTrip AI corporate overview page."""
    st.markdown(
        """
        <div class="st-hero">
            <div class="st-hero-kicker">MULTI-AGENT TRAVEL INTELLIGENCE PLATFORM</div>
            <h1>SmartTrip AI</h1>
            <p>
                Automated travel planning powered by five coordinated Google Gemini AI agents.
                Generate budget-verified INR cost estimates, neighborhood-clustered itineraries,
                spatial route maps, and auditable execution logs backed by SQLite.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    cta_col1, cta_col2, cta_col3, _ = st.columns([1.3, 1.3, 1.3, 1.6])
    with cta_col1:
        if st.button("Plan a New Trip", key="cta_plan_trip", type="primary", width="stretch"):
            st.session_state["current_page"] = "Plan Trip"
            st.rerun()
    with cta_col2:
        if st.button("Open Dashboard", key="cta_open_dashboard", type="secondary", width="stretch"):
            st.session_state["current_page"] = "Trip Dashboard"
            st.rerun()
    with cta_col3:
        if st.button("Trip History", key="cta_trip_history", type="secondary", width="stretch"):
            st.session_state["current_page"] = "Trip History"
            st.rerun()

    st.markdown("<div style='height:0.4rem;'></div>", unsafe_allow_html=True)

    stats = db.get_stats()
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total Trips Planned", f"{stats['total_trips']}")
    m2.metric("Destinations Covered", f"{stats['unique_destinations']}")
    m3.metric(
        "Avg Target Budget",
        format_inr(float(stats["avg_budget_inr"])) if stats["total_trips"] else "₹0",
    )
    within_rate = (
        f"{int(round((stats['within_budget_count'] / stats['total_trips']) * 100))}%"
        if stats["total_trips"]
        else "—"
    )
    m4.metric("Budget Compliance Rate", within_rate)

    st.markdown("<div style='height:0.65rem;'></div>", unsafe_allow_html=True)
    st.subheader("Multi-Agent Execution Pipeline")
    st.caption("Each trip request flows sequentially through five specialized agents with automated audit and revision control.")

    agent_cols = st.columns(5)
    for col, (step_tag, title, desc) in zip(agent_cols, AGENT_PIPELINE):
        with col:
            st.markdown(
                f"""
                <div class="st-agent-card">
                    <div class="st-agent-step">{esc(step_tag)}</div>
                    <div class="st-agent-title">{esc(title)}</div>
                    <div class="st-agent-desc">{esc(desc)}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.markdown("<div style='height:0.85rem;'></div>", unsafe_allow_html=True)
    st.subheader("Recent Saved Trips")

    recent_trips = db.list_trips(limit=3)
    if not recent_trips:
        with st.container(border=True):
            st.markdown("**No trips stored in the workspace yet**")
            st.caption(
                "Click **Plan a New Trip** above to launch the 5-agent workflow and save your first itinerary."
            )
    else:
        rec_cols = st.columns(len(recent_trips))
        for col, trip in zip(rec_cols, recent_trips):
            with col:
                with st.container(border=True):
                    st.markdown(f"**{trip.origin} → {trip.destination}**")
                    st.markdown(status_badge_html(trip.coordinator_status), unsafe_allow_html=True)
                    st.caption(
                        f"Start: {trip.start_date} · {trip.num_days} days · "
                        f"{trip.num_travellers} traveller(s) · {trip.transport_preference}"
                    )
                    st.write(
                        f"Target: **{format_inr(trip.budget_inr)}** · "
                        f"Est: **{format_inr(trip.estimated_cost_inr)}**"
                    )
                    if st.button("View in Dashboard", key=f"recent_open_{trip.id}", width="stretch"):
                        loaded = db.get_trip(trip.id)
                        if loaded is not None:
                            st.session_state["active_trip"] = loaded
                            st.session_state["active_trip_id"] = trip.id
                            st.session_state["current_page"] = "Trip Dashboard"
                            st.rerun()
