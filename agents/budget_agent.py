"""2. Budget Agent: Estimates INR costs across categories and enforces budget alignment."""

from __future__ import annotations

from agents.base_agent import BaseAgent
from models.schemas import (
    AgentTraceEntry,
    BudgetCategoryBreakdown,
    BudgetPlan,
    DestinationResearch,
    TripRequest,
)
from services.gemini_service import GeminiService

STANDARD_DISCLAIMER = (
    "Estimated planning costs in INR only — AI-generated ballpark ranges based on typical travel costs. "
    "These are NOT live flight/train fares, real-time hotel rates, or guaranteed availability."
)


class BudgetAgent(BaseAgent):
    """Computes realistic INR budget allocations and cost estimates."""

    agent_name = "Budget Agent"

    def __init__(self, gemini: GeminiService) -> None:
        super().__init__(gemini)

    def run(
        self,
        request: TripRequest,
        research: DestinationResearch,
        pass_number: int = 1,
        revision_feedback: str = "",
    ) -> tuple[BudgetPlan, AgentTraceEntry]:
        """Estimate trip costs in INR across Transport, Accommodation, Food, Activities, and Contingency."""

        def _execute() -> BudgetPlan:
            nights = max(1, request.num_days - 1) if request.num_days > 1 else 1
            attractions_summary = "\n".join(
                f"- {a.name}: est. INR {a.estimated_entry_cost_inr_per_person:.0f}/person"
                for a in research.famous_attractions[:10]
            )
            restaurants_summary = "\n".join(
                f"- {r.name} ({r.price_tier}): est. INR {r.estimated_cost_inr_per_person:.0f}/person"
                for r in research.recommended_restaurants[:6]
            )
            activities_summary = "\n".join(
                f"- {act.name}: est. INR {act.estimated_cost_inr_per_person:.0f}/person"
                for act in research.suggested_activities[:6]
            )

            revision_block = ""
            if revision_feedback.strip():
                revision_block = (
                    "\n\nCOORDINATOR REVISION INSTRUCTIONS (HIGH PRIORITY):\n"
                    f"{revision_feedback.strip()}\n"
                    "You MUST adjust transport strategy, accommodation tier, dining tier, or paid activity choices "
                    "to bring the total estimated cost within the user's budget if realistically possible. "
                    "If the target budget is mathematically impossible even at bare-minimum realistic costs, "
                    "keep the leanest realistic estimate, set is_within_budget=false, and clearly warn the user."
                )

            system_instruction = (
                "You are the Budget Agent in SmartTrip AI, a pragmatic travel financial planner specializing in INR budgets. "
                "Divide estimated costs transparently into Transport, Accommodation, Food, Activities, and Contingency. "
                "NEVER fabricate fake live ticket prices, airline booking quotes, or hotel inventory availability. "
                "Label everything clearly as estimated planning figures. Ensure all category totals sum accurately."
            )
            user_prompt = (
                f"Create a realistic INR travel budget estimate for:\n"
                f"- Route: {request.origin} -> {request.destination}\n"
                f"- Start Date: {request.start_date}\n"
                f"- Duration: {request.num_days} days (~{nights} hotel nights)\n"
                f"- Travellers: {request.num_travellers}\n"
                f"- Total User Budget: INR {request.total_budget_inr:,.0f}\n"
                f"- Transport Preference: {request.transport_preference}\n"
                f"- Preferences: {', '.join(request.preferences) or 'Balanced sightseeing'}\n\n"
                f"Researched Attractions:\n{attractions_summary}\n\n"
                f"Researched Restaurants:\n{restaurants_summary}\n\n"
                f"Researched Activities:\n{activities_summary}\n"
                f"{revision_block}\n\n"
                f"Instructions:\n"
                f"1. Estimate costs in INR for the entire group ({request.num_travellers} traveller(s)) across "
                f"Transport, Accommodation, Food, Activities, and Contingency.\n"
                f"2. Provide `category_breakdown` with exactly 5 entries named: Transport, Accommodation, Food, Activities, Contingency.\n"
                f"3. Provide `daily_estimates` with exactly {request.num_days} entries (day_number 1 to {request.num_days}).\n"
                f"4. Aim to keep total estimated spend <= INR {request.total_budget_inr:,.0f} by recommending an appropriate "
                f"accommodation & dining tier, unless the user's budget is unrealistically low for the route/travellers.\n"
                f"5. Keep notes/tips concise (under 15 words each). Provide 3 practical cost-saving tips and honest warnings if tight."
            )

            plan = self.gemini.generate_structured(
                system_instruction=system_instruction,
                user_prompt=user_prompt,
                response_schema=BudgetPlan,
                temperature=0.2,
                max_output_tokens=1600,
            )
            return self._reconcile_math(plan, request)

        budget_plan, duration_ms = self._run_timed(_execute)
        status = "COMPLETED" if budget_plan.is_within_budget else "WARNING"
        diff = budget_plan.remaining_or_shortfall_inr
        diff_label = f"INR {diff:,.0f} buffer remaining" if diff >= 0 else f"INR {abs(diff):,.0f} over budget"

        trace = self.make_trace(
            pass_number=pass_number,
            status=status,
            duration_ms=duration_ms,
            summary=(
                f"Estimated total: INR {budget_plan.estimated_total_inr:,.0f} vs "
                f"Target: INR {budget_plan.total_budget_inr:,.0f} ({diff_label}; tier: {budget_plan.budget_tier})."
            ),
            details={
                "estimated_total_inr": budget_plan.estimated_total_inr,
                "total_budget_inr": budget_plan.total_budget_inr,
                "is_within_budget": budget_plan.is_within_budget,
                "transport_inr": budget_plan.transport_inr,
                "accommodation_inr": budget_plan.accommodation_inr,
                "food_inr": budget_plan.food_inr,
                "activities_inr": budget_plan.activities_inr,
                "contingency_buffer_inr": budget_plan.contingency_buffer_inr,
            },
        )
        return budget_plan, trace

    @staticmethod
    def _reconcile_math(plan: BudgetPlan, request: TripRequest) -> BudgetPlan:
        """Deterministically align category totals, overall total, per-person, and per-day metrics."""
        plan.total_budget_inr = round(float(request.total_budget_inr), 2)
        plan.transport_inr = round(max(0.0, plan.transport_inr), 2)
        plan.accommodation_inr = round(max(0.0, plan.accommodation_inr), 2)
        plan.food_inr = round(max(0.0, plan.food_inr), 2)
        plan.activities_inr = round(max(0.0, plan.activities_inr), 2)
        plan.contingency_buffer_inr = round(max(0.0, plan.contingency_buffer_inr), 2)

        computed_total = round(
            plan.transport_inr
            + plan.accommodation_inr
            + plan.food_inr
            + plan.activities_inr
            + plan.contingency_buffer_inr,
            2,
        )
        plan.estimated_total_inr = computed_total
        plan.remaining_or_shortfall_inr = round(plan.total_budget_inr - computed_total, 2)
        plan.is_within_budget = computed_total <= plan.total_budget_inr
        plan.per_person_estimated_inr = round(computed_total / max(1, request.num_travellers), 2)
        plan.per_day_estimated_inr = round(computed_total / max(1, request.num_days), 2)

        # Ensure category_breakdown matches the exact reconciled category numbers.
        canonical_values = {
            "Transport": plan.transport_inr,
            "Accommodation": plan.accommodation_inr,
            "Food": plan.food_inr,
            "Activities": plan.activities_inr,
            "Contingency": plan.contingency_buffer_inr,
        }
        existing_by_cat = {c.category.strip().lower(): c for c in plan.category_breakdown}
        rebuilt: list[BudgetCategoryBreakdown] = []
        for cat_name, est_val in canonical_values.items():
            matched = existing_by_cat.get(cat_name.lower())
            share_ratio = (est_val / computed_total) if computed_total > 0 else 0.2
            allocated = (
                matched.allocated_target_inr
                if matched and matched.allocated_target_inr > 0
                else round(plan.total_budget_inr * share_ratio, 2)
            )
            rebuilt.append(
                BudgetCategoryBreakdown(
                    category=cat_name,
                    allocated_target_inr=round(allocated, 2),
                    estimated_cost_inr=est_val,
                    notes=(matched.notes if matched else f"Estimated {cat_name.lower()} allocation."),
                    cost_driver=(matched.cost_driver if matched else f"{cat_name} planning estimate"),
                )
            )
        plan.category_breakdown = rebuilt

        # Reconcile daily estimates totals
        for day_est in plan.daily_estimates:
            day_est.total_inr = round(
                day_est.transport_inr
                + day_est.accommodation_inr
                + day_est.food_inr
                + day_est.activities_inr,
                2,
            )

        plan.estimate_disclaimer = STANDARD_DISCLAIMER
        return plan
