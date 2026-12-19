"""Previous trip history browser backed by SQLite."""

from __future__ import annotations

import streamlit as st

from components.styles import format_inr, status_badge_html
from database.db import TripDatabase
from services.export_service import trip_to_markdown


def render_history_view(db: TripDatabase) -> None:
    """Render searchable saved trip history with Open, Export, and Delete actions."""
    st.title("Trip History")
    st.caption("All AI-generated itineraries and agent execution traces are stored locally in SQLite.")

    col_search, col_new = st.columns([3, 1.2])
    with col_search:
        search_query = st.text_input(
            "Search saved trips",
            placeholder="Filter by origin or destination (e.g., Jaipur, Goa, Bengaluru)...",
            label_visibility="collapsed",
        )
    with col_new:
        if st.button("Plan New Trip", type="primary", width="stretch"):
            st.session_state["current_page"] = "Plan Trip"
            st.rerun()

    trips = db.list_trips(search_query=search_query)
    if not trips:
        st.info("No matching trips found in your history yet.")
        return

    st.caption(f"Showing {len(trips)} saved trip(s).")

    for trip in trips:
        with st.container(border=True):
            info_col, metrics_col, action_col = st.columns([2.3, 1.5, 1.5])
            with info_col:
                st.markdown(f"#### #{trip.id} · {trip.origin} → {trip.destination}")
                st.markdown(status_badge_html(trip.coordinator_status), unsafe_allow_html=True)
                prefs = ", ".join(trip.preferences[:4]) if trip.preferences else "General"
                st.caption(
                    f"Start: **{trip.start_date}** · {trip.num_days} days · "
                    f"{trip.num_travellers} traveller(s) · {trip.transport_preference}"
                )
                st.caption(f"Interests: {prefs} · Revisions: {trip.revisions_count} · Saved: {trip.created_at}")

            with metrics_col:
                st.metric("Target Budget", format_inr(trip.budget_inr))
                st.metric("Estimated Cost", format_inr(trip.estimated_cost_inr))

            with action_col:
                if st.button("Open Dashboard", key=f"hist_open_{trip.id}", type="primary", width="stretch"):
                    full_plan = db.get_trip(trip.id)
                    if full_plan is not None:
                        st.session_state["active_trip"] = full_plan
                        st.session_state["active_trip_id"] = trip.id
                        st.session_state["current_page"] = "Trip Dashboard"
                        st.rerun()

                full_for_export = db.get_trip(trip.id)
                if full_for_export is not None:
                    slug = f"{trip.destination.lower().replace(' ', '_')}_{trip.start_date}"
                    st.download_button(
                        "Download (.md)",
                        data=trip_to_markdown(full_for_export),
                        file_name=f"smarttrip_{slug}.md",
                        mime="text/markdown",
                        key=f"hist_dl_{trip.id}",
                        width="stretch",
                    )

                if st.button("Delete Trip", key=f"hist_del_{trip.id}", width="stretch"):
                    db.delete_trip(trip.id)
                    if st.session_state.get("active_trip_id") == trip.id:
                        st.session_state.pop("active_trip", None)
                        st.session_state.pop("active_trip_id", None)
                    st.success(f"Deleted Trip #{trip.id} ({trip.destination}).")
                    st.rerun()
