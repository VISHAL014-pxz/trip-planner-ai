"""Shared test helpers and sample TripPlanResult builders for unit tests."""

from __future__ import annotations

from models.schemas import (
    Activity,
    AgentTraceEntry,
    Attraction,
    BudgetCategoryBreakdown,
    BudgetPlan,
    DailyBudgetEstimate,
    DailyRoute,
    DayItinerary,
    DestinationResearch,
    ItineraryPlan,
    ItineraryStop,
    Restaurant,
    RoutePlan,
    RouteStop,
    TripPlanResult,
    TripRequest,
)


def make_sample_request(budget_inr: float = 30000.0) -> TripRequest:
    return TripRequest(
        origin="Bengaluru",
        destination="Jaipur",
        start_date="2026-12-25",
        num_days=2,
        num_travellers=2,
        total_budget_inr=budget_inr,
        preferences=["Heritage & Culture", "Food & Culinary"],
        transport_preference="Train",
        pacing="Balanced",
    )


def make_sample_research() -> DestinationResearch:
    return DestinationResearch(
        destination_name="Jaipur",
        country_or_region="Rajasthan, India",
        overview="The Pink City known for forts, palaces, and Rajasthani hospitality.",
        seasonal_weather_note="Pleasant cool winter days (~12-24°C) in late December.",
        local_language_and_currency="Hindi / Rajasthani · INR",
        destination_center_lat=26.9124,
        destination_center_lng=75.7873,
        famous_attractions=[
            Attraction(
                name="Amer Fort",
                category="Heritage",
                neighborhood="Amer",
                description="Hilltop Rajput fort overlooking Maota Lake.",
                recommended_duration_hours=2.5,
                estimated_entry_cost_inr_per_person=100.0,
                best_time_of_day="Morning",
                latitude=26.9855,
                longitude=75.8513,
                why_recommended="Iconic architecture and panoramic views.",
            ),
            Attraction(
                name="Hawa Mahal",
                category="Landmark",
                neighborhood="Old City",
                description="Palace of Winds with intricate sandstone jharokhas.",
                recommended_duration_hours=1.0,
                estimated_entry_cost_inr_per_person=50.0,
                best_time_of_day="Morning",
                latitude=26.9239,
                longitude=75.8267,
                why_recommended="Signature Jaipur landmark.",
            ),
            Attraction(
                name="City Palace",
                category="Museum & Palace",
                neighborhood="Old City",
                description="Royal courtyard complex and museum.",
                recommended_duration_hours=2.0,
                estimated_entry_cost_inr_per_person=300.0,
                best_time_of_day="Afternoon",
                latitude=26.9258,
                longitude=75.8237,
                why_recommended="Rich royal artifacts and courtyards.",
            ),
            Attraction(
                name="Nahargarh Fort",
                category="Viewpoint",
                neighborhood="Aravalli Hills",
                description="Sunset viewpoint overlooking the Jaipur skyline.",
                recommended_duration_hours=2.0,
                estimated_entry_cost_inr_per_person=50.0,
                best_time_of_day="Evening",
                latitude=26.9373,
                longitude=75.8155,
                why_recommended="Best sunset vista in the city.",
            ),
        ],
        recommended_restaurants=[
            Restaurant(
                name="Laxmi Misthan Bhandar",
                cuisine="Rajasthani",
                neighborhood="Johari Bazaar",
                signature_dishes="Dal Baati Churma, Ghewar",
                price_tier="Budget",
                estimated_cost_inr_per_person=350.0,
                latitude=26.9195,
                longitude=75.8249,
            ),
            Restaurant(
                name="Tapri Central",
                cuisine="Cafe & Indian",
                neighborhood="C-Scheme",
                signature_dishes="Masala Chai, Vada Pav",
                price_tier="Mid-range",
                estimated_cost_inr_per_person=450.0,
                latitude=26.9068,
                longitude=75.8027,
            ),
        ],
        suggested_activities=[
            Activity(
                name="Johari Bazaar Walk",
                category="Shopping & Culture",
                neighborhood="Old City",
                description="Guided or self-paced stroll through pink bazaars.",
                duration_hours=1.5,
                estimated_cost_inr_per_person=0.0,
                latitude=26.9212,
                longitude=75.8258,
            )
        ],
        local_tips=["Start early at Amer Fort before noon crowds."],
        packing_suggestions=["Light jacket for crisp mornings and evenings."],
    )


