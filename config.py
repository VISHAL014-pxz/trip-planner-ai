"""Centralized configuration loader for SmartTrip AI."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import dotenv_values

BASE_DIR = Path(__file__).resolve().parent
ENV_PATH = BASE_DIR / ".env"

DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"
SUPPORTED_GEMINI_MODELS = [
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-2.0-flash",
    "gemini-3.5-flash",
    "gemini-3-flash-preview",
    "gemini-flash-latest",
    "gemini-3.1-pro",
    "gemini-2.5-pro",
]
PLACEHOLDER_KEYS = {"", "your_gemini_api_key_here", "YOUR_API_KEY", "changeme"}


@dataclass(frozen=True)
class AppConfig:
    """Runtime settings resolved from environment variables and defaults."""

    app_name: str = "SmartTrip AI"
    app_tagline: str = "Multi-Agent Agentic Travel Planner"
    gemini_api_key: str = ""
    gemini_model: str = DEFAULT_GEMINI_MODEL
    database_path: Path = BASE_DIR / "data" / "smarttrip.db"
    max_coordinator_revisions: int = 2
    request_timeout_seconds: int = 60
    geocoding_user_agent: str = "SmartTripAI/1.0 (Agentic Travel Planner)"

    @property
    def has_valid_api_key_format(self) -> bool:
        """Return True if a non-placeholder API key is configured."""
        cleaned = self.gemini_api_key.strip()
        return bool(cleaned) and cleaned not in PLACEHOLDER_KEYS


def load_config(override_api_key: str | None = None, override_model: str | None = None) -> AppConfig:
    """Load fresh configuration from `.env` and environment variables without caching stale `.env` edits."""
    env_override = os.getenv("SMARTTRIP_ENV_PATH")
    env_file = Path(env_override) if env_override else ENV_PATH
    file_vals: dict[str, str | None] = dotenv_values(env_file) if env_file.is_file() else {}

    def _get(key: str, default: str = "") -> str:
        env_val = os.getenv(key)
        file_val = file_vals.get(key)
        if file_val is not None and str(file_val).strip():
            return str(file_val).strip()
        if env_val is not None and env_val.strip():
            return env_val.strip()
        return default

    api_key = (override_api_key or _get("GEMINI_API_KEY", "")).strip()
    model = (override_model or _get("GEMINI_MODEL", DEFAULT_GEMINI_MODEL)).strip()

    db_raw = _get("DATABASE_PATH", "data/smarttrip.db")
    db_path = Path(db_raw)
    if not db_path.is_absolute():
        db_path = BASE_DIR / db_path

    try:
        max_rev = int(_get("MAX_COORDINATOR_REVISIONS", "1"))
        max_rev = max(0, min(max_rev, 3))
    except ValueError:
        max_rev = 1

    return AppConfig(
        gemini_api_key=api_key,
        gemini_model=model,
        database_path=db_path,
        max_coordinator_revisions=max_rev,
    )
