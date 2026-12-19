"""4. Route Agent: Orders stops practically per day, computes distances, and builds map routes."""

from __future__ import annotations

from agents.base_agent import BaseAgent
from models.schemas import (
    AgentTraceEntry,
    DailyRoute,
    DestinationResearch,
    ItineraryPlan,
    ItineraryStop,
    RouteAdvice,
    RoutePlan,
    RouteStop,
    TripRequest,
)
from services.gemini_service import GeminiService
from services.geocoding_service import (
    GeocodingService,
    estimate_transit_minutes,
    haversine_km,
)


class RouteAgent(BaseAgent):
    """Optimizes intra-day travel order and produces interactive route data."""

    agent_name = "Route Agent"

    def __init__(self, gemini: GeminiService, geocoder: GeocodingService) -> None:
        super().__init__(gemini)
        self.geocoder = geocoder

    def run(
        self,
        request: TripRequest,
        research: DestinationResearch,
        itinerary: ItineraryPlan,
        pass_number: int = 1,
    ) -> tuple[RoutePlan, ItineraryPlan, AgentTraceEntry]:
        """Optimize daily stop sequences, compute travel legs, and enrich with Gemini route advice."""

        def _execute() -> tuple[RoutePlan, ItineraryPlan]:
            origin_lat, origin_lng = self.geocoder.resolve_city_coords(request.origin)
            dest_lat, dest_lng = self.geocoder.resolve_city_coords(
                request.destination,
                fallback_lat=research.destination_center_lat,
                fallback_lng=research.destination_center_lng,
            )
            intercity_km = haversine_km(origin_lat, origin_lng, dest_lat, dest_lng)

            daily_routes: list[DailyRoute] = []
            for day in itinerary.days:
                ordered_itinerary_stops = self._optimize_day_order(day.stops)
                day.stops = ordered_itinerary_stops

                route_stops: list[RouteStop] = []
                total_dist = 0.0
                total_mins = 0
                prev_lat, prev_lng = None, None

                for idx, stop in enumerate(ordered_itinerary_stops, start=1):
                    if prev_lat is None or prev_lng is None:
                        leg_km = 0.0
                        leg_mins = 0
                    else:
                        leg_km = haversine_km(prev_lat, prev_lng, stop.latitude, stop.longitude)
                        leg_mins = estimate_transit_minutes(leg_km, stop.transport_note or "Cab / Auto")
                    total_dist = round(total_dist + leg_km, 2)
                    total_mins += leg_mins
                    prev_lat, prev_lng = stop.latitude, stop.longitude

                    route_stops.append(
                        RouteStop(
                            day_number=day.day_number,
                            stop_order=idx,
                            place_name=stop.place_name,
                            category=stop.category,
                            neighborhood=stop.neighborhood,
                            time_slot=stop.time_slot,
                            latitude=stop.latitude,
                            longitude=stop.longitude,
                            distance_from_prev_km=leg_km,
                            estimated_transit_mins=leg_mins,
                            recommended_mode=stop.transport_note or "Local Cab / Auto",
                        )
                    )

                daily_routes.append(
                    DailyRoute(
                        day_number=day.day_number,
                        theme_title=day.theme_title,
                        total_distance_km=total_dist,
                        total_transit_mins=total_mins,
                        recommended_local_transport="Local Cab / Auto / Metro",
                        ordered_stops=route_stops,
                        route_rationale=f"Ordered sequentially within {day.area_focus} to minimize backtracking.",
                    )
                )

            # Enrich route rationale and local transport tips via Gemini (with resilient deterministic fallback)
            try:
                advice = self._get_gemini_route_advice(request, daily_routes, intercity_km)
                advice_map = {a.day_number: a for a in advice.daily_advice}
                for dr in daily_routes:
                    matched = advice_map.get(dr.day_number)
                    if matched:
                        dr.recommended_local_transport = matched.recommended_local_transport
                        dr.route_rationale = matched.route_rationale
                opt_summary = advice.optimization_summary
            except Exception:
                opt_summary = (
                    f"Spatially ordered daily stops within {research.destination_name or request.destination} "
                    "using nearest-neighbor Haversine clustering to minimize backtracking."
                )

            route_plan = RoutePlan(
                origin_name=request.origin,
                origin_lat=round(origin_lat, 6),
                origin_lng=round(origin_lng, 6),
                destination_name=research.destination_name or request.destination,
                destination_lat=round(dest_lat, 6),
                destination_lng=round(dest_lng, 6),
                intercity_distance_km=intercity_km,
                daily_routes=daily_routes,
                optimization_summary=opt_summary,
            )
            return route_plan, itinerary

        (route_plan, updated_itinerary), duration_ms = self._run_timed(_execute)
        total_local_km = round(sum(d.total_distance_km for d in route_plan.daily_routes), 2)
        trace = self.make_trace(
            pass_number=pass_number,
            status="COMPLETED",
            duration_ms=duration_ms,
            summary=(
                f"Mapped {route_plan.intercity_distance_km:,.0f} km corridor ({request.origin} -> "
                f"{route_plan.destination_name}) and optimized {len(route_plan.daily_routes)} daily routes "
                f"({total_local_km:,.1f} km total intra-city travel)."
            ),
            details={
                "intercity_distance_km": route_plan.intercity_distance_km,
                "total_local_distance_km": total_local_km,
                "days_mapped": len(route_plan.daily_routes),
            },
        )
        return route_plan, updated_itinerary, trace

    def _optimize_day_order(self, stops: list[ItineraryStop]) -> list[ItineraryStop]:
        """Optimize spatial ordering within each time period (Morning/Afternoon/Evening) to cut backtracking."""
        if len(stops) <= 2:
            return stops

        # Group consecutive stops sharing the same period so we never put dinner in the morning,
        # while optimizing sightseeing clusters inside each time window starting from the previous anchor.
        period_groups: list[list[ItineraryStop]] = []
        for stop in stops:
            key = stop.period.strip().lower()
            if not period_groups or period_groups[-1][0].period.strip().lower() != key:
                period_groups.append([stop])
            else:
                period_groups[-1].append(stop)

        ordered: list[ItineraryStop] = []
        anchor: tuple[float, float] | None = None

        for group in period_groups:
            if len(group) == 1:
                ordered.append(group[0])
                anchor = (group[0].latitude, group[0].longitude)
                continue

            # Nearest-neighbor sort within the same period starting from previous period's final stop.
            remaining = list(group)
            group_sorted: list[ItineraryStop] = []

            if anchor is None:
                # Keep first stop (often arrival/hotel/morning kickoff) as starting point.
                first = remaining.pop(0)
                group_sorted.append(first)
                anchor = (first.latitude, first.longitude)

            while remaining:
                nearest_idx = min(
                    range(len(remaining)),
                    key=lambda idx: haversine_km(
                        anchor[0], anchor[1], remaining[idx].latitude, remaining[idx].longitude  # type: ignore[index]
                    ),
                )
                chosen = remaining.pop(nearest_idx)
                group_sorted.append(chosen)
                anchor = (chosen.latitude, chosen.longitude)

            # Preserve original period time slots cleanly onto the spatially ordered stops
            original_slots = [s.time_slot for s in group]
            for idx, st_item in enumerate(group_sorted):
                st_item.time_slot = original_slots[idx]

            ordered.extend(group_sorted)

        return ordered

    def _get_gemini_route_advice(
        self,
        request: TripRequest,
        daily_routes: list[DailyRoute],
        intercity_km: float,
    ) -> RouteAdvice:
        """Ask Gemini Route Agent for practical local transit modes and route optimization rationale."""
        routes_digest = []
        for dr in daily_routes:
            stops_str = " -> ".join(
                f"{s.stop_order}. {s.place_name} ({s.neighborhood}, +{s.distance_from_prev_km} km)"
                for s in dr.ordered_stops
            )
            routes_digest.append(
                f"Day {dr.day_number} ({dr.theme_title}, {dr.total_distance_km} km total): {stops_str}"
            )

        system_instruction = (
            "You are the Route Agent in SmartTrip AI. Review the spatially ordered daily stops and "
            "recommend practical local transport options and concise route rationales."
        )
        user_prompt = (
            f"Trip: {request.origin} -> {request.destination} (~{intercity_km:,.0f} km straight-line distance).\n"
            f"User transport preference: {request.transport_preference}\n"
            f"Travellers: {request.num_travellers}\n\n"
            f"Ordered daily routes:\n" + "\n".join(routes_digest) + "\n\n"
            f"For each day, recommend the best practical local transport mode (e.g., Metro + Walking, Auto-rickshaw, "
            f"Pre-booked Cab) and give a 1-2 sentence rationale explaining why this sequence flows smoothly. "
            f"Also write a concise overall `optimization_summary`."
        )
        return self.gemini.generate_structured(
            system_instruction=system_instruction,
            user_prompt=user_prompt,
            response_schema=RouteAdvice,
            temperature=0.2,
            max_output_tokens=700,
        )
