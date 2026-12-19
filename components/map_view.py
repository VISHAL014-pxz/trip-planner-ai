"""Interactive PyDeck travel map and Route Agent sequence inspector."""

from __future__ import annotations

import pandas as pd
import pydeck as pdk
import streamlit as st

from models.schemas import RoutePlan

DAY_RGB_COLORS: list[list[int]] = [
    [15, 118, 110],   # Deep Teal (Day 1)
    [30, 58, 138],    # Corporate Navy (Day 2)
    [2, 132, 199],    # Slate Blue (Day 3)
    [217, 119, 6],    # Ochre (Day 4)
    [5, 150, 105],    # Forest (Day 5)
    [71, 85, 105],    # Slate (Day 6)
    [180, 83, 9],     # Bronze (Day 7)
]


def _day_color(day_number: int) -> list[int]:
    return DAY_RGB_COLORS[(day_number - 1) % len(DAY_RGB_COLORS)]


def render_map_view(route: RoutePlan) -> None:
    """Render interactive Carto Voyager PyDeck map and ordered transit tables."""
    st.markdown("#### Route Optimization Overview")
    st.write(route.optimization_summary)

    c1, c2, c3 = st.columns(3)
    total_local_km = sum(dr.total_distance_km for dr in route.daily_routes)
    total_stops = sum(len(dr.ordered_stops) for dr in route.daily_routes)
    c1.metric("Inter-City Corridor", f"{route.intercity_distance_km:,.0f} km")
    c2.metric("Intra-City Route Total", f"{total_local_km:,.1f} km")
    c3.metric("Mapped Route Stops", f"{total_stops}")

    ctrl1, ctrl2, ctrl3 = st.columns([1.4, 1.8, 1.2])
    with ctrl1:
        view_mode = st.radio(
            "Map Focus",
            options=["Destination Daily Routes", "Origin → Destination Corridor"],
            horizontal=False,
            key="map_view_mode",
        )
    with ctrl2:
        day_choices = ["All Days"] + [f"Day {dr.day_number}" for dr in route.daily_routes]
        selected_day = st.selectbox("Filter by Day", options=day_choices, key="map_day_filter")
    with ctrl3:
        show_paths = st.toggle("Show Route Paths", value=True, key="map_show_paths")
        show_labels = st.toggle("Show Stop Numbers", value=True, key="map_show_labels")

    filtered_routes = (
        route.daily_routes
        if selected_day == "All Days"
        else [dr for dr in route.daily_routes if f"Day {dr.day_number}" == selected_day]
    )

    point_rows: list[dict] = []
    path_rows: list[dict] = []

    for dr in filtered_routes:
        color = _day_color(dr.day_number)
        coords_seq: list[list[float]] = []
        for stop in dr.ordered_stops:
            coords_seq.append([stop.longitude, stop.latitude])
            point_rows.append(
                {
                    "day_label": f"Day {stop.day_number}",
                    "stop_num": str(stop.stop_order),
                    "badge": f"D{stop.day_number}·{stop.stop_order}",
                    "place_name": stop.place_name,
                    "category": stop.category,
                    "neighborhood": stop.neighborhood,
                    "time_slot": stop.time_slot,
                    "distance_km": f"{stop.distance_from_prev_km:.1f} km",
                    "transit_mins": f"{stop.estimated_transit_mins} mins",
                    "mode": stop.recommended_mode,
                    "latitude": stop.latitude,
                    "longitude": stop.longitude,
                    "color": color,
                }
            )
        if len(coords_seq) >= 2:
            path_rows.append(
                {
                    "day_label": f"Day {dr.day_number}: {dr.theme_title}",
                    "path": coords_seq,
                    "color": color,
                    "distance": f"{dr.total_distance_km:.1f} km",
                }
            )

    layers: list[pdk.Layer] = []

    if view_mode == "Origin → Destination Corridor":
        corridor_df = pd.DataFrame(
            [
                {
                    "origin_name": route.origin_name,
                    "destination_name": route.destination_name,
                    "from_lng": route.origin_lng,
                    "from_lat": route.origin_lat,
                    "to_lng": route.destination_lng,
                    "to_lat": route.destination_lat,
                    "distance_label": f"{route.intercity_distance_km:,.0f} km",
                }
            ]
        )
        endpoints_df = pd.DataFrame(
            [
                {
                    "place_name": f"Origin: {route.origin_name}",
                    "category": "Origin Hub",
                    "day_label": "Trip Start",
                    "neighborhood": route.origin_name,
                    "time_slot": "Departure",
                    "distance_km": "0 km",
                    "latitude": route.origin_lat,
                    "longitude": route.origin_lng,
                    "color": [37, 99, 235],
                    "badge": "START",
                },
                {
                    "place_name": f"Destination: {route.destination_name}",
                    "category": "Destination Hub",
                    "day_label": "Main Destination",
                    "neighborhood": route.destination_name,
                    "time_slot": "Arrival",
                    "distance_km": f"{route.intercity_distance_km:,.0f} km",
                    "latitude": route.destination_lat,
                    "longitude": route.destination_lng,
                    "color": [13, 148, 136],
                    "badge": "DEST",
                },
            ]
        )
        layers.append(
            pdk.Layer(
                "ArcLayer",
                data=corridor_df,
                get_source_position=["from_lng", "from_lat"],
                get_target_position=["to_lng", "to_lat"],
                get_source_color=[37, 99, 235, 210],
                get_target_color=[13, 148, 136, 210],
                get_width=4,
                pickable=True,
            )
        )
        layers.append(
            pdk.Layer(
                "ScatterplotLayer",
                data=endpoints_df,
                get_position=["longitude", "latitude"],
                get_fill_color="color",
                get_line_color=[255, 255, 255],
                stroked=True,
                line_width_min_pixels=2,
                get_radius=18000,
                radius_min_pixels=9,
                radius_max_pixels=20,
                pickable=True,
            )
        )
        layers.append(
            pdk.Layer(
                "TextLayer",
                data=endpoints_df,
                get_position=["longitude", "latitude"],
                get_text="place_name",
                get_size=14,
                get_color=[15, 23, 42],
                get_alignment_baseline="'bottom'",
                get_pixel_offset=[0, -14],
            )
        )
        mid_lat = (route.origin_lat + route.destination_lat) / 2.0
        mid_lng = (route.origin_lng + route.destination_lng) / 2.0
        zoom_level = 4.2 if route.intercity_distance_km > 800 else 5.5 if route.intercity_distance_km > 250 else 7.2
        view_state = pdk.ViewState(latitude=mid_lat, longitude=mid_lng, zoom=zoom_level, pitch=20)
    else:
        points_df = pd.DataFrame(point_rows)
        if show_paths and path_rows:
            layers.append(
                pdk.Layer(
                    "PathLayer",
                    data=pd.DataFrame(path_rows),
                    get_path="path",
                    get_color="color",
                    width_scale=12,
                    width_min_pixels=3,
                    width_max_pixels=6,
                    rounded=True,
                    pickable=False,
                )
            )
        if not points_df.empty:
            layers.append(
                pdk.Layer(
                    "ScatterplotLayer",
                    data=points_df,
                    get_position=["longitude", "latitude"],
                    get_fill_color="color",
                    get_line_color=[255, 255, 255],
                    stroked=True,
                    line_width_min_pixels=2,
                    get_radius=180,
                    radius_min_pixels=8,
                    radius_max_pixels=18,
                    pickable=True,
                )
            )
            if show_labels:
                layers.append(
                    pdk.Layer(
                        "TextLayer",
                        data=points_df,
                        get_position=["longitude", "latitude"],
                        get_text="badge",
                        get_size=12,
                        get_color=[15, 23, 42],
                        get_background_color=[255, 255, 255, 215],
                        background=True,
                        get_pixel_offset=[0, -16],
                    )
                )
            center_lat = float(points_df["latitude"].mean())
            center_lng = float(points_df["longitude"].mean())
            lat_span = float(points_df["latitude"].max() - points_df["latitude"].min())
            lng_span = float(points_df["longitude"].max() - points_df["longitude"].min())
            span = max(lat_span, lng_span)
            zoom_level = 13.0 if span < 0.04 else 11.8 if span < 0.15 else 10.2 if span < 0.5 else 8.8
        else:
            center_lat, center_lng, zoom_level = route.destination_lat, route.destination_lng, 11.0

        view_state = pdk.ViewState(latitude=center_lat, longitude=center_lng, zoom=zoom_level, pitch=0)

    deck = pdk.Deck(
        layers=layers,
        initial_view_state=view_state,
        map_provider="carto",
        map_style="road",
        tooltip={
            "html": (
                "<b>{place_name}</b><br/>"
                "{day_label} · {category}<br/>"
                "Area: {neighborhood}<br/>"
                "Slot: {time_slot}<br/>"
                "Leg Distance: {distance_km}"
            ),
            "style": {"backgroundColor": "#0F172A", "color": "#F8FAFC", "fontSize": "12px"},
        },
    )
    st.pydeck_chart(deck, width="stretch", height=480)

    st.markdown("#### Ordered Daily Stop Sequences")
    for dr in filtered_routes:
        with st.expander(
            f"Day {dr.day_number}: {dr.theme_title} · {dr.total_distance_km:.1f} km · "
            f"~{dr.total_transit_mins} mins ({dr.recommended_local_transport})",
            expanded=(len(filtered_routes) == 1),
        ):
            st.caption(dr.route_rationale)
            stops_table = pd.DataFrame(
                [
                    {
                        "Order": s.stop_order,
                        "Time Slot": s.time_slot,
                        "Place": s.place_name,
                        "Neighborhood": s.neighborhood,
                        "Category": s.category,
                        "From Prev (km)": s.distance_from_prev_km,
                        "Est. Transit": f"{s.estimated_transit_mins} min",
                        "Mode": s.recommended_mode,
                    }
                    for s in dr.ordered_stops
                ]
            )
            st.dataframe(stops_table, width="stretch", hide_index=True)
