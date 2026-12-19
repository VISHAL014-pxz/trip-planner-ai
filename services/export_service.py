"""Export utilities to convert a TripPlanResult into clean Markdown or JSON."""

from __future__ import annotations

from models.schemas import TripPlanResult


def format_inr_plain(amount: float) -> str:
    """Format an amount in Indian numbering format (e.g. INR 1,25,000)."""
    rounded = int(round(amount))
    negative = rounded < 0
    s = str(abs(rounded))
    if len(s) <= 3:
        formatted = s
    else:
        last3 = s[-3:]
        rest = s[:-3]
        groups: list[str] = []
        while len(rest) > 2:
            groups.insert(0, rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.insert(0, rest)
        formatted = ",".join(groups) + "," + last3
    prefix = "-" if negative else ""
    return f"{prefix}INR {formatted}"


def trip_to_markdown(plan: TripPlanResult) -> str:
    """Render a complete, human-readable Markdown travel plan."""
    req = plan.request
    lines: list[str] = [
        f"# {plan.itinerary.trip_title}",
        "",
        f"**Route:** {req.origin} -> {plan.research.destination_name} ({plan.research.country_or_region})",
        f"**Start Date:** {req.start_date} | **Duration:** {req.num_days} days | **Travellers:** {req.num_travellers}",
        f"**Transport Preference:** {req.transport_preference} | **Pacing:** {req.pacing}",
        f"**Preferences:** {', '.join(req.preferences) if req.preferences else 'General'}",
        f"**Coordinator Status:** {plan.coordinator_status} (Revisions: {plan.revisions_performed})",
        "",
        "> **Disclaimer:** All monetary figures below are estimated planning costs in INR, not live booking quotes or availability.",
        "",
        "## Destination Overview",
        plan.research.overview,
        "",
        f"- **Seasonal Context:** {plan.research.seasonal_weather_note}",
        f"- **Language & Currency:** {plan.research.local_language_and_currency}",
        "",
        "## Estimated Budget Breakdown (INR)",
        f"- **Target Budget:** {format_inr_plain(plan.budget.total_budget_inr)}",
        f"- **Estimated Total:** {format_inr_plain(plan.budget.estimated_total_inr)} ({plan.budget.budget_tier})",
        f"- **Per Person (Est.):** {format_inr_plain(plan.budget.per_person_estimated_inr)}",
        f"- **Per Day (Est.):** {format_inr_plain(plan.budget.per_day_estimated_inr)}",
        "",
        "| Category | Target Allocation | Estimated Cost | Cost Driver |",
        "| --- | ---: | ---: | --- |",
    ]
    for cat in plan.budget.category_breakdown:
        lines.append(
            f"| {cat.category} | {format_inr_plain(cat.allocated_target_inr)} | "
            f"{format_inr_plain(cat.estimated_cost_inr)} | {cat.cost_driver} |"
        )

    if plan.budget.cost_saving_tips:
        lines.extend(["", "### Cost-Saving Tips"])
        lines.extend(f"- {tip}" for tip in plan.budget.cost_saving_tips)

    lines.extend(["", "## Day-Wise Itinerary"])
    for day in plan.itinerary.days:
        lines.extend(
            [
                "",
                f"### {day.date_label}: {day.theme_title}",
                f"*Area Focus:* {day.area_focus} | *Estimated Day Spend (Dining & Activities):* {format_inr_plain(day.day_estimated_spend_inr)}",
                "",
            ]
        )
        for idx, stop in enumerate(day.stops, start=1):
            lines.append(
                f"{idx}. **{stop.time_slot}** — **{stop.place_name}** ({stop.category}, {stop.neighborhood}) "
                f"— Est. {format_inr_plain(stop.estimated_cost_inr_per_person)}/person"
            )
            lines.append(f"   - {stop.description}")
            lines.append(f"   - *Transit:* {stop.transport_note}")
        if day.day_notes:
            lines.append(f"\n*Note:* {day.day_notes}")

    lines.extend(["", "## Route Optimization Summary", plan.route.optimization_summary, ""])
    for dr in plan.route.daily_routes:
        lines.append(
            f"- **Day {dr.day_number}:** {dr.total_distance_km:.1f} km total (~{dr.total_transit_mins} mins) "
            f"via {dr.recommended_local_transport} — {dr.route_rationale}"
        )

    if plan.research.local_tips:
        lines.extend(["", "## Local Tips"])
        lines.extend(f"- {tip}" for tip in plan.research.local_tips)

    if plan.research.packing_suggestions:
        lines.extend(["", "## Packing Suggestions"])
        lines.extend(f"- {item}" for item in plan.research.packing_suggestions)

    return "\n".join(lines)


def trip_to_json(plan: TripPlanResult) -> str:
    """Serialize a full TripPlanResult as formatted JSON."""
    return plan.model_dump_json(indent=2)
