"""1. Research Agent: Researches destination, attractions, dining, and activities."""

from __future__ import annotations

from agents.base_agent import BaseAgent
from models.schemas import AgentTraceEntry, DestinationResearch, TripRequest
from services.gemini_service import GeminiService
from services.geocoding_service import GeocodingService


class ResearchAgent(BaseAgent):
    """Gathers structured destination intelligence tailored to user preferences."""

    agent_name = "Research Agent"

    def __init__(self, gemini: GeminiService, geocoder: GeocodingService) -> None:
        super().__init__(gemini)
        self.geocoder = geocoder

    def run(
        self,
        request: TripRequest,
        pass_number: int = 1,
    ) -> tuple[DestinationResearch, AgentTraceEntry]:
        """Research the destination and return sanitized attractions, restaurants, and activities."""

        def _execute() -> DestinationResearch:
            prefs = ", ".join(request.preferences) if request.preferences else "General sightseeing, local food"
            system_instruction = (
                "You are the Destination Research Agent in SmartTrip AI, an expert travel researcher. "
                "Provide accurate, grounded, culturally aware travel research for the requested destination. "
                "Use realistic geographic coordinates (latitude and longitude) located INSIDE or immediately around "
                "the destination city/region. Provide estimated entry fees and meal costs in INR (Indian Rupees) "
                "as realistic ballpark planning figures, never claiming live booking availability or live ticket prices."
            )
            user_prompt = (
                f"Research the destination for this trip:\n"
                f"- Starting Location: {request.origin}\n"
                f"- Destination: {request.destination}\n"
                f"- Travel Start Date: {request.start_date}\n"
                f"- Duration: {request.num_days} days\n"
                f"- Travellers: {request.num_travellers}\n"
                f"- Total Budget Target: INR {request.total_budget_inr:,.0f}\n"
                f"- Travel Preferences: {prefs}\n"
                f"- Preferred Transport: {request.transport_preference}\n"
                f"- Extra Notes: {request.extra_notes or 'None'}\n\n"
                f"Requirements (keep descriptions concise, ~12-18 words each):\n"
                f"1. Brief destination overview, weather for {request.start_date}, local language/currency, and center coordinates.\n"
                f"2. Identify 5 to 6 famous tourist attractions matching user preferences.\n"
                f"3. Suggest 3 to 4 varied restaurants/cafes with signature dishes.\n"
                f"4. Suggest 3 curated activities aligned with user preferences.\n"
                f"5. Include 3 practical local tips and 3 packing suggestions.\n"
                f"6. Ensure all coordinates are accurate real-world coordinates in {request.destination}."
            )
            research = self.gemini.generate_structured(
                system_instruction=system_instruction,
                user_prompt=user_prompt,
                response_schema=DestinationResearch,
                temperature=0.3,
                max_output_tokens=2200,
            )
            return self._sanitize_coordinates(research, request.destination)

        research, duration_ms = self._run_timed(_execute)
        trace = self.make_trace(
            pass_number=pass_number,
            status="COMPLETED",
            duration_ms=duration_ms,
            summary=(
                f"Researched {research.destination_name}: found {len(research.famous_attractions)} attractions, "
                f"{len(research.recommended_restaurants)} restaurants, and {len(research.suggested_activities)} activities."
            ),
            details={
                "destination": research.destination_name,
                "attractions_count": len(research.famous_attractions),
                "restaurants_count": len(research.recommended_restaurants),
                "activities_count": len(research.suggested_activities),
            },
        )
        return research, trace

    def _sanitize_coordinates(
        self, research: DestinationResearch, destination_query: str
    ) -> DestinationResearch:
        """Verify destination center and clamp/resolve any outlier attraction/restaurant coordinates."""
        center_lat, center_lng = self.geocoder.resolve_city_coords(
            destination_query,
            fallback_lat=research.destination_center_lat,
            fallback_lng=research.destination_center_lng,
        )
        research.destination_center_lat = round(center_lat, 6)
        research.destination_center_lng = round(center_lng, 6)

        # Keep network geocoding bounded to outliers so research stays fast.
        network_lookups_remaining = 2
        for item in [
            *research.famous_attractions,
            *research.recommended_restaurants,
            *research.suggested_activities,
        ]:
            do_lookup = network_lookups_remaining > 0
            new_lat, new_lng = self.geocoder.sanitize_stop_coords(
                place_name=item.name,
                destination_name=research.destination_name or destination_query,
                candidate_lat=item.latitude,
                candidate_lng=item.longitude,
                center_lat=center_lat,
                center_lng=center_lng,
                attempt_network_lookup=do_lookup,
            )
            if (new_lat, new_lng) != (round(item.latitude, 6), round(item.longitude, 6)) and do_lookup:
                network_lookups_remaining -= 1
            item.latitude = new_lat
            item.longitude = new_lng

        return research
