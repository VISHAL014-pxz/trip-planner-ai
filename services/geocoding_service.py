"""Geocoding, coordinate sanitization, and Haversine distance helpers."""

from __future__ import annotations

import math
import time
from typing import Iterable

import requests

# Well-known fallback coordinates for common Indian and international hubs
# used only if Nominatim geocoding is unreachable and AI coords are missing/invalid.
KNOWN_CITY_COORDS: dict[str, tuple[float, float]] = {
    "bengaluru": (12.9716, 77.5946),
    "bangalore": (12.9716, 77.5946),
    "mumbai": (19.0760, 72.8777),
    "delhi": (28.6139, 77.2090),
    "new delhi": (28.6139, 77.2090),
    "chennai": (13.0827, 80.2707),
    "hyderabad": (17.3850, 78.4867),
    "kolkata": (22.5726, 88.3639),
    "pune": (18.5204, 73.8567),
    "jaipur": (26.9124, 75.7873),
    "udaipur": (24.5854, 73.7125),
    "goa": (15.2993, 74.1240),
    "panaji": (15.4909, 73.8278),
    "kochi": (9.9312, 76.2673),
    "munnar": (10.0889, 77.0595),
    "alleppey": (9.4981, 76.3388),
    "alappuzha": (9.4981, 76.3388),
    "manali": (32.2432, 77.1892),
    "shimla": (31.1048, 77.1734),
    "rishikesh": (30.0869, 78.2676),
    "varanasi": (25.3176, 82.9739),
    "agra": (27.1767, 78.0081),
    "mysuru": (12.2958, 76.6394),
    "mysore": (12.2958, 76.6394),
    "ooty": (11.4102, 76.6950),
    "coorg": (12.3375, 75.8069),
    "pondicherry": (11.9416, 79.8083),
    "puducherry": (11.9416, 79.8083),
    "leh": (34.1526, 77.5771),
    "darjeeling": (27.0410, 88.2663),
    "gangtok": (27.3314, 88.6138),
    "srinagar": (34.0837, 74.7973),
    "hampi": (15.3350, 76.4600),
    "jodhpur": (26.2389, 73.0243),
    "amritsar": (31.6340, 74.8723),
    "ahmedabad": (23.0225, 72.5714),
    "dubai": (25.2048, 55.2708),
    "singapore": (1.3521, 103.8198),
    "bangkok": (13.7563, 100.5018),
    "bali": (-8.4095, 115.1889),
    "tokyo": (35.6762, 139.6503),
    "paris": (48.8566, 2.3522),
    "london": (51.5072, -0.1276),
}


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Compute great-circle distance between two lat/lng points in kilometers."""
    radius_km = 6371.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lng2 - lng1)

    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return round(radius_km * c, 2)


def is_valid_coord(lat: float | None, lng: float | None) -> bool:
    """Return True if coordinates are within bounds and not the (0, 0) null-island default."""
    if lat is None or lng is None:
        return False
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lng <= 180.0):
        return False
    if abs(lat) < 0.01 and abs(lng) < 0.01:
        return False
    return True


def estimate_transit_minutes(distance_km: float, mode: str = "Cab / Auto") -> int:
    """Estimate intra-city transit duration in minutes from distance and mode."""
    if distance_km <= 0.15:
        return 5
    lower = mode.lower()
    if "walk" in lower:
        speed_kmh = 4.5
    elif "metro" in lower or "train" in lower:
        speed_kmh = 30.0
    else:
        speed_kmh = 22.0
    minutes = int(round((distance_km / speed_kmh) * 60.0)) + 5
    return max(5, min(minutes, 240))


class GeocodingService:
    """Resolves place coordinates via OpenStreetMap Nominatim with safe caching and fallbacks."""

    NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"

    def __init__(
        self,
        user_agent: str = "SmartTripAI/1.0 (Agentic Travel Planner)",
        timeout_seconds: float = 2.0,
        min_interval_seconds: float = 1.0,
    ) -> None:
        self.user_agent = user_agent
        self.timeout_seconds = timeout_seconds
        self.min_interval_seconds = max(0.0, min_interval_seconds)
        self._last_request_ts: float = 0.0
        self._cache: dict[str, tuple[float, float] | None] = {}

    def geocode(self, query: str) -> tuple[float, float] | None:
        """Resolve a place name to (latitude, longitude), returning None on failure."""
        normalized = " ".join(query.strip().lower().split())
        if not normalized:
            return None

        if normalized in self._cache:
            return self._cache[normalized]

        # Try exact match in known hubs before network call for instant city centers.
        if normalized in KNOWN_CITY_COORDS:
            coords = KNOWN_CITY_COORDS[normalized]
            self._cache[normalized] = coords
            return coords

        try:
            elapsed = time.monotonic() - self._last_request_ts
            if self._last_request_ts > 0 and elapsed < self.min_interval_seconds:
                time.sleep(self.min_interval_seconds - elapsed)
            self._last_request_ts = time.monotonic()
            resp = requests.get(
                self.NOMINATIM_URL,
                params={"q": query, "format": "json", "limit": 1},
                headers={"User-Agent": self.user_agent},
                timeout=self.timeout_seconds,
            )
            if resp.status_code == 200:
                payload = resp.json()
                if isinstance(payload, list) and payload:
                    lat = float(payload[0]["lat"])
                    lon = float(payload[0]["lon"])
                    if is_valid_coord(lat, lon):
                        self._cache[normalized] = (lat, lon)
                        return (lat, lon)
        except Exception:
            pass

        # Partial city fallback match (e.g., "Jaipur, Rajasthan" -> "jaipur")
        for key, coords in KNOWN_CITY_COORDS.items():
            if key in normalized:
                self._cache[normalized] = coords
                return coords

        self._cache[normalized] = None
        return None

    def resolve_city_coords(
        self,
        place_name: str,
        fallback_lat: float | None = None,
        fallback_lng: float | None = None,
    ) -> tuple[float, float]:
        """Resolve a city center coordinate, falling back safely to AI coords or Bengaluru."""
        geocoded = self.geocode(place_name)
        if geocoded is not None:
            return geocoded
        if is_valid_coord(fallback_lat, fallback_lng):
            return (float(fallback_lat), float(fallback_lng))  # type: ignore[arg-type]
        return (20.5937, 78.9629)  # Geographic center of India fallback

    def sanitize_stop_coords(
        self,
        place_name: str,
        destination_name: str,
        candidate_lat: float,
        candidate_lng: float,
        center_lat: float,
        center_lng: float,
        max_radius_km: float = 120.0,
        attempt_network_lookup: bool = True,
    ) -> tuple[float, float]:
        """Validate stop coordinates and snap outliers or (0, 0) back near the destination."""
        if is_valid_coord(candidate_lat, candidate_lng):
            dist = haversine_km(center_lat, center_lng, candidate_lat, candidate_lng)
            if dist <= max_radius_km:
                return (round(candidate_lat, 6), round(candidate_lng, 6))

        if attempt_network_lookup:
            resolved = self.geocode(f"{place_name}, {destination_name}")
            if resolved is not None:
                dist = haversine_km(center_lat, center_lng, resolved[0], resolved[1])
                if dist <= max_radius_km:
                    return (round(resolved[0], 6), round(resolved[1], 6))

        # Keep map visualization anchored cleanly around the destination center.
        return (round(center_lat, 6), round(center_lng, 6))

    @staticmethod
    def compute_centroid(points: Iterable[tuple[float, float]]) -> tuple[float, float]:
        """Return average lat/lng of a non-empty collection of coordinates."""
        pts = list(points)
        if not pts:
            return (20.5937, 78.9629)
        return (
            round(sum(p[0] for p in pts) / len(pts), 6),
            round(sum(p[1] for p in pts) / len(pts), 6),
        )
