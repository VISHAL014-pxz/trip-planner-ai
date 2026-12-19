"""Tests for the 5-agent pipeline and Coordinator regeneration loop."""

from __future__ import annotations

from agents.budget_agent import BudgetAgent
from agents.coordinator_agent import CoordinatorAgent
from agents.route_agent import RouteAgent
from models.schemas import (
    BudgetPlan,
    CoordinatorReview,
    DestinationResearch,
    ItineraryPlan,
    ItineraryStop,
    DayItinerary,
    RouteAdvice,
    DailyRouteAdvice,
)
from services.geocoding_service import GeocodingService
from tests.fixtures import (
    make_sample_budget,
    make_sample_itinerary,
    make_sample_request,
    make_sample_research,
)


class FakeGeminiService:
    """Deterministic fake GeminiService simulating multi-agent structured responses."""

    def __init__(self, over_budget_first_pass: bool = True) -> None:
        self.over_budget_first_pass = over_budget_first_pass
        self.budget_calls = 0
        self.itinerary_calls = 0
        self.review_calls = 0

    def generate_structured(self, system_instruction, user_prompt, response_schema, **kwargs):
        if response_schema is DestinationResearch:
            research = make_sample_research()
            # Inject an outlier coordinate to verify ResearchAgent sanitization
            research.famous_attractions[0].latitude = 0.0
            research.famous_attractions[0].longitude = 0.0
            return research

        if response_schema is BudgetPlan:
            self.budget_calls += 1
            if self.over_budget_first_pass and self.budget_calls == 1:
                return make_sample_budget(total_budget_inr=30000.0, estimated_total_inr=38000.0)
            return make_sample_budget(total_budget_inr=30000.0, estimated_total_inr=27500.0)

        if response_schema is ItineraryPlan:
            self.itinerary_calls += 1
            return make_sample_itinerary()

        if response_schema is RouteAdvice:
            return RouteAdvice(
                daily_advice=[
                    DailyRouteAdvice(
                        day_number=1,
                        recommended_local_transport="Cab & Auto",
                        route_rationale="Starts north at Amer Fort and works south.",
                    ),
                    DailyRouteAdvice(
                        day_number=2,
                        recommended_local_transport="Walking & E-rickshaw",
                        route_rationale="Clusters Old City palaces before C-Scheme.",
                    ),
                ],
                optimization_summary="Minimized cross-town detours.",
            )

        if response_schema is CoordinatorReview:
            self.review_calls += 1
            if self.over_budget_first_pass and self.review_calls == 1:
                return CoordinatorReview(
                    approved=False,
                    quality_score=58,
                    budget_status="OVER_BUDGET",
                    issues_found=["Estimated cost exceeds user budget by INR 8,000."],
                    revision_instructions="Downgrade stay tier and switch to budget dining.",
                    strengths=["Good attraction mix"],
                    final_advisory_note="Revision needed to fit INR 30,000 budget.",
                )
            return CoordinatorReview(
                approved=True,
                quality_score=91,
                budget_status="WITHIN_BUDGET",
                issues_found=[],
                revision_instructions="",
                strengths=["Within budget", "Practical clustering"],
                final_advisory_note="Approved within your INR 30,000 target budget.",
            )

        raise AssertionError(f"Unexpected schema requested: {response_schema}")


def test_budget_reconcile_math() -> None:
    req = make_sample_request(budget_inr=25000.0)
    plan = make_sample_budget(total_budget_inr=25000.0, estimated_total_inr=20000.0)
    # Intentionally corrupt estimated_total_inr to verify reconciliation
    plan.estimated_total_inr = 99999.0
    plan.is_within_budget = False

    fixed = BudgetAgent._reconcile_math(plan, req)
    expected_sum = round(
        fixed.transport_inr
        + fixed.accommodation_inr
        + fixed.food_inr
        + fixed.activities_inr
        + fixed.contingency_buffer_inr,
        2,
    )
    assert fixed.estimated_total_inr == expected_sum
    assert fixed.is_within_budget is True
    assert fixed.remaining_or_shortfall_inr == round(25000.0 - expected_sum, 2)


def test_route_agent_reduces_backtracking() -> None:
    fake_gemini = FakeGeminiService(over_budget_first_pass=False)
    geocoder = GeocodingService()
    route_agent = RouteAgent(fake_gemini, geocoder)  # type: ignore[arg-type]

    req = make_sample_request()
    research = make_sample_research()
    # Build a zig-zag morning: C-Scheme (south) -> Amer Fort (far north) -> Old City (middle)
    # Starting at C-Scheme (26.9068, 75.8027): Old City (26.9239, 75.8267) is much closer than Amer (26.9855, 75.8513)!
    zigzag_itin = ItineraryPlan(
        trip_title="Zigzag Test",
        summary="Test",
        pacing_assessment="Ok",
        days=[
            DayItinerary(
                day_number=1,
                date_label="Day 1",
                theme_title="Morning Cluster",
                area_focus="Jaipur",
                day_estimated_spend_inr=0.0,
                day_notes="",
                stops=[
                    ItineraryStop(
                        time_slot="08:00 - 09:00",
                        period="Morning",
                        place_name="Tapri Central",
                        category="Dining",
                        neighborhood="C-Scheme",
                        description="Start south",
                        duration_hours=1.0,
                        estimated_cost_inr_per_person=100.0,
                        latitude=26.9068,
                        longitude=75.8027,
                        transport_note="Auto",
                    ),
                    ItineraryStop(
                        time_slot="09:30 - 11:30",
                        period="Morning",
                        place_name="Amer Fort",
                        category="Attraction",
                        neighborhood="Amer",
                        description="Far north",
                        duration_hours=2.0,
                        estimated_cost_inr_per_person=100.0,
                        latitude=26.9855,
                        longitude=75.8513,
                        transport_note="Cab",
                    ),
                    ItineraryStop(
                        time_slot="11:30 - 12:30",
                        period="Morning",
                        place_name="Hawa Mahal",
                        category="Attraction",
                        neighborhood="Old City",
                        description="Middle",
                        duration_hours=1.0,
                        estimated_cost_inr_per_person=50.0,
                        latitude=26.9239,
                        longitude=75.8267,
                        transport_note="Auto",
                    ),
                ],
            )
        ],
    )

    route_plan, updated_itin, _ = route_agent.run(req, research, zigzag_itin, pass_number=1)
    ordered_names = [s.place_name for s in updated_itin.days[0].stops]
    assert ordered_names == ["Tapri Central", "Hawa Mahal", "Amer Fort"]
    assert route_plan.daily_routes[0].total_distance_km < 16.0


def test_coordinator_detects_overrun_and_regenerates() -> None:
    fake_gemini = FakeGeminiService(over_budget_first_pass=True)
    coordinator = CoordinatorAgent(
        gemini=fake_gemini,  # type: ignore[arg-type]
        geocoder=GeocodingService(),
        max_revisions=2,
    )

    stages_seen: list[str] = []
    result = coordinator.run(
        make_sample_request(budget_inr=30000.0),
        progress_callback=lambda stage, msg: stages_seen.append(stage),
    )

    assert result.coordinator_status == "Optimized & Approved"
    assert result.revisions_performed == 1
    assert result.budget.is_within_budget is True
    assert result.budget.estimated_total_inr == 27500.0
    assert fake_gemini.budget_calls == 2
    assert fake_gemini.itinerary_calls == 2
    # Research outlier was sanitized back near Jaipur center
    assert result.research.famous_attractions[0].latitude != 0.0
    assert any(t.status == "REVISION_NEEDED" for t in result.agent_traces)
    assert "AI Coordinator Agent" in stages_seen
