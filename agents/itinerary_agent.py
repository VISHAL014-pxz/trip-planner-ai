"""3. Itinerary Agent: Builds a logical day-wise schedule aligned with interests and budget."""

from __future__ import annotations

from datetime import date, timedelta

from agents.base_agent import BaseAgent
from models.schemas import (
    AgentTraceEntry,
    BudgetPlan,
    DayItinerary,
    DestinationResearch,
    ItineraryPlan,
    TripRequest,
)
from services.gemini_service import GeminiService
from services.geocoding_service import GeocodingService


class ItineraryAgent(BaseAgent):
    """Generates a structured, time-slotted, preference-aware day-by-day itinerary."""

    agent_name = "Itinerary Agent"

    def __init__(self, gemini: GeminiService, geocoder: GeocodingService) -> None:
        super().__init__(gemini)
        self.geocoder = geocoder

    def run(
        self,
        request: TripRequest,
        research: DestinationResearch,
        budget: BudgetPlan,
        pass_number: int = 1,
        revision_feedback: str = "",
    ) -> tuple[ItineraryPlan, AgentTraceEntry]:
        """Generate a complete day-wise schedule for days 1..num_days."""

        def _execute() -> ItineraryPlan:
            attractions_text = "\n".join(
                f"- {a.name} [{a.category} | {a.neighborhood} | {a.best_time_of_day} | "
                f"{a.recommended_duration_hours}h | est INR {a.estimated_entry_cost_inr_per_person:.0f}/p | "
                f"({a.latitude}, {a.longitude})]: {a.description}"
                for a in research.famous_attractions
            )
            restaurants_text = "\n".join(
                f"- {r.name} [{r.cuisine} | {r.neighborhood} | {r.price_tier} | "
                f"est INR {r.estimated_cost_inr_per_person:.0f}/p | ({r.latitude}, {r.longitude})]"
                for r in research.recommended_restaurants
            )
            activities_text = "\n".join(
                f"- {act.name} [{act.category} | {act.neighborhood} | {act.duration_hours}h | "
                f"est INR {act.estimated_cost_inr_per_person:.0f}/p | ({act.latitude}, {act.longitude})]"
                for act in research.suggested_activities
            )

            date_labels = self._build_date_labels(request.start_date, request.num_days)
            revision_block = ""
            if revision_feedback.strip():
                revision_block = (
                    "\n\nCOORDINATOR REVISION FEEDBACK (MUST ADDRESS):\n"
                    f"{revision_feedback.strip()}\n"
                    "Update stops, replace expensive paid activities/restaurants with budget-friendly options if needed, "
                    "and ensure schedule pacing and budget limits are strictly respected."
                )

            system_instruction = (
                "You are the Itinerary Agent in SmartTrip AI. Design practical, geographically clustered "
                "day-wise travel itineraries. Group nearby attractions on the same day to minimize travel fatigue. "
                "Include arrival context on Day 1, dining breaks, rest/pacing balance, and departure wrap-up on the final day. "
                "Every stop must have realistic time_slot, period (Morning/Afternoon/Evening/Transit), neighborhood, "
                "duration_hours, estimated_cost_inr_per_person, and valid coordinates in the destination."
            )
            user_prompt = (
                f"Build a {request.num_days}-day itinerary for:\n"
                f"- Origin -> Destination: {request.origin} -> {request.destination}\n"
                f"- Dates: {', '.join(date_labels)}\n"
                f"- Travellers: {request.num_travellers}\n"
                f"- Preferences: {', '.join(request.preferences) or 'Balanced sightseeing & culture'}\n"
                f"- Transport Preference: {request.transport_preference}\n"
                f"- Pacing: {request.pacing}\n"
                f"- Budget Guidance: Tier={budget.budget_tier}, Food Budget=INR {budget.food_inr:,.0f}, "
                f"Activities Budget=INR {budget.activities_inr:,.0f} (for {request.num_travellers} traveller(s) total)\n"
                f"- Extra Notes: {request.extra_notes or 'None'}\n\n"
                f"Available Attractions:\n{attractions_text}\n\n"
                f"Available Restaurants:\n{restaurants_text}\n\n"
                f"Available Activities:\n{activities_text}\n"
                f"{revision_block}\n\n"
                f"Strict Rules:\n"
                f"1. Output EXACTLY {request.num_days} days numbered 1 to {request.num_days}.\n"
                f"2. Each day should have 3 to 4 well-paced stops (Morning, Afternoon, Evening) with crisp descriptions (<15 words each).\n"
                f"3. Keep total activity + dining spend aligned with Food (INR {budget.food_inr:,.0f}) "
                f"and Activities (INR {budget.activities_inr:,.0f}) allowances.\n"
                f"4. Reuse coordinates from the researched places wherever applicable."
            )

            itinerary = self.gemini.generate_structured(
                system_instruction=system_instruction,
                user_prompt=user_prompt,
                response_schema=ItineraryPlan,
                temperature=0.3,
                max_output_tokens=2600,
            )
            return self._normalize_itinerary(itinerary, request, research, date_labels)

        itinerary_plan, duration_ms = self._run_timed(_execute)
        total_stops = sum(len(d.stops) for d in itinerary_plan.days)
        trace = self.make_trace(
            pass_number=pass_number,
            status="COMPLETED",
            duration_ms=duration_ms,
            summary=(
                f"Generated {len(itinerary_plan.days)}-day itinerary '{itinerary_plan.trip_title}' "
                f"with {total_stops} scheduled stops."
            ),
            details={
                "days_count": len(itinerary_plan.days),
                "total_stops": total_stops,
                "pacing_assessment": itinerary_plan.pacing_assessment,
            },
        )
        return itinerary_plan, trace

    @staticmethod
    def _build_date_labels(start_date_str: str, num_days: int) -> list[str]:
        try:
            start = date.fromisoformat(start_date_str)
        except ValueError:
            start = date.today()
        return [
            f"Day {idx + 1} · {(start + timedelta(days=idx)).strftime('%d %b %Y (%a)')}"
            for idx in range(num_days)
        ]

    def _normalize_itinerary(
        self,
        itinerary: ItineraryPlan,
        request: TripRequest,
        research: DestinationResearch,
        date_labels: list[str],
    ) -> ItineraryPlan:
        """Sort days, ensure date labels and stop coordinates are sanitized, and recalculate day spend."""
        itinerary.days.sort(key=lambda d: d.day_number)

        # Ensure every day has accurate date label and valid stop coords
        center_lat = research.destination_center_lat
        center_lng = research.destination_center_lng

        # Index researched coordinates by lowercase name for exact coordinate reuse
        known_coords: dict[str, tuple[float, float]] = {}
        for item in [
            *research.famous_attractions,
            *research.recommended_restaurants,
            *research.suggested_activities,
        ]:
            known_coords[item.name.strip().lower()] = (item.latitude, item.longitude)

        normalized_days: list[DayItinerary] = []
        for idx, day in enumerate(itinerary.days[: request.num_days]):
            day.day_number = idx + 1
            if idx < len(date_labels):
                day.date_label = date_labels[idx]

            day_spend = 0.0
            for stop in day.stops:
                matched = known_coords.get(stop.place_name.strip().lower())
                if matched:
                    stop.latitude, stop.longitude = matched
                else:
                    stop.latitude, stop.longitude = self.geocoder.sanitize_stop_coords(
                        place_name=stop.place_name,
                        destination_name=research.destination_name,
                        candidate_lat=stop.latitude,
                        candidate_lng=stop.longitude,
                        center_lat=center_lat,
                        center_lng=center_lng,
                        attempt_network_lookup=False,
                    )
                stop.estimated_cost_inr_per_person = round(max(0.0, stop.estimated_cost_inr_per_person), 2)
                day_spend += stop.estimated_cost_inr_per_person * request.num_travellers

            day.day_estimated_spend_inr = round(day_spend, 2)
            normalized_days.append(day)

        itinerary.days = normalized_days
        return itinerary
