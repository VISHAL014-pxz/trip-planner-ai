"""Typed Pydantic schemas for SmartTrip AI multi-agent pipeline and persistence."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field, field_validator


class TripRequest(BaseModel):
    """Validated user inputs from the travel planning form."""

    origin: str = Field(..., min_length=2, max_length=120)
    destination: str = Field(..., min_length=2, max_length=120)
    start_date: str = Field(..., description="ISO date string YYYY-MM-DD")
    num_days: int = Field(..., ge=1, le=21)
    num_travellers: int = Field(..., ge=1, le=20)
    total_budget_inr: float = Field(..., ge=100.0)
    preferences: list[str] = Field(default_factory=list)
    transport_preference: str = Field(..., min_length=2, max_length=80)
    pacing: str = Field(default="Balanced")
    extra_notes: str = Field(default="")

    @field_validator("origin", "destination", "transport_preference")
    @classmethod
    def strip_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be empty.")
        return cleaned


# Note: Agent response schemas avoid JSON-schema numeric min/max (`Field(ge=..., le=...)`)
# so Gemini's server-side constrained-decoding grammar compiles quickly without 504 timeouts.
# Numeric bounds are instead clamped/validated in Python via `@field_validator`.


# ---------------------------------------------------------------------------
# 1. Research Agent Models
# ---------------------------------------------------------------------------


class Attraction(BaseModel):
    name: str
    category: str
    neighborhood: str
    description: str
    recommended_duration_hours: float
    estimated_entry_cost_inr_per_person: float
    best_time_of_day: str
    latitude: float
    longitude: float
    why_recommended: str

    @field_validator("recommended_duration_hours")
    @classmethod
    def _clamp_duration(cls, v: float) -> float:
        return max(0.5, min(12.0, float(v)))

    @field_validator("estimated_entry_cost_inr_per_person")
    @classmethod
    def _non_neg_cost(cls, v: float) -> float:
        return max(0.0, float(v))


class Restaurant(BaseModel):
    name: str
    cuisine: str
    neighborhood: str
    signature_dishes: str
    price_tier: str
    estimated_cost_inr_per_person: float
    latitude: float
    longitude: float

    @field_validator("estimated_cost_inr_per_person")
    @classmethod
    def _non_neg_cost(cls, v: float) -> float:
        return max(0.0, float(v))


class Activity(BaseModel):
    name: str
    category: str
    neighborhood: str
    description: str
    duration_hours: float
    estimated_cost_inr_per_person: float
    latitude: float
    longitude: float

    @field_validator("duration_hours")
    @classmethod
    def _clamp_duration(cls, v: float) -> float:
        return max(0.5, min(12.0, float(v)))

    @field_validator("estimated_cost_inr_per_person")
    @classmethod
    def _non_neg_cost(cls, v: float) -> float:
        return max(0.0, float(v))


class DestinationResearch(BaseModel):
    destination_name: str
    country_or_region: str
    overview: str
    seasonal_weather_note: str
    local_language_and_currency: str
    destination_center_lat: float
    destination_center_lng: float
    famous_attractions: list[Attraction]
    recommended_restaurants: list[Restaurant]
    suggested_activities: list[Activity]
    local_tips: list[str]
    packing_suggestions: list[str]


# ---------------------------------------------------------------------------
# 2. Budget Agent Models
# ---------------------------------------------------------------------------


class BudgetCategoryBreakdown(BaseModel):
    category: str
    allocated_target_inr: float
    estimated_cost_inr: float
    notes: str
    cost_driver: str

    @field_validator("allocated_target_inr", "estimated_cost_inr")
    @classmethod
    def _non_neg_amount(cls, v: float) -> float:
        return max(0.0, float(v))


class DailyBudgetEstimate(BaseModel):
    day_number: int
    transport_inr: float
    accommodation_inr: float
    food_inr: float
    activities_inr: float
    total_inr: float

    @field_validator("day_number")
    @classmethod
    def _min_day(cls, v: int) -> int:
        return max(1, int(v))

    @field_validator("transport_inr", "accommodation_inr", "food_inr", "activities_inr", "total_inr")
    @classmethod
    def _non_neg(cls, v: float) -> float:
        return max(0.0, float(v))


class BudgetPlan(BaseModel):
    total_budget_inr: float
    estimated_total_inr: float
    transport_inr: float
    accommodation_inr: float
    food_inr: float
    activities_inr: float
    contingency_buffer_inr: float
    remaining_or_shortfall_inr: float
    is_within_budget: bool
    budget_tier: str
    per_person_estimated_inr: float
    per_day_estimated_inr: float
    category_breakdown: list[BudgetCategoryBreakdown]
    daily_estimates: list[DailyBudgetEstimate]
    estimate_disclaimer: str
    cost_saving_tips: list[str]
    budget_warnings: list[str]


# ---------------------------------------------------------------------------
# 3. Itinerary Agent Models
# ---------------------------------------------------------------------------


class ItineraryStop(BaseModel):
    time_slot: str
    period: str
    place_name: str
    category: str
    neighborhood: str
    description: str
    duration_hours: float
    estimated_cost_inr_per_person: float
    latitude: float
    longitude: float
    transport_note: str

    @field_validator("duration_hours")
    @classmethod
    def _clamp_duration(cls, v: float) -> float:
        return max(0.25, min(14.0, float(v)))

    @field_validator("estimated_cost_inr_per_person")
    @classmethod
    def _non_neg_cost(cls, v: float) -> float:
        return max(0.0, float(v))


class DayItinerary(BaseModel):
    day_number: int
    date_label: str
    theme_title: str
    area_focus: str
    stops: list[ItineraryStop]
    day_estimated_spend_inr: float
    day_notes: str

    @field_validator("day_number")
    @classmethod
    def _min_day(cls, v: int) -> int:
        return max(1, int(v))

    @field_validator("day_estimated_spend_inr")
    @classmethod
    def _non_neg(cls, v: float) -> float:
        return max(0.0, float(v))


class ItineraryPlan(BaseModel):
    trip_title: str
    summary: str
    days: list[DayItinerary]
    pacing_assessment: str


# ---------------------------------------------------------------------------
# 4. Route Agent Models
# ---------------------------------------------------------------------------


class RouteStop(BaseModel):
    day_number: int
    stop_order: int
    place_name: str
    category: str
    neighborhood: str
    time_slot: str
    latitude: float
    longitude: float
    distance_from_prev_km: float
    estimated_transit_mins: int
    recommended_mode: str


class DailyRoute(BaseModel):
    day_number: int
    theme_title: str
    total_distance_km: float
    total_transit_mins: int
    recommended_local_transport: str
    ordered_stops: list[RouteStop]
    route_rationale: str


class RoutePlan(BaseModel):
    origin_name: str
    origin_lat: float
    origin_lng: float
    destination_name: str
    destination_lat: float
    destination_lng: float
    intercity_distance_km: float
    daily_routes: list[DailyRoute]
    optimization_summary: str


# ---------------------------------------------------------------------------
# 5. Coordinator Agent & Persistence Models
# ---------------------------------------------------------------------------


class DailyRouteAdvice(BaseModel):
    day_number: int
    recommended_local_transport: str
    route_rationale: str

    @field_validator("day_number")
    @classmethod
    def _min_day(cls, v: int) -> int:
        return max(1, int(v))


class RouteAdvice(BaseModel):
    daily_advice: list[DailyRouteAdvice]
    optimization_summary: str


class CoordinatorReview(BaseModel):
    """Structured review produced by the AI Coordinator Agent."""

    approved: bool
    quality_score: int
    budget_status: str
    issues_found: list[str]
    revision_instructions: str
    strengths: list[str]
    final_advisory_note: str

    @field_validator("quality_score")
    @classmethod
    def _clamp_score(cls, v: int) -> int:
        return max(1, min(100, int(v)))


class AgentTraceEntry(BaseModel):
    pass_number: int
    agent_name: str
    status: str
    duration_ms: int
    summary: str
    details: dict[str, Any] = Field(default_factory=dict)
    timestamp: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds")
    )


class TripPlanResult(BaseModel):
    trip_id: int | None = None
    request: TripRequest
    research: DestinationResearch
    budget: BudgetPlan
    itinerary: ItineraryPlan
    route: RoutePlan
    coordinator_status: str
    coordinator_summary: str
    revisions_performed: int = 0
    agent_traces: list[AgentTraceEntry] = Field(default_factory=list)
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds")
    )


class TripSummary(BaseModel):
    id: int
    origin: str
    destination: str
    start_date: str
    num_days: int
    num_travellers: int
    budget_inr: float
    estimated_cost_inr: float
    transport_preference: str
    preferences: list[str]
    coordinator_status: str
    revisions_count: int
    created_at: str
