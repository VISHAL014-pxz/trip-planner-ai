"""Tests for GeminiService error handling, GeocodingService, and Export utilities."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from services.export_service import format_inr_plain, trip_to_json, trip_to_markdown
from services.gemini_service import (
    GeminiAuthError,
    GeminiConfigurationError,
    GeminiRateLimitError,
    GeminiResponseError,
    GeminiService,
    _strip_json_fences,
)
from services.geocoding_service import (
    GeocodingService,
    estimate_transit_minutes,
    haversine_km,
    is_valid_coord,
)
from models.schemas import CoordinatorReview
from tests.fixtures import make_sample_plan


def test_gemini_missing_or_placeholder_key() -> None:
    for bad_key in ["", "   ", "your_gemini_api_key_here"]:
        svc = GeminiService(api_key=bad_key)
        with pytest.raises(GeminiConfigurationError):
            svc.generate_structured("sys", "usr", CoordinatorReview)

        ok, msg = svc.test_connection()
        assert ok is False
        assert "GEMINI_API_KEY" in msg


def test_strip_json_fences() -> None:
    raw = '```json\n{"approved": true}\n```'
    assert _strip_json_fences(raw) == '{"approved": true}'


def test_gemini_error_classification() -> None:
    from google.genai import errors as genai_errors

    svc = GeminiService(api_key="dummy-key", max_retries=0)

    err_401 = genai_errors.APIError(401, {"error": {"message": "API_KEY_INVALID"}})
    assert isinstance(svc._classify_api_error(err_401), GeminiAuthError)

    err_429 = genai_errors.APIError(429, {"error": {"message": "RESOURCE_EXHAUSTED"}})
    assert isinstance(svc._classify_api_error(err_429), GeminiRateLimitError)


def test_gemini_generate_structured_parses_json_and_retries() -> None:
    svc = GeminiService(api_key="valid-format-key", max_retries=1)
    mock_client = MagicMock()
    svc._client = mock_client

    # First attempt empty response, second attempt valid JSON
    empty_resp = SimpleNamespace(parsed=None, text="")
    valid_json = (
        '{"approved": true, "quality_score": 92, "budget_status": "WITHIN_BUDGET", '
        '"issues_found": [], "revision_instructions": "", "strengths": ["Balanced"], '
        '"final_advisory_note": "Ready to travel."}'
    )
    ok_resp = SimpleNamespace(parsed=None, text=valid_json)
    mock_client.models.generate_content.side_effect = [empty_resp, ok_resp]

    result = svc.generate_structured("sys", "usr", CoordinatorReview)
    assert result.approved is True
    assert result.quality_score == 92
    assert mock_client.models.generate_content.call_count == 2


def test_gemini_generate_structured_raises_on_invalid_json() -> None:
    svc = GeminiService(api_key="valid-format-key", max_retries=0)
    mock_client = MagicMock()
    svc._client = mock_client
    mock_client.models.generate_content.return_value = SimpleNamespace(parsed=None, text="not-json")

    with pytest.raises(GeminiResponseError):
        svc.generate_structured("sys", "usr", CoordinatorReview)


def test_gemini_uses_fast_json_mode_first_and_strict_schema_on_validation_error() -> None:
    svc = GeminiService(api_key="valid-format-key", model="gemini-3.5-flash", max_retries=0)
    mock_client = MagicMock()
    svc._client = mock_client

    bad_json = '{"approved": true}'  # Missing required fields -> triggers strict schema retry
    valid_json = (
        '{"approved": true, "quality_score": 90, "budget_status": "WITHIN_BUDGET", '
        '"issues_found": [], "revision_instructions": "", "strengths": ["Fast"], '
        '"final_advisory_note": "OK"}'
    )
    mock_client.models.generate_content.side_effect = [
        SimpleNamespace(parsed=None, text=bad_json),
        SimpleNamespace(parsed=None, text=valid_json),
    ]
    parsed = svc.generate_structured("sys", "usr", CoordinatorReview)
    assert parsed.approved is True
    first_cfg = mock_client.models.generate_content.call_args_list[0].kwargs["config"]
    second_cfg = mock_client.models.generate_content.call_args_list[1].kwargs["config"]
    assert first_cfg.response_schema is None
    assert second_cfg.response_schema is CoordinatorReview


def test_gemini_404_auto_fallback_on_test_and_generate() -> None:
    from google.genai import errors as genai_errors

    svc = GeminiService(api_key="valid-format-key", model="gemini-2.5-flash", max_retries=0)
    mock_client = MagicMock()
    svc._client = mock_client

    mock_client.models.list.return_value = [
        SimpleNamespace(name="models/gemini-embedding-001", supported_actions=["embedContent"]),
        SimpleNamespace(name="models/gemini-3.5-flash", supported_actions=["generateContent"]),
        SimpleNamespace(name="models/gemini-3.1-pro", supported_actions=["generateContent"]),
    ]
    err_404 = genai_errors.APIError(404, {"error": {"message": "NOT_FOUND"}})
    ok_probe = SimpleNamespace(text="OK")
    mock_client.models.generate_content.side_effect = [err_404, ok_probe]

    ok, msg, resolved, available = svc.test_connection_detailed()
    assert ok is True
    assert resolved == "gemini-3.5-flash"
    assert svc.model == "gemini-3.5-flash"
    assert available == ["gemini-3.5-flash", "gemini-3.1-pro"]
    assert "Auto-switched" in msg

    # Also verify generate_structured auto-falls back on 404
    svc2 = GeminiService(api_key="valid-format-key", model="gemini-2.5-flash", max_retries=0)
    svc2._client = mock_client
    valid_json = (
        '{"approved": true, "quality_score": 90, "budget_status": "WITHIN_BUDGET", '
        '"issues_found": [], "revision_instructions": "", "strengths": ["Good"], '
        '"final_advisory_note": "OK"}'
    )
    mock_client.models.generate_content.side_effect = [
        err_404,
        SimpleNamespace(parsed=None, text=valid_json),
    ]
    parsed = svc2.generate_structured("sys", "usr", CoordinatorReview)
    assert parsed.approved is True
    assert svc2.model == "gemini-3.5-flash"


def test_gemini_strips_unsupported_thinking_config_on_400() -> None:
    from google.genai import errors as genai_errors

    svc = GeminiService(api_key="valid-format-key", model="gemini-2.5-flash", max_retries=0)
    mock_client = MagicMock()
    svc._client = mock_client

    err_400 = genai_errors.APIError(400, {"error": {"message": "Thinking budget is not supported"}})
    valid_json = (
        '{"approved": true, "quality_score": 88, "budget_status": "WITHIN_BUDGET", '
        '"issues_found": [], "revision_instructions": "", "strengths": ["Fast"], '
        '"final_advisory_note": "OK"}'
    )
    mock_client.models.generate_content.side_effect = [
        err_400,
        SimpleNamespace(parsed=None, text=valid_json),
    ]
    parsed = svc.generate_structured("sys", "usr", CoordinatorReview)
    assert parsed.approved is True
    assert mock_client.models.generate_content.call_count == 2
    second_call_cfg = mock_client.models.generate_content.call_args_list[1].kwargs["config"]
    assert second_call_cfg.thinking_config is None


def test_gemini_504_switches_to_fallback_model() -> None:
    from google.genai import errors as genai_errors

    svc = GeminiService(api_key="valid-format-key", model="gemini-3-flash-preview", max_retries=0)
    mock_client = MagicMock()
    svc._client = mock_client

    mock_client.models.list.return_value = [
        SimpleNamespace(name="models/gemini-3-flash-preview", supported_actions=["generateContent"]),
        SimpleNamespace(name="models/gemini-2.5-flash-lite", supported_actions=["generateContent"]),
    ]
    err_504 = genai_errors.APIError(504, {"error": {"message": "DEADLINE_EXCEEDED"}})
    valid_json = (
        '{"approved": true, "quality_score": 90, "budget_status": "WITHIN_BUDGET", '
        '"issues_found": [], "revision_instructions": "", "strengths": ["Fast"], '
        '"final_advisory_note": "OK"}'
    )
    mock_client.models.generate_content.side_effect = [
        err_504,
        SimpleNamespace(parsed=None, text=valid_json),
    ]
    parsed = svc.generate_structured("sys", "usr", CoordinatorReview)
    assert parsed.approved is True
    assert svc.model == "gemini-2.5-flash-lite"


def test_geocoding_and_haversine_helpers() -> None:
    assert is_valid_coord(26.9124, 75.7873) is True
    assert is_valid_coord(0.0, 0.0) is False
    assert is_valid_coord(95.0, 75.0) is False

    dist = haversine_km(12.9716, 77.5946, 26.9124, 75.7873)
    assert 1500.0 <= dist <= 1650.0
    assert estimate_transit_minutes(11.0, "Cab") == 35

    geocoder = GeocodingService()
    lat, lng = geocoder.resolve_city_coords("Jaipur")
    assert round(lat, 2) == 26.91
    assert round(lng, 2) == 75.79

    # Outlier point (Paris) must be snapped near Jaipur center when network lookup disabled
    sanitized_lat, sanitized_lng = geocoder.sanitize_stop_coords(
        place_name="Unknown Fort",
        destination_name="Jaipur",
        candidate_lat=48.8566,
        candidate_lng=2.3522,
        center_lat=26.9124,
        center_lng=75.7873,
        attempt_network_lookup=False,
    )
    assert (sanitized_lat, sanitized_lng) == (26.9124, 75.7873)


def test_export_service_outputs() -> None:
    plan = make_sample_plan()
    assert format_inr_plain(125000) == "INR 1,25,000"
    md = trip_to_markdown(plan)
    assert "# Pink City Heritage Express" in md
    assert "estimated planning costs in INR" in md
    js = trip_to_json(plan)
    assert '"destination": "Jaipur"' in js
