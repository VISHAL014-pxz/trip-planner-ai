"""Base agent abstraction with timing and structured logging support."""

from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Callable, TypeVar

from models.schemas import AgentTraceEntry
from services.gemini_service import GeminiService

T = TypeVar("T")


class BaseAgent:
    """Shared base class for all SmartTrip AI agents."""

    agent_name: str = "BaseAgent"

    def __init__(self, gemini: GeminiService) -> None:
        self.gemini = gemini

    def _run_timed(self, fn: Callable[[], T]) -> tuple[T, int]:
        """Execute `fn` and return `(result, duration_ms)`."""
        start = time.perf_counter()
        result = fn()
        elapsed_ms = int(round((time.perf_counter() - start) * 1000))
        return result, max(1, elapsed_ms)

    def make_trace(
        self,
        pass_number: int,
        status: str,
        duration_ms: int,
        summary: str,
        details: dict | None = None,
    ) -> AgentTraceEntry:
        """Create a standardized execution trace record."""
        return AgentTraceEntry(
            pass_number=pass_number,
            agent_name=self.agent_name,
            status=status,
            duration_ms=duration_ms,
            summary=summary,
            details=details or {},
            timestamp=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        )
