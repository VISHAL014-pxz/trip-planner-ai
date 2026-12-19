"""Modern enterprise travel dashboard displaying multi-agent outputs and trace logs."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from components.budget_charts import render_budget_charts
from components.itinerary_view import render_itinerary_view
from components.map_view import render_map_view
from components.styles import esc, format_inr, status_badge_html
from database.db import TripDatabase
from models.schemas import TripPlanResult
from services.export_service import trip_to_json, trip_to_markdown


def render_dashboard(db: TripDatabase) -> None:
    """Render the complete dashboard for the active or latest saved trip."""
    plan: TripPlanResult | None = st.session_state.get("active_trip")

    if plan is None:
        recent = db.list_trips(limit=1)
        if recent:
            plan = db.get_trip(recent[0].id)
            if plan is not None:
                st.session_state["active_trip"] = plan
                st.session_state["active_trip_id"] = recent[0].id

    if plan is None:
        st.title("Travel Dashboard")
        st.info("No trip plans saved yet. Create a new trip to inspect analytics, routes, and schedules.")
        if st.button("Plan a New Trip", type="primary"):
            st.session_state["current_page"] = "Plan Trip"
            st.rerun()
        return

    req = plan.request
    slug = f"{req.destination.lower().replace(' ', '_')}_{req.start_date}"

    st.markdown(
        f"""
        <div class="st-trip-banner">
            <div style="display:flex;justify-content:space-between;align-items:flex-start;flex-wrap:wrap;gap:0.75rem;">
                <div>
                    <div style="font-size:0.76rem;font-weight:700;color:#0F766E;letter-spacing:0.06em;text-transform:uppercase;">
                        TRIP PLAN SUMMARY {f'· RECORD #{plan.trip_id}' if plan.trip_id else ''}
                    </div>
                    <h2 style="margin:0.2rem 0 0.3rem 0;color:#0F172A;font-weight:700;">
                        {esc(req.origin)} → {esc(plan.research.destination_name)}
                    </h2>
                    <div class="st-muted">
                        Departure: <b>{esc(req.start_date)}</b> · {req.num_days} Days · {req.num_travellers} Traveller(s) ·
                        Transport: <b>{esc(req.transport_preference)}</b> · Pacing: <b>{esc(req.pacing)}</b>
                    </div>
                </div>
                <div style="text-align:right;">
                    {status_badge_html(plan.coordinator_status)}
                    <div class="st-muted" style="margin-top:0.35rem;">
                        Execution passes: {plan.revisions_performed + 1}
                    </div>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    act1, act2, act3, act4 = st.columns([1.3, 1.3, 1.4, 2.0])
    with act1:
        st.download_button(
            "Download Itinerary (.md)",
            data=trip_to_markdown(plan),
            file_name=f"smarttrip_{slug}.md",
            mime="text/markdown",
            width="stretch",
        )
    with act2:
        st.download_button(
            "Export Plan (.json)",
            data=trip_to_json(plan),
            file_name=f"smarttrip_{slug}.json",
            mime="application/json",
            width="stretch",
        )
    with act3:
        if st.button("Customize & Re-plan", width="stretch"):
            st.session_state["prefill_request"] = {
                "origin": req.origin,
                "destination": req.destination,
                "start_date": req.start_date,
                "num_days": req.num_days,
                "num_travellers": req.num_travellers,
                "total_budget_inr": int(req.total_budget_inr),
                "preferences": req.preferences,
                "transport_preference": req.transport_preference,
                "pacing": req.pacing,
                "extra_notes": req.extra_notes,
            }
            st.session_state["current_page"] = "Plan Trip"
            st.rerun()
    with act4:
        st.caption(f"**Coordinator Audit:** {plan.coordinator_summary}")

    tab_overview, tab_itinerary, tab_budget, tab_map, tab_agents = st.tabs(
        [
            "Destination & Recommendations",
            "Day-Wise Itinerary",
            "Budget & Analytics",
            "Interactive Map & Routes",
            "Agent Execution Trace",
        ]
    )

    with tab_overview:
        _render_research_tab(plan)

    with tab_itinerary:
        render_itinerary_view(plan.itinerary, plan.route, req.num_travellers)

    with tab_budget:
        render_budget_charts(plan.budget, req)

    with tab_map:
        render_map_view(plan.route)

    with tab_agents:
        _render_agent_trace_tab(plan)


