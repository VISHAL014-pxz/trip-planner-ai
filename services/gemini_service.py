"""Google Gemini API client wrapper with structured output and robust error handling."""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import time
from pathlib import Path
from typing import TypeVar

from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import BaseModel, ValidationError

from config import PLACEHOLDER_KEYS

T = TypeVar("T", bound=BaseModel)

EXCLUDED_MODEL_KEYWORDS = (
    "embedding",
    "embed",
    "tts",
    "audio",
    "image",
    "imagen",
    "veo",
    "aqa",
    "robotics",
    "computer-use",
    "live",
    "bisect",
)
PAID_OR_RESTRICTED_KEYWORDS = ("pro", "ultra", "deep-research")


class GeminiError(Exception):
    """Base error raised by GeminiService."""


class GeminiConfigurationError(GeminiError):
    """Raised when GEMINI_API_KEY is missing or still a placeholder."""


class GeminiAuthError(GeminiError):
    """Raised when Gemini rejects the API key or lacks permissions."""


class GeminiRateLimitError(GeminiError):
    """Raised when Gemini quota / rate limits are exceeded."""


class GeminiResponseError(GeminiError):
    """Raised when Gemini returns an empty, blocked, or schema-invalid payload."""


class GeminiServiceError(GeminiError):
    """Raised for transient/network/server errors from the Gemini backend."""


def _strip_json_fences(raw_text: str) -> str:
    """Remove optional ```json ... ``` wrappers from model output."""
    cleaned = raw_text.strip()
    match = re.match(r"^```(?:json)?\s*(.*?)\s*```$", cleaned, flags=re.DOTALL | re.IGNORECASE)
    if match:
        return match.group(1).strip()
    return cleaned


def _model_priority_score(model_name: str) -> tuple[int, str]:
    """Rank text-generation Gemini models so fast low-latency Flash models are preferred first."""
    lower = model_name.lower()
    if "2.5-flash-lite" in lower or "2.0-flash" in lower:
        tier = 0
    elif "flash" in lower and "lite" in lower and "preview" not in lower:
        tier = 1
    elif "flash" in lower and "lite" not in lower and "preview" not in lower and "exp" not in lower:
        tier = 2
    elif "flash" in lower:
        tier = 3
    elif "pro" in lower and "preview" not in lower and "exp" not in lower:
        tier = 4
    elif "pro" in lower:
        tier = 5
    else:
        tier = 6
    return (tier, lower)


def _build_thinking_config(model_name: str) -> types.ThinkingConfig | None:
    """Disable thinking where supported to keep multi-agent JSON generation fast."""
    lower = model_name.lower()
    if "2.5-flash" in lower or "flash-latest" in lower or "flash-lite" in lower:
        return types.ThinkingConfig(thinking_budget=0)
    if "2.5-pro" in lower:
        return types.ThinkingConfig(thinking_budget=128)
    return None


def _build_json_schema_instruction(base_instruction: str, response_schema: type[BaseModel]) -> str:
    """Embed compact JSON schema into system instruction for fast JSON-mode output."""
    compact_schema = json.dumps(response_schema.model_json_schema(), separators=(",", ":"))
    return (
        f"{base_instruction}\n\n"
        "OUTPUT FORMAT REQUIREMENT:\n"
        "Return ONLY a valid JSON object matching this exact JSON Schema (no markdown, no extra keys):\n"
        f"{compact_schema}"
    )


