"""Budget breakdown and interactive Altair visualizations for SmartTrip AI."""

from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

from components.styles import format_inr
from models.schemas import BudgetPlan, TripRequest

CATEGORY_COLORS = {
    "Transport": "#0F766E",
    "Accommodation": "#1E3A8A",
    "Food": "#0284C7",
    "Activities": "#D97706",
    "Contingency": "#64748B",
}


def render_budget_charts(budget: BudgetPlan, request: TripRequest) -> None:
    """Render estimated INR budget KPIs, Altair charts, and category details."""
    st.info(
        f"**Estimated Costs Only (INR):** {budget.estimate_disclaimer}",
        icon="ℹ️",
    )

    if budget.budget_warnings:
        for warning in budget.budget_warnings:
            st.warning(warning, icon="⚠️")

    diff = budget.remaining_or_shortfall_inr
    diff_delta = (
        f"+{format_inr(diff)} buffer left"
        if diff >= 0
        else f"-{format_inr(abs(diff))} over target"
    )

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Target Budget", format_inr(budget.total_budget_inr))
    k2.metric(
        "Estimated Total",
        format_inr(budget.estimated_total_inr),
        delta=diff_delta,
        delta_color="normal" if diff >= 0 else "inverse",
    )
    k3.metric(
        "Est. Cost / Person",
        format_inr(budget.per_person_estimated_inr),
        help=f"Across {request.num_travellers} traveller(s)",
    )
    k4.metric(
        "Est. Cost / Day",
        format_inr(budget.per_day_estimated_inr),
        help=f"Across {request.num_days} day(s) ({budget.budget_tier})",
    )

    cat_rows = []
    for item in budget.category_breakdown:
        share = (
            round((item.estimated_cost_inr / budget.estimated_total_inr) * 100.0, 1)
            if budget.estimated_total_inr > 0
            else 0.0
        )
        cat_rows.append(
            {
                "Category": item.category,
                "Target Allocation (INR)": item.allocated_target_inr,
                "Estimated Cost (INR)": item.estimated_cost_inr,
                "Share (%)": share,
                "Cost Driver": item.cost_driver,
                "Notes": item.notes,
            }
        )
    cat_df = pd.DataFrame(cat_rows)

    chart_col1, chart_col2 = st.columns(2)
    domain = list(CATEGORY_COLORS.keys())
    color_range = list(CATEGORY_COLORS.values())

    with chart_col1:
        st.markdown("#### Estimated Expense Share")
        donut = (
            alt.Chart(cat_df)
            .mark_arc(innerRadius=58, outerRadius=108, cornerRadius=4)
            .encode(
                theta=alt.Theta("Estimated Cost (INR):Q"),
                color=alt.Color(
                    "Category:N",
                    scale=alt.Scale(domain=domain, range=color_range),
                    legend=alt.Legend(orient="bottom"),
                ),
                tooltip=[
                    alt.Tooltip("Category:N"),
                    alt.Tooltip("Estimated Cost (INR):Q", format=",.0f", title="Estimated (INR)"),
                    alt.Tooltip("Share (%):Q", format=".1f", title="Share %"),
                    alt.Tooltip("Cost Driver:N"),
                ],
            )
            .properties(height=300)
        )
        st.altair_chart(donut, width="stretch")

    with chart_col2:
        st.markdown("#### Target Allocation vs Estimated Spend")
        melted = cat_df.melt(
            id_vars=["Category"],
            value_vars=["Target Allocation (INR)", "Estimated Cost (INR)"],
            var_name="Metric",
            value_name="INR",
        )
        grouped_bar = (
            alt.Chart(melted)
            .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
            .encode(
                x=alt.X("Category:N", sort=domain, axis=alt.Axis(labelAngle=0)),
                y=alt.Y("INR:Q", title="Amount (INR)"),
                xOffset="Metric:N",
                color=alt.Color(
                    "Metric:N",
                    scale=alt.Scale(
                        domain=["Target Allocation (INR)", "Estimated Cost (INR)"],
                        range=["#CBD5E1", "#0F766E"],
                    ),
                    legend=alt.Legend(orient="bottom"),
                ),
                tooltip=[
                    alt.Tooltip("Category:N"),
                    alt.Tooltip("Metric:N"),
                    alt.Tooltip("INR:Q", format=",.0f", title="Amount (INR)"),
                ],
            )
            .properties(height=300)
        )
        st.altair_chart(grouped_bar, width="stretch")

    if budget.daily_estimates:
        st.markdown("#### Estimated Day-by-Day Spend Breakdown")
        daily_rows = [
            {
                "Day": f"Day {d.day_number}",
                "DayNum": d.day_number,
                "Transport": d.transport_inr,
                "Accommodation": d.accommodation_inr,
                "Food": d.food_inr,
                "Activities": d.activities_inr,
            }
            for d in sorted(budget.daily_estimates, key=lambda x: x.day_number)
        ]
        daily_df = pd.DataFrame(daily_rows)
        daily_melted = daily_df.melt(
            id_vars=["Day", "DayNum"],
            value_vars=["Transport", "Accommodation", "Food", "Activities"],
            var_name="Category",
            value_name="Estimated INR",
        )
        stacked = (
            alt.Chart(daily_melted)
            .mark_bar(cornerRadiusTopLeft=3, cornerRadiusTopRight=3)
            .encode(
                x=alt.X("Day:N", sort=alt.SortField("DayNum"), axis=alt.Axis(labelAngle=0)),
                y=alt.Y("Estimated INR:Q", title="Estimated Daily Spend (INR)"),
                color=alt.Color(
                    "Category:N",
                    scale=alt.Scale(
                        domain=["Transport", "Accommodation", "Food", "Activities"],
                        range=["#0F766E", "#1E3A8A", "#0284C7", "#D97706"],
                    ),
                    legend=alt.Legend(orient="bottom"),
                ),
                tooltip=[
                    alt.Tooltip("Day:N"),
                    alt.Tooltip("Category:N"),
                    alt.Tooltip("Estimated INR:Q", format=",.0f"),
                ],
            )
            .properties(height=280)
        )
        st.altair_chart(stacked, width="stretch")

    st.markdown("#### Category Details & Rationale (Estimated)")
    display_df = cat_df.copy()
    display_df["Target Allocation (INR)"] = display_df["Target Allocation (INR)"].map(format_inr)
    display_df["Estimated Cost (INR)"] = display_df["Estimated Cost (INR)"].map(format_inr)
    display_df["Share (%)"] = display_df["Share (%)"].map(lambda x: f"{x:.1f}%")
    st.dataframe(display_df, width="stretch", hide_index=True)

    if budget.cost_saving_tips:
        with st.container(border=True):
            st.markdown("#### Practical Cost-Saving Tips")
            for tip in budget.cost_saving_tips:
                st.markdown(f"- {tip}")
