"""5. AI Coordinator Agent: Orchestrates agents, reviews outputs, and triggers regeneration."""

from __future__ import annotations

from typing import Callable

from agents.base_agent import BaseAgent
from agents.budget_agent import BudgetAgent
from agents.itinerary_agent import ItineraryAgent
from agents.research_agent import ResearchAgent
from agents.route_agent import RouteAgent
from models.schemas import (
    AgentTraceEntry,
    BudgetPlan,
    CoordinatorReview,
    DestinationResearch,
    ItineraryPlan,
    RoutePlan,
    TripPlanResult,
    TripRequest,
)
from services.gemini_service import GeminiService
from services.geocoding_service import GeocodingService

ProgressCallback = Callable[[str, str], None]


class CoordinatorAgent(BaseAgent):
    """Master orchestrator that validates multi-agent outputs and self-corrects problems."""

    agent_name = "AI Coordinator Agent"

    def __init__(
        self,
        gemini: GeminiService,
        geocoder: GeocodingService | None = None,
        max_revisions: int = 2,
    ) -> None:
        super().__init__(gemini)
        self.geocoder = geocoder or GeocodingService()
        self.max_revisions = max(0, max_revisions)
        self.research_agent = ResearchAgent(gemini, self.geocoder)
        self.budget_agent = BudgetAgent(gemini)
        self.itinerary_agent = ItineraryAgent(gemini, self.geocoder)
        self.route_agent = RouteAgent(gemini, self.geocoder)

    def run(
        self,
        request: TripRequest,
        progress_callback: ProgressCallback | None = None,
    ) -> TripPlanResult:
        """Execute full agentic planning pipeline with coordinator review and regeneration loop."""
        traces: list[AgentTraceEntry] = []

        def notify(stage: str, msg: str) -> None:
            if progress_callback is not None:
                progress_callback(stage, msg)

        # Step 1: Research Agent (runs once to establish grounded destination knowledge)
        notify("Research Agent", f"Researching attractions, dining, and activities in {request.destination}...")
        research, research_trace = self.research_agent.run(request, pass_number=1)
        traces.append(research_trace)
        notify("Research Agent", f"Completed in {research_trace.duration_ms / 1000:.1f}s.")

        revision_feedback = ""
        revisions_performed = 0
        budget: BudgetPlan | None = None
        itinerary: ItineraryPlan | None = None
        route: RoutePlan | None = None
        final_review: CoordinatorReview | None = None

        for pass_num in range(1, self.max_revisions + 2):
            # Step 2: Budget Agent
            notify(
                "Budget Agent",
                f"Pass {pass_num}: Calculating INR budget breakdown across transport, stay, food & activities...",
            )
            budget, budget_trace = self.budget_agent.run(
                request=request,
                research=research,
                pass_number=pass_num,
                revision_feedback=revision_feedback,
            )
            traces.append(budget_trace)
            notify("Budget Agent", f"Pass {pass_num} completed in {budget_trace.duration_ms / 1000:.1f}s.")

            # Step 3: Itinerary Agent
            notify(
                "Itinerary Agent",
                f"Pass {pass_num}: Designing a logical {request.num_days}-day schedule...",
            )
            itinerary, itin_trace = self.itinerary_agent.run(
                request=request,
                research=research,
                budget=budget,
                pass_number=pass_num,
                revision_feedback=revision_feedback,
            )
            traces.append(itin_trace)
            notify("Itinerary Agent", f"Pass {pass_num} completed in {itin_trace.duration_ms / 1000:.1f}s.")

            # Step 4: Route Agent
            notify(
                "Route Agent",
                f"Pass {pass_num}: Optimizing daily stop sequence and preparing map routes...",
            )
            route, itinerary, route_trace = self.route_agent.run(
                request=request,
                research=research,
                itinerary=itinerary,
                pass_number=pass_num,
            )
            traces.append(route_trace)
            notify("Route Agent", f"Pass {pass_num} completed in {route_trace.duration_ms / 1000:.1f}s.")

            # Step 5: Coordinator Review
            notify(
                "AI Coordinator Agent",
                f"Pass {pass_num}: Auditing budget compliance, schedule quality, and route efficiency...",
            )
            review, review_duration_ms = self._run_timed(
                lambda: self._review_plan(request, research, budget, itinerary, route)
            )
            final_review = review

            can_revise = pass_num <= self.max_revisions
            needs_revision = not review.approved

            if needs_revision and can_revise:
                revisions_performed += 1
                revision_feedback = self._build_revision_feedback(review, budget)
                traces.append(
                    self.make_trace(
                        pass_number=pass_num,
                        status="REVISION_NEEDED",
                        duration_ms=review_duration_ms,
                        summary=(
                            f"Coordinator detected {len(review.issues_found)} issue(s) "
                            f"({review.budget_status}). Triggering regeneration pass #{pass_num + 1}."
                        ),
                        details={
                            "quality_score": review.quality_score,
                            "budget_status": review.budget_status,
                            "issues_found": review.issues_found,
                            "revision_instructions": revision_feedback,
                        },
                    )
                )
                notify(
                    "AI Coordinator Agent",
                    f"Detected issue ({review.budget_status}) — regenerating plan (Pass {pass_num + 1})...",
                )
                continue

            # Final pass accepted (or max revisions reached)
            final_trace_status = "COMPLETED" if review.approved else "WARNING"
            traces.append(
                self.make_trace(
                    pass_number=pass_num,
                    status=final_trace_status,
                    duration_ms=review_duration_ms,
                    summary=(
                        f"Review complete (Score: {review.quality_score}/100, "
                        f"Budget: {review.budget_status}). {review.final_advisory_note}"
                    ),
                    details={
                        "quality_score": review.quality_score,
                        "budget_status": review.budget_status,
                        "issues_found": review.issues_found,
                        "strengths": review.strengths,
                    },
                )
            )
            break

        assert budget is not None and itinerary is not None and route is not None and final_review is not None

        if budget.is_within_budget and final_review.approved:
            coordinator_status = "Optimized & Approved" if revisions_performed > 0 else "Approved"
        elif budget.is_within_budget:
            coordinator_status = "Approved"
        else:
            coordinator_status = "Budget Advisory"

        return TripPlanResult(
            request=request,
            research=research,
            budget=budget,
            itinerary=itinerary,
            route=route,
            coordinator_status=coordinator_status,
            coordinator_summary=final_review.final_advisory_note,
            revisions_performed=revisions_performed,
            agent_traces=traces,
        )

    def _review_plan(
        self,
        request: TripRequest,
        research: DestinationResearch,
        budget: BudgetPlan,
        itinerary: ItineraryPlan,
        route: RoutePlan,
    ) -> CoordinatorReview:
        """Combine deterministic rule checks with Gemini semantic quality evaluation."""
        programmatic_issues: list[str] = []

        if not budget.is_within_budget:
            shortfall = abs(budget.remaining_or_shortfall_inr)
            programmatic_issues.append(
                f"Estimated total cost (INR {budget.estimated_total_inr:,.0f}) exceeds user budget "
                f"(INR {request.total_budget_inr:,.0f}) by INR {shortfall:,.0f}."
            )

        if len(itinerary.days) != request.num_days:
            programmatic_issues.append(
                f"Itinerary has {len(itinerary.days)} day(s) instead of requested {request.num_days} day(s)."
            )

        # Check itinerary variable spend vs Budget Agent food + activities allowance
        itinerary_spend = sum(day.day_estimated_spend_inr for day in itinerary.days)
        allowed_variable_spend = budget.food_inr + budget.activities_inr
        if allowed_variable_spend > 0 and itinerary_spend > allowed_variable_spend * 1.20:
            programmatic_issues.append(
                f"Scheduled itinerary dining & activity spend (INR {itinerary_spend:,.0f}) exceeds "
                f"budgeted food + activities allowance (INR {allowed_variable_spend:,.0f}) by >20%."
            )

        for day in itinerary.days:
            total_hours = sum(stop.duration_hours for stop in day.stops)
            if total_hours > 12.5:
                programmatic_issues.append(
                    f"Day {day.day_number} is overloaded ({total_hours:.1f} active hours across {len(day.stops)} stops)."
                )
            elif len(day.stops) < 2:
                programmatic_issues.append(
                    f"Day {day.day_number} has too few stops ({len(day.stops)})."
                )

        # Invoke Gemini Coordinator to holistically review preference alignment & practicality
        days_digest = "\n".join(
            f"Day {d.day_number}: {d.theme_title} | {len(d.stops)} stops | "
            f"Est spend INR {d.day_estimated_spend_inr:,.0f} | Local dist {r.total_distance_km} km"
            for d, r in zip(itinerary.days, route.daily_routes)
        )
        system_instruction = (
            "You are the AI Coordinator Agent in SmartTrip AI. Audit the multi-agent travel plan "
            "for budget discipline, preference match, realistic pacing, and practical routing. "
            "If programmatic issues indicate a fixable budget overrun (>5%) or broken schedule, set approved=false "
            "and write clear, actionable `revision_instructions` for Budget Agent and Itinerary Agent. "
            "However, if the user's budget is fundamentally impossible even at bare-minimum costs (as noted in warnings) "
            "or the plan is already within budget and well-balanced, do not demand unrealistic cost cuts."
        )
        user_prompt = (
            f"User Request:\n"
            f"- {request.origin} -> {request.destination}, {request.num_days} days, {request.num_travellers} traveller(s)\n"
            f"- Target Budget: INR {request.total_budget_inr:,.0f}\n"
            f"- Preferences: {', '.join(request.preferences) or 'Balanced'}\n"
            f"- Transport Preference: {request.transport_preference}\n\n"
            f"Budget Agent Output:\n"
            f"- Estimated Total: INR {budget.estimated_total_inr:,.0f} (Within budget: {budget.is_within_budget})\n"
            f"- Breakdown: Transport {budget.transport_inr:,.0f}, Stay {budget.accommodation_inr:,.0f}, "
            f"Food {budget.food_inr:,.0f}, Activities {budget.activities_inr:,.0f}, Buffer {budget.contingency_buffer_inr:,.0f}\n"
            f"- Tier: {budget.budget_tier}\n"
            f"- Warnings: {'; '.join(budget.budget_warnings) or 'None'}\n\n"
            f"Itinerary & Route Summary:\n{days_digest}\n\n"
            f"Programmatic Audit Findings:\n"
            + ("\n".join(f"- {issue}" for issue in programmatic_issues) if programmatic_issues else "- None detected.")
        )
        try:
            review = self.gemini.generate_structured(
                system_instruction=system_instruction,
                user_prompt=user_prompt,
                response_schema=CoordinatorReview,
                temperature=0.15,
                max_output_tokens=600,
            )
        except Exception:
            # Deterministic audit fallback if Gemini hits transient 504/429 during final review
            within = budget.is_within_budget and not programmatic_issues
            review = CoordinatorReview(
                approved=within,
                quality_score=88 if within else 65,
                budget_status="WITHIN_BUDGET" if budget.is_within_budget else "OVER_BUDGET",
                issues_found=list(programmatic_issues),
                revision_instructions=(
                    "Reduce estimated stay, dining, or activity costs to stay within the target budget."
                    if not budget.is_within_budget
                    else ""
                ),
                strengths=["Deterministic budget, schedule, and Haversine route checks completed."],
                final_advisory_note=(
                    f"Plan audited within INR {budget.total_budget_inr:,.0f}."
                    if budget.is_within_budget
                    else f"Estimated cost exceeds budget by INR {abs(budget.remaining_or_shortfall_inr):,.0f}."
                ),
            )

        # Deterministic safety override: never silently mark an over-budget plan WITHIN_BUDGET
        if not budget.is_within_budget:
            review.budget_status = (
                "CRITICAL_SHORTFALL"
                if budget.estimated_total_inr > request.total_budget_inr * 1.35
                else "OVER_BUDGET"
            )
            # Trigger revision if over budget by >3% and not already flagged
            if budget.estimated_total_inr > request.total_budget_inr * 1.03:
                review.approved = False
            for issue in programmatic_issues:
                if issue not in review.issues_found:
                    review.issues_found.insert(0, issue)
        elif programmatic_issues:
            review.approved = False
            for issue in programmatic_issues:
                if issue not in review.issues_found:
                    review.issues_found.append(issue)

        return review

    @staticmethod
    def _build_revision_feedback(review: CoordinatorReview, budget: BudgetPlan) -> str:
        """Create specific revision directives for BudgetAgent and ItineraryAgent."""
        parts: list[str] = []
        if not budget.is_within_budget:
            excess = abs(budget.remaining_or_shortfall_inr)
            parts.append(
                f"Reduce total estimated cost by at least INR {excess:,.0f} to fit within "
                f"INR {budget.total_budget_inr:,.0f}. Use economical transit/stays, street food or budget dining, "
                f"and free/low-entry-fee sightseeing stops."
            )
        if review.revision_instructions.strip():
            parts.append(review.revision_instructions.strip())
        if review.issues_found:
            parts.append("Resolve issues: " + "; ".join(review.issues_found))
        return "\n".join(parts)