class GeminiService:
    """Encapsulates all Google Gemini API interactions using the official `google-genai` SDK."""

    def __init__(
        self,
        api_key: str,
        model: str = "gemini-2.5-flash",
        max_retries: int = 2,
        request_timeout_seconds: int = 60,
        cache_path: Path | str | None = None,
    ) -> None:
        self.api_key = (api_key or "").strip()
        self.model = (model or "gemini-2.5-flash").strip()
        self.max_retries = max(0, max_retries)
        self.request_timeout_ms = max(15, int(request_timeout_seconds)) * 1000
        self._client: genai.Client | None = None
        self._cached_available_models: list[str] | None = None
        self._cache_path = Path(cache_path) if cache_path else None
        if self._cache_path is not None:
            self._init_cache_db()

    def _init_cache_db(self) -> None:
        if self._cache_path is None:
            return
        self._cache_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self._cache_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS gemini_cache (
                    cache_key TEXT PRIMARY KEY,
                    model TEXT NOT NULL,
                    schema_name TEXT NOT NULL,
                    response_json TEXT NOT NULL,
                    created_at REAL NOT NULL
                );
                """
            )

    @staticmethod
    def _make_cache_key(model: str, schema_name: str, system_instruction: str, user_prompt: str) -> str:
        digest = hashlib.sha256(f"{model}\n{schema_name}\n{system_instruction}\n{user_prompt}".encode("utf-8")).hexdigest()
        return digest

    def _get_cached_response(self, cache_key: str, response_schema: type[T]) -> T | None:
        if self._cache_path is None:
            return None
        try:
            with sqlite3.connect(self._cache_path) as conn:
                row = conn.execute(
                    "SELECT response_json FROM gemini_cache WHERE cache_key = ?;",
                    (cache_key,),
                ).fetchone()
            if row:
                return response_schema.model_validate_json(row[0])
        except Exception:
            return None
        return None

    def _save_cached_response(self, cache_key: str, schema_name: str, parsed: BaseModel) -> None:
        if self._cache_path is None:
            return
        try:
            with sqlite3.connect(self._cache_path) as conn:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO gemini_cache (cache_key, model, schema_name, response_json, created_at)
                    VALUES (?, ?, ?, ?, ?);
                    """,
                    (cache_key, self.model, schema_name, parsed.model_dump_json(), time.time()),
                )
        except Exception:
            pass

    def _ensure_client(self) -> genai.Client:
        if not self.api_key or self.api_key in PLACEHOLDER_KEYS:
            raise GeminiConfigurationError(
                "GEMINI_API_KEY is not configured. Add a valid key to your `.env` file "
                "(e.g., GEMINI_API_KEY=your_actual_key) or enter one in the sidebar settings."
            )
        if self._client is None:
            self._client = genai.Client(
                api_key=self.api_key,
                http_options=types.HttpOptions(timeout=self.request_timeout_ms),
            )
        return self._client

    def _classify_api_error(self, exc: genai_errors.APIError) -> GeminiError:
        code = getattr(exc, "code", None)
        message = str(exc)
        upper = message.upper()

        if code in (401, 403) or "API_KEY_INVALID" in upper or "PERMISSION_DENIED" in upper:
            return GeminiAuthError(
                f"Gemini API authentication failed (HTTP {code}). Please verify your GEMINI_API_KEY "
                "in `.env` and ensure the Generative Language API is enabled."
            )
        if code == 429 or "RESOURCE_EXHAUSTED" in upper or "QUOTA" in upper:
            return GeminiRateLimitError(
                "Gemini API rate limit or quota exceeded (HTTP 429). Wait a moment and retry, "
                "or switch to another available Flash model / check your Google AI Studio quota."
            )
        if code == 404 or "NOT_FOUND" in upper:
            return GeminiServiceError(
                f"Gemini model `{self.model}` was not found (HTTP 404). Check `GEMINI_MODEL` in `.env`."
            )
        if code == 504 or "DEADLINE_EXCEEDED" in upper:
            return GeminiServiceError(
                f"Gemini model `{self.model}` timed out on the server (HTTP 504 DEADLINE_EXCEEDED). "
                "Try switching to a faster Flash model in the sidebar (e.g., gemini-2.5-flash-lite or gemini-2.0-flash)."
            )
        return GeminiServiceError(f"Gemini API error (HTTP {code}): {message}")

    @staticmethod
    def _is_not_found_error(exc: genai_errors.APIError) -> bool:
        code = getattr(exc, "code", None)
        upper = str(exc).upper()
        return code == 404 or "NOT_FOUND" in upper

    @staticmethod
    def _is_deadline_or_quota_error(exc: genai_errors.APIError) -> bool:
        code = getattr(exc, "code", None)
        upper = str(exc).upper()
        return (
            code in (429, 503, 504)
            or "DEADLINE_EXCEEDED" in upper
            or "RESOURCE_EXHAUSTED" in upper
        )

    @staticmethod
    def _is_thinking_unsupported_error(exc: genai_errors.APIError) -> bool:
        code = getattr(exc, "code", None)
        upper = str(exc).upper()
        return code == 400 and (
            "THINKING" in upper
            or "BUDGET" in upper
            or "LEVEL" in upper
            or "UNKNOWN NAME" in upper
            or "AUTOMATIC_FUNCTION_CALLING" in upper
            or "INVALID_ARGUMENT" in upper
        )

    def list_available_models(self, force_refresh: bool = False) -> list[str]:
        """Query Gemini API for text-generation models accessible with the current API key."""
        if self._cached_available_models is not None and not force_refresh:
            return self._cached_available_models

        client = self._ensure_client()
        candidates: list[str] = []
        for model_obj in client.models.list():
            raw_name = getattr(model_obj, "name", None) or ""
            short_name = raw_name.removeprefix("models/").strip()
            if not short_name or "gemini" not in short_name.lower():
                continue
            if any(bad in short_name.lower() for bad in EXCLUDED_MODEL_KEYWORDS):
                continue
            actions = getattr(model_obj, "supported_actions", None) or []
            if actions and "generateContent" not in actions:
                continue
            candidates.append(short_name)

        self._cached_available_models = sorted(set(candidates), key=_model_priority_score)
        return self._cached_available_models

    @staticmethod
    def pick_best_fallback_model(
        available: list[str],
        exclude_model: str = "",
        excluded_models: set[str] | None = None,
    ) -> str | None:
        """Select the highest-priority working Gemini model excluding failed ones."""
        blocked = {m.strip().lower() for m in (excluded_models or set())}
        if exclude_model.strip():
            blocked.add(exclude_model.strip().lower())
        filtered = [
            m
            for m in available
            if m.lower() not in blocked
            and not any(bad in m.lower() for bad in PAID_OR_RESTRICTED_KEYWORDS)
        ]
        if not filtered:
            return None
        return sorted(filtered, key=_model_priority_score)[0]

    def _probe_model(self, client: genai.Client, model_name: str) -> str:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents="Reply with the single word: OK",
                config=types.GenerateContentConfig(
                    temperature=0.0,
                    max_output_tokens=16,
                    automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
                    thinking_config=_build_thinking_config(model_name),
                ),
            )
            return (response.text or "").strip()
        except genai_errors.APIError as exc:
            if self._is_thinking_unsupported_error(exc):
                # Retry without v1beta-restricted config fields
                response = client.models.generate_content(
                    model=model_name,
                    contents="Reply with the single word: OK",
                    config=types.GenerateContentConfig(
                        temperature=0.0,
                        max_output_tokens=16,
                    ),
                )
                return (response.text or "").strip()
            raise

    def test_connection(self) -> tuple[bool, str]:
        """Verify that the configured Gemini API key and model can respond."""
        ok, msg, _, _ = self.test_connection_detailed()
        return ok, msg

    def test_connection_detailed(self) -> tuple[bool, str, str | None, list[str]]:
        """Verify API connectivity, auto-discovering working models if the selected model returns 404."""
        try:
            client = self._ensure_client()
            available: list[str] = []
            try:
                available = self.list_available_models(force_refresh=True)
            except Exception:
                available = []

            try:
                text = self._probe_model(client, self.model)
                if not text:
                    return False, "Connected, but Gemini returned an empty response.", None, available
                return True, f"Connected successfully to `{self.model}`.", self.model, available
            except genai_errors.APIError as exc:
                if self._is_not_found_error(exc):
                    fallback = self.pick_best_fallback_model(available, exclude_model=self.model)
                    if fallback:
                        try:
                            text = self._probe_model(client, fallback)
                            if text:
                                old_model = self.model
                                self.model = fallback
                                return (
                                    True,
                                    f"`{old_model}` is unavailable for this key (HTTP 404). "
                                    f"Auto-switched to working model `{fallback}`!",
                                    fallback,
                                    available,
                                )
                        except genai_errors.APIError as fb_exc:
                            return False, str(self._classify_api_error(fb_exc)), None, available

                    avail_hint = (
                        f" Available models on your key: {', '.join(available[:6])}."
                        if available
                        else ""
                    )
                    return False, str(self._classify_api_error(exc)) + avail_hint, None, available
                return False, str(self._classify_api_error(exc)), None, available
        except GeminiError as exc:
            return False, str(exc), None, []
        except genai_errors.APIError as exc:
            return False, str(self._classify_api_error(exc)), None, []
        except Exception as exc:
            return False, f"Network or client error while testing Gemini API: {exc}", None, []

    def generate_structured(
        self,
        system_instruction: str,
        user_prompt: str,
        response_schema: type[T],
        temperature: float = 0.3,
        max_output_tokens: int = 4096,
    ) -> T:
        """Invoke Gemini in fast JSON mode and validate output against a Pydantic schema."""
        client = self._ensure_client()
        compact_user_prompt = re.sub(r"\n{3,}", "\n\n", user_prompt.strip())
        cache_key = self._make_cache_key(
            self.model, response_schema.__name__, system_instruction, compact_user_prompt
        )
        cached = self._get_cached_response(cache_key, response_schema)
        if cached is not None:
            return cached

        thinking_cfg = _build_thinking_config(self.model)
        full_system_instruction = _build_json_schema_instruction(system_instruction, response_schema)

        last_error: Exception | None = None
        tried_models: set[str] = {self.model.lower()}
        use_strict_schema = False
        thinking_disabled_retry = False
        strip_afc_retry = False
        model_switches = 0

        total_attempts = self.max_retries + 5
        for attempt in range(total_attempts):
            cfg_kwargs: dict[str, object] = {
                "system_instruction": system_instruction if use_strict_schema else full_system_instruction,
                "temperature": temperature,
                "max_output_tokens": max_output_tokens,
                "response_mime_type": "application/json",
                "response_schema": response_schema if use_strict_schema else None,
            }
            if not strip_afc_retry:
                cfg_kwargs["automatic_function_calling"] = types.AutomaticFunctionCallingConfig(disable=True)
            if thinking_cfg is not None:
                cfg_kwargs["thinking_config"] = thinking_cfg

            config = types.GenerateContentConfig(**cfg_kwargs)  # type: ignore[arg-type]
            try:
                response = client.models.generate_content(
                    model=self.model,
                    contents=compact_user_prompt,
                    config=config,
                )

                parsed = getattr(response, "parsed", None)
                if isinstance(parsed, response_schema):
                    self._save_cached_response(cache_key, response_schema.__name__, parsed)
                    return parsed
                if isinstance(parsed, dict):
                    validated = response_schema.model_validate(parsed)
                    self._save_cached_response(cache_key, response_schema.__name__, validated)
                    return validated

                raw_text = getattr(response, "text", None)
                if not raw_text:
                    raise GeminiResponseError(
                        "Gemini returned an empty response (possibly due to safety filters or token limits)."
                    )

                cleaned = _strip_json_fences(raw_text)
                validated = response_schema.model_validate_json(cleaned)
                self._save_cached_response(cache_key, response_schema.__name__, validated)
                return validated

            except (ValidationError, json.JSONDecodeError, GeminiResponseError) as exc:
                last_error = GeminiResponseError(
                    f"Failed to parse structured Gemini output for {response_schema.__name__}: {exc}"
                )
                # If fast JSON mode produced a schema mismatch once, retry with strict response_schema
                if not use_strict_schema:
                    use_strict_schema = True
                    continue
            except genai_errors.APIError as exc:
                classified = self._classify_api_error(exc)
                if isinstance(classified, GeminiAuthError):
                    raise classified from exc
                if self._is_thinking_unsupported_error(exc) and (not thinking_disabled_retry or not strip_afc_retry):
                    thinking_disabled_retry = True
                    strip_afc_retry = True
                    thinking_cfg = None
                    continue
                if self._is_deadline_or_quota_error(exc):
                    # Respect free-tier rate limits with exponential backoff before switching/retrying
                    backoff = min(8.0, 1.5 * (2 ** min(attempt, 2)))
                    time.sleep(backoff)
                if (self._is_not_found_error(exc) or self._is_deadline_or_quota_error(exc)) and model_switches < 3:
                    try:
                        available = self.list_available_models()
                        fallback = self.pick_best_fallback_model(
                            available,
                            excluded_models=tried_models,
                        )
                        if fallback:
                            model_switches += 1
                            tried_models.add(fallback.lower())
                            self.model = fallback
                            thinking_cfg = _build_thinking_config(self.model)
                            thinking_disabled_retry = False
                            strip_afc_retry = False
                            continue
                    except Exception:
                        pass
                    if self._is_not_found_error(exc):
                        raise classified from exc
                last_error = classified
            except Exception as exc:
                msg = str(exc)
                if "timed out" in msg.lower() or "timeout" in msg.lower():
                    last_error = GeminiServiceError(
                        f"Gemini API request timed out after {self.request_timeout_ms // 1000}s "
                        f"on `{self.model}`. Please retry or choose a faster Flash model."
                    )
                else:
                    last_error = GeminiServiceError(f"Unexpected error calling Gemini API: {exc}")

            if attempt < self.max_retries:
                time.sleep(0.8 * (attempt + 1))

        if isinstance(last_error, GeminiError):
            raise last_error
        raise GeminiServiceError(str(last_error))