def _render_research_tab(plan: TripPlanResult) -> None:
    research = plan.research
    st.markdown(f"### {research.destination_name} · {research.country_or_region}")
    st.write(research.overview)

    c1, c2 = st.columns(2)
    with c1:
        with st.container(border=True):
            st.markdown("**Seasonal Weather & Timing**")
            st.write(research.seasonal_weather_note)
    with c2:
        with st.container(border=True):
            st.markdown("**Language & Currency**")
            st.write(research.local_language_and_currency)

    st.markdown("#### Key Attractions")
    attr_cols = st.columns(2)
    for idx, attr in enumerate(research.famous_attractions):
        with attr_cols[idx % 2]:
            with st.container(border=True):
                cost_label = (
                    f"Est. {format_inr(attr.estimated_entry_cost_inr_per_person)}/person"
                    if attr.estimated_entry_cost_inr_per_person > 0
                    else "Free entry (Est.)"
                )
                st.markdown(
                    f'<span style="display:inline-block;background:#F1F5F9;color:#0F172A;border:1px solid #E2E8F0;'
                    f'padding:0.12rem 0.5rem;border-radius:5px;font-size:0.72rem;font-weight:600;margin-bottom:0.35rem;">'
                    f'{esc(attr.category)}</span> '
                    f'<span style="font-size:1rem;font-weight:700;color:#0F172A;">{esc(attr.name)}</span>',
                    unsafe_allow_html=True,
                )
                st.caption(
                    f"{attr.neighborhood} · Best: {attr.best_time_of_day} · "
                    f"~{attr.recommended_duration_hours:.1f}h · {cost_label}"
                )
                st.write(attr.description)
                st.caption(f"Recommendation note: {attr.why_recommended}")

    st.markdown("#### Dining Recommendations")
    rest_cols = st.columns(2)
    for idx, rest in enumerate(research.recommended_restaurants):
        with rest_cols[idx % 2]:
            with st.container(border=True):
                st.markdown(
                    f'<span style="display:inline-block;background:#F0FDFA;color:#0F766E;border:1px solid #99F6E4;'
                    f'padding:0.12rem 0.5rem;border-radius:5px;font-size:0.72rem;font-weight:600;margin-bottom:0.35rem;">'
                    f'{esc(rest.price_tier)}</span> '
                    f'<span style="font-size:1rem;font-weight:700;color:#0F172A;">{esc(rest.name)}</span>',
                    unsafe_allow_html=True,
                )
                st.caption(
                    f"{rest.cuisine} · {rest.neighborhood} · "
                    f"Est. {format_inr(rest.estimated_cost_inr_per_person)}/person"
                )
                st.write(f"Signature dishes: {rest.signature_dishes}")

    st.markdown("#### Curated Activities")
    act_cols = st.columns(2)
    for idx, act in enumerate(research.suggested_activities):
        with act_cols[idx % 2]:
            with st.container(border=True):
                cost_label = (
                    f"Est. {format_inr(act.estimated_cost_inr_per_person)}/person"
                    if act.estimated_cost_inr_per_person > 0
                    else "Free / Minimal cost"
                )
                st.markdown(
                    f'<span style="display:inline-block;background:#EFF6FF;color:#1E40AF;border:1px solid #BFDBFE;'
                    f'padding:0.12rem 0.5rem;border-radius:5px;font-size:0.72rem;font-weight:600;margin-bottom:0.35rem;">'
                    f'{esc(act.category)}</span> '
                    f'<span style="font-size:1rem;font-weight:700;color:#0F172A;">{esc(act.name)}</span>',
                    unsafe_allow_html=True,
                )
                st.caption(f"{act.neighborhood} · ~{act.duration_hours:.1f}h · {cost_label}")
                st.write(act.description)

    tip_col, pack_col = st.columns(2)
    with tip_col:
        with st.container(border=True):
            st.markdown("#### Local Tips & Etiquette")
            for tip in research.local_tips:
                st.markdown(f"- {tip}")
    with pack_col:
        with st.container(border=True):
            st.markdown("#### Packing Checklist")
            for item in research.packing_suggestions:
                st.markdown(f"- {item}")


def _render_agent_trace_tab(plan: TripPlanResult) -> None:
    st.markdown("#### Multi-Agent Audit & Execution Log")
    st.write(
        "Execution record of all five SmartTrip AI agents, including automated budget/schedule audits "
        "and any regeneration cycles triggered by the Coordinator Agent."
    )

    total_ms = sum(t.duration_ms for t in plan.agent_traces)
    m1, m2, m3 = st.columns(3)
    m1.metric("Agent Steps Executed", f"{len(plan.agent_traces)}")
    m2.metric("Coordinator Revisions", f"{plan.revisions_performed}")
    m3.metric("Total Pipeline Duration", f"{total_ms / 1000.0:.1f}s")

    for trace in plan.agent_traces:
        with st.container(border=True):
            top_l, top_r = st.columns([3, 1])
            with top_l:
                st.markdown(f"**Pass {trace.pass_number} · {trace.agent_name}**")
                st.write(trace.summary)
            with top_r:
                st.markdown(status_badge_html(trace.status), unsafe_allow_html=True)
                st.caption(f"{trace.duration_ms} ms")

            if trace.details:
                with st.expander("View structured execution payload", expanded=False):
                    st.json(trace.details)

    if plan.agent_traces:
        trace_df = pd.DataFrame(
            [
                {
                    "Pass": t.pass_number,
                    "Agent": t.agent_name,
                    "Status": t.status,
                    "Duration (ms)": t.duration_ms,
                    "Summary": t.summary,
                }
                for t in plan.agent_traces
            ]
        )
        st.markdown("#### Execution Summary Table")
        st.dataframe(trace_df, width="stretch", hide_index=True)