def make_sample_budget(
    total_budget_inr: float = 30000.0,
    estimated_total_inr: float = 26000.0,
) -> BudgetPlan:
    # Split estimated_total proportionally
    transport = round(estimated_total_inr * 0.35, 2)
    stay = round(estimated_total_inr * 0.30, 2)
    food = round(estimated_total_inr * 0.20, 2)
    activities = round(estimated_total_inr * 0.10, 2)
    contingency = round(estimated_total_inr - (transport + stay + food + activities), 2)
    within = estimated_total_inr <= total_budget_inr
    return BudgetPlan(
        total_budget_inr=total_budget_inr,
        estimated_total_inr=estimated_total_inr,
        transport_inr=transport,
        accommodation_inr=stay,
        food_inr=food,
        activities_inr=activities,
        contingency_buffer_inr=contingency,
        remaining_or_shortfall_inr=round(total_budget_inr - estimated_total_inr, 2),
        is_within_budget=within,
        budget_tier="Budget-Smart" if within else "Tight / Exceeds Target",
        per_person_estimated_inr=round(estimated_total_inr / 2.0, 2),
        per_day_estimated_inr=round(estimated_total_inr / 2.0, 2),
        category_breakdown=[
            BudgetCategoryBreakdown(
                category="Transport",
                allocated_target_inr=round(total_budget_inr * 0.35, 2),
                estimated_cost_inr=transport,
                notes="Estimated train + local auto/cab",
                cost_driver="Inter-city rail estimate",
            ),
            BudgetCategoryBreakdown(
                category="Accommodation",
                allocated_target_inr=round(total_budget_inr * 0.30, 2),
                estimated_cost_inr=stay,
                notes="Estimated 1-2 nights mid-budget stay",
                cost_driver="Standard guesthouse/hotel",
            ),
            BudgetCategoryBreakdown(
                category="Food",
                allocated_target_inr=round(total_budget_inr * 0.20, 2),
                estimated_cost_inr=food,
                notes="Estimated local dining",
                cost_driver="2 travellers x 2 days",
            ),
            BudgetCategoryBreakdown(
                category="Activities",
                allocated_target_inr=round(total_budget_inr * 0.10, 2),
                estimated_cost_inr=activities,
                notes="Estimated fort entry fees",
                cost_driver="Heritage monument tickets",
            ),
            BudgetCategoryBreakdown(
                category="Contingency",
                allocated_target_inr=round(total_budget_inr * 0.05, 2),
                estimated_cost_inr=contingency,
                notes="Miscellaneous buffer",
                cost_driver="Emergency reserve",
            ),
        ],
        daily_estimates=[
            DailyBudgetEstimate(
                day_number=1,
                transport_inr=round(transport / 2, 2),
                accommodation_inr=stay,
                food_inr=round(food / 2, 2),
                activities_inr=round(activities / 2, 2),
                total_inr=round((transport + food + activities) / 2 + stay, 2),
            ),
            DailyBudgetEstimate(
                day_number=2,
                transport_inr=round(transport / 2, 2),
                accommodation_inr=0.0,
                food_inr=round(food / 2, 2),
                activities_inr=round(activities / 2, 2),
                total_inr=round((transport + food + activities) / 2, 2),
            ),
        ],
        estimate_disclaimer="Estimated planning costs in INR only.",
        cost_saving_tips=["Use composite monument tickets."],
        budget_warnings=[] if within else ["Estimated costs exceed target budget."],
    )


def make_sample_itinerary() -> ItineraryPlan:
    return ItineraryPlan(
        trip_title="Pink City Heritage Express",
        summary="A curated 2-day Jaipur itinerary balancing forts, bazaars, and cuisine.",
        days=[
            DayItinerary(
                day_number=1,
                date_label="Day 1 · 25 Dec 2026 (Fri)",
                theme_title="Amer & Old City Icons",
                area_focus="Amer & Old City",
                stops=[
                    ItineraryStop(
                        time_slot="09:00 AM - 11:30 AM",
                        period="Morning",
                        place_name="Amer Fort",
                        category="Attraction",
                        neighborhood="Amer",
                        description="Explore Sheesh Mahal and courtyards.",
                        duration_hours=2.5,
                        estimated_cost_inr_per_person=100.0,
                        latitude=26.9855,
                        longitude=75.8513,
                        transport_note="Cab or bus from Jaipur Junction",
                    ),
                    ItineraryStop(
                        time_slot="12:30 PM - 02:00 PM",
                        period="Afternoon",
                        place_name="Laxmi Misthan Bhandar",
                        category="Dining",
                        neighborhood="Johari Bazaar",
                        description="Traditional Rajasthani lunch.",
                        duration_hours=1.5,
                        estimated_cost_inr_per_person=350.0,
                        latitude=26.9195,
                        longitude=75.8249,
                        transport_note="Auto-rickshaw to Old City",
                    ),
                    ItineraryStop(
                        time_slot="04:30 PM - 06:30 PM",
                        period="Evening",
                        place_name="Nahargarh Fort",
                        category="Attraction",
                        neighborhood="Aravalli Hills",
                        description="Sunset overlook over Jaipur.",
                        duration_hours=2.0,
                        estimated_cost_inr_per_person=50.0,
                        latitude=26.9373,
                        longitude=75.8155,
                        transport_note="Cab up Nahargarh road",
                    ),
                ],
                day_estimated_spend_inr=1000.0,
                day_notes="Start early to beat fort queues.",
            ),
            DayItinerary(
                day_number=2,
                date_label="Day 2 · 26 Dec 2026 (Sat)",
                theme_title="Royal Palaces & Markets",
                area_focus="Old City & C-Scheme",
                stops=[
                    ItineraryStop(
                        time_slot="09:00 AM - 10:00 AM",
                        period="Morning",
                        place_name="Hawa Mahal",
                        category="Attraction",
                        neighborhood="Old City",
                        description="Morning photo walk at Palace of Winds.",
                        duration_hours=1.0,
                        estimated_cost_inr_per_person=50.0,
                        latitude=26.9239,
                        longitude=75.8267,
                        transport_note="Walk or e-rickshaw",
                    ),
                    ItineraryStop(
                        time_slot="10:30 AM - 12:30 PM",
                        period="Morning",
                        place_name="City Palace",
                        category="Attraction",
                        neighborhood="Old City",
                        description="Visit Mubarak Mahal and Chandra Mahal.",
                        duration_hours=2.0,
                        estimated_cost_inr_per_person=300.0,
                        latitude=26.9258,
                        longitude=75.8237,
                        transport_note="Short walk from Hawa Mahal",
                    ),
                    ItineraryStop(
                        time_slot="04:00 PM - 05:30 PM",
                        period="Evening",
                        place_name="Tapri Central",
                        category="Dining",
                        neighborhood="C-Scheme",
                        description="Evening snacks and masala chai before departure.",
                        duration_hours=1.5,
                        estimated_cost_inr_per_person=450.0,
                        latitude=26.9068,
                        longitude=75.8027,
                        transport_note="Auto-rickshaw to C-Scheme",
                    ),
                ],
                day_estimated_spend_inr=1600.0,
                day_notes="Keep luggage stored cleanly before evening transit.",
            ),
        ],
        pacing_assessment="Well-balanced 2-day heritage circuit.",
    )


