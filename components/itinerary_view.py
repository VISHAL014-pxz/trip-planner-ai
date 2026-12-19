"""Day-wise itinerary timeline display component."""

from __future__ import annotations

import streamlit as st

from components.styles import esc, format_inr, period_style
from models.schemas import DayItinerary, ItineraryPlan, RoutePlan


def render_itinerary_view(
    itinerary: ItineraryPlan,
    route: RoutePlan,
    num_travellers: int,
) -> None:
    """Render the day-wise travel schedule with route metrics and cost estimates."""
    st.markdown(f"### {itinerary.trip_title}")
    st.write(itinerary.summary)
    st.caption(f"**Pacing Assessment:** {itinerary.pacing_assessment}")

    if not itinerary.days:
        st.info("No itinerary days available for this plan.")
        return

    day_options = ["All Days"] + [f"Day {d.day_number}" for d in itinerary.days]
    selected = st.radio(
        "Filter Schedule by Day",
        options=day_options,
        horizontal=True,
        key="itinerary_day_filter",
    )

    route_by_day = {dr.day_number: dr for dr in route.daily_routes}
    days_to_show: list[DayItinerary] = (
        itinerary.days
        if not selected or selected == "All Days"
        else [d for d in itinerary.days if f"Day {d.day_number}" == selected]
    )

    for day in days_to_show:
        day_route = route_by_day.get(day.day_number)
        route_pill = (
            f" · 🛣️ {day_route.total_distance_km:.1f} km local travel (~{day_route.total_transit_mins} mins)"
            if day_route
            else ""
        )
        with st.container(border=True):
            header_col, meta_col = st.columns([3, 1.4])
            with header_col:
                st.markdown(f"#### {day.date_label} — {day.theme_title}")
                st.caption(f"Area focus: **{day.area_focus}**{route_pill}")
            with meta_col:
                st.metric(
                    "Est. Dining & Activities",
                    format_inr(day.day_estimated_spend_inr),
                    help=f"Estimated stop spend across {num_travellers} traveller(s)",
                )

            for idx, stop in enumerate(day.stops, start=1):
                accent_border, pill_bg, pill_fg = period_style(stop.period)
                cost_text = (
                    f"Est. {format_inr(stop.estimated_cost_inr_per_person)}/person"
                    if stop.estimated_cost_inr_per_person > 0
                    else "Free / Included"
                )
                st.markdown(
                    f"""
                    <div class="st-stop-card" style="border-left:3px solid {accent_border};">
                        <div class="st-stop-header">
                            <div>
                                <span class="st-stop-time" style="background:{pill_bg};color:{pill_fg};">
                                    {esc(stop.time_slot)} · {esc(stop.period)}
                                </span>
                                <span style="margin-left:0.45rem;font-size:0.78rem;color:#475569;font-weight:600;">
                                    Stop #{idx} · {esc(stop.category)}
                                </span>
                            </div>
                            <span class="st-stop-cost">{esc(cost_text)} · {stop.duration_hours:.1f}h</span>
                        </div>
                        <div style="font-size:1rem;font-weight:700;color:#0F172A;margin-bottom:0.25rem;">
                            {esc(stop.place_name)}
                            <span style="font-weight:500;font-size:0.85rem;color:#64748B;">({esc(stop.neighborhood)})</span>
                        </div>
                        <div style="font-size:0.88rem;color:#334155;line-height:1.5;margin-bottom:0.35rem;">
                            {esc(stop.description)}
                        </div>
                        <div style="font-size:0.8rem;color:#0F766E;font-weight:600;">
                            Transit: {esc(stop.transport_note)}
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

            if day.day_notes:
                st.caption(f"📝 **Day Notes:** {day.day_notes}")
            if day_route:
                st.caption(
                    f"🧭 **Route Agent ({day_route.recommended_local_transport}):** {day_route.route_rationale}"
                )
