"""
Aura 2.0
backend/llm/runtime_statistics.py

Runtime statistics for the Aura LLM subsystem.

Responsibilities
----------------
• Track model runtime statistics
• Record generation performance
• Provide immutable runtime snapshots
• Remain independent from llama.cpp,
  networking, storage, and the MessageBus

This module intentionally contains no business logic.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from threading import Lock
from typing import Any
from copy import deepcopy


# ======================================================================
# Helpers
# ======================================================================

def utc_now() -> str:
    """
    Returns the current UTC timestamp in ISO-8601 format.
    """
    return datetime.now(
        timezone.utc
    ).isoformat()


# ======================================================================
# Runtime Snapshot
# ======================================================================

@dataclass(slots=True, frozen=True)
class RuntimeSnapshot:
    """
    Immutable snapshot of the current runtime statistics.
    """

    model_loaded: bool

    model_name: str | None

    busy: bool

    generations: int

    tokens_generated: int

    prompt_tokens: int

    completion_tokens: int

    average_generation_time: float

    total_generation_time: float

    started: str | None

    last_generation: str | None

    metadata: dict[str, Any] = field(
        default_factory=dict
    )

    # ---------------------------------------------------------

    def to_dict(self) -> dict[str, Any]:

        return {

            "model_loaded": self.model_loaded,

            "model_name": self.model_name,

            "busy": self.busy,

            "generations": self.generations,

            "tokens_generated": self.tokens_generated,

            "prompt_tokens": self.prompt_tokens,

            "completion_tokens": self.completion_tokens,

            "average_generation_time":
                self.average_generation_time,

            "total_generation_time":
                self.total_generation_time,

            "started": self.started,

            "last_generation": self.last_generation,

            "metadata": self.metadata,
        }


# ======================================================================
# Runtime Statistics
# ======================================================================

class RuntimeStatistics:
    """
    Thread-safe runtime statistics.

    Owns all metrics describing the current state of
    the LLM runtime.

    This class contains no inference logic.
    """

    # ---------------------------------------------------------

    def __init__(self) -> None:

        self._lock = Lock()

        self.reset()

    # ---------------------------------------------------------
    # Lifecycle
    # ---------------------------------------------------------

    def reset(self) -> None:

        with self._lock:

            self._model_loaded = False

            self._model_name = None

            self._busy = False

            self._generations = 0

            self._tokens_generated = 0

            self._prompt_tokens = 0

            self._completion_tokens = 0

            self._total_generation_time = 0.0

            self._started = utc_now()

            self._last_generation = None

            self._metadata: dict[str, Any] = {}

    # ---------------------------------------------------------
    # Model State
    # ---------------------------------------------------------

    def model_loaded(
        self,
        model_name: str,
    ) -> None:

        with self._lock:

            self._model_loaded = True

            self._model_name = model_name

    # ---------------------------------------------------------

    def model_unloaded(self) -> None:

        with self._lock:

            self._model_loaded = False

            self._model_name = None

            self._busy = False

    # ---------------------------------------------------------
    # Generation State
    # ---------------------------------------------------------

    def generation_started(self) -> None:

        with self._lock:

            self._busy = True

    # ---------------------------------------------------------

    def generation_completed(
        self,
        *,
        prompt_tokens: int,
        completion_tokens: int,
        generation_time: float,
    ) -> None:

        with self._lock:

            self._busy = False

            self._generations += 1

            self._prompt_tokens += prompt_tokens

            self._completion_tokens += completion_tokens

            self._tokens_generated += completion_tokens

            self._total_generation_time += generation_time

            self._last_generation = utc_now()

    # ---------------------------------------------------------
    # Metadata
    # ---------------------------------------------------------

    def set_metadata(
        self,
        **metadata: Any,
    ) -> None:

        with self._lock:

            self._metadata.update(metadata)

    # ---------------------------------------------------------

    def clear_metadata(self) -> None:

        with self._lock:

            self._metadata.clear()

    # ---------------------------------------------------------
    # Snapshot
    # ---------------------------------------------------------

    def snapshot(self) -> RuntimeSnapshot:

        with self._lock:

            average = 0.0

            if self._generations > 0:

                average = (
                    self._total_generation_time
                    / self._generations
                )

            return RuntimeSnapshot(

                model_loaded=self._model_loaded,

                model_name=self._model_name,

                busy=self._busy,

                generations=self._generations,

                tokens_generated=self._tokens_generated,

                prompt_tokens=self._prompt_tokens,

                completion_tokens=self._completion_tokens,

                average_generation_time=average,

                total_generation_time=self._total_generation_time,

                started=self._started,

                last_generation=self._last_generation,

                metadata=deepcopy(
                    self._metadata
                ),
            )

    # ---------------------------------------------------------
    # Convenience Properties
    # ---------------------------------------------------------

    @property
    def busy(self) -> bool:

        with self._lock:

            return self._busy

    # ---------------------------------------------------------

    @property
    def model_loaded_flag(self) -> bool:

        with self._lock:

            return self._model_loaded

    # ---------------------------------------------------------

    @property
    def generations(self) -> int:

        with self._lock:

            return self._generations

    # ---------------------------------------------------------

    @property
    def tokens_generated(self) -> int:

        with self._lock:

            return self._tokens_generated