def make_sample_route() -> RoutePlan:
    return RoutePlan(
        origin_name="Bengaluru",
        origin_lat=12.9716,
        origin_lng=77.5946,
        destination_name="Jaipur",
        destination_lat=26.9124,
        destination_lng=75.7873,
        intercity_distance_km=1560.0,
        daily_routes=[
            DailyRoute(
                day_number=1,
                theme_title="Amer & Old City Icons",
                total_distance_km=12.5,
                total_transit_mins=45,
                recommended_local_transport="App Cab + Auto-rickshaw",
                ordered_stops=[
                    RouteStop(
                        day_number=1,
                        stop_order=1,
                        place_name="Amer Fort",
                        category="Attraction",
                        neighborhood="Amer",
                        time_slot="09:00 AM - 11:30 AM",
                        latitude=26.9855,
                        longitude=75.8513,
                        distance_from_prev_km=0.0,
                        estimated_transit_mins=0,
                        recommended_mode="Cab",
                    ),
                ],
                route_rationale="Starts north at Amer before moving south into the Old City.",
            ),
            DailyRoute(
                day_number=2,
                theme_title="Royal Palaces & Markets",
                total_distance_km=4.8,
                total_transit_mins=20,
                recommended_local_transport="Walking + E-rickshaw",
                ordered_stops=[
                    RouteStop(
                        day_number=2,
                        stop_order=1,
                        place_name="Hawa Mahal",
                        category="Attraction",
                        neighborhood="Old City",
                        time_slot="09:00 AM - 10:00 AM",
                        latitude=26.9239,
                        longitude=75.8267,
                        distance_from_prev_km=0.0,
                        estimated_transit_mins=0,
                        recommended_mode="Walk",
                    ),
                ],
                route_rationale="Clusters Old City landmarks tightly within walking distance.",
            ),
        ],
        optimization_summary="Minimized cross-city backtracking between Amer and Old City.",
    )


def make_sample_plan(
    budget_inr: float = 30000.0,
    estimated_total_inr: float = 26000.0,
) -> TripPlanResult:
    return TripPlanResult(
        request=make_sample_request(budget_inr=budget_inr),
        research=make_sample_research(),
        budget=make_sample_budget(
            total_budget_inr=budget_inr,
            estimated_total_inr=estimated_total_inr,
        ),
        itinerary=make_sample_itinerary(),
        route=make_sample_route(),
        coordinator_status="Approved",
        coordinator_summary="All checks passed within budget.",
        revisions_performed=0,
        agent_traces=[
            AgentTraceEntry(
                pass_number=1,
                agent_name="Research Agent",
                status="COMPLETED",
                duration_ms=1100,
                summary="Researched Jaipur attractions and restaurants.",
            ),
            AgentTraceEntry(
                pass_number=1,
                agent_name="AI Coordinator Agent",
                status="COMPLETED",
                duration_ms=420,
                summary="Verified budget compliance and schedule balance.",
            ),
        ],
    )
