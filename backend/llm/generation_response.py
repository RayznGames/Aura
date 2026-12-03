"""
Aura 2.0
backend/llm/generation_response.py

Canonical generation response models.

Responsibilities
----------------
• Define immutable response models produced by the LLM runtime
• Represent streamed tokens and completed generations
• Provide JSON serialization helpers
• Remain independent from llama.cpp, networking,
  storage, and the MessageBus

This module intentionally contains no business logic.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
import uuid


# ======================================================================
# Streaming Token
# ======================================================================

@dataclass(slots=True, frozen=True)
class GenerationToken:
    """
    Represents a single streamed token emitted by the LLM.

    One GenerationToken typically corresponds to one
    'chat.token' event.
    """

    request_id: str

    token: str

    index: int

    metadata: dict[str, Any] = field(
        default_factory=dict
    )

    # ---------------------------------------------------------

    def to_dict(self) -> dict[str, Any]:

        return {

            "request_id": self.request_id,

            "token": self.token,

            "index": self.index,

            "metadata": self.metadata,
        }

    # ---------------------------------------------------------

    @classmethod
    def from_dict(
        cls,
        data: dict[str, Any],
    ) -> "GenerationToken":

        return cls(

            request_id=data["request_id"],

            token=data["token"],

            index=data["index"],

            metadata=data.get(
                "metadata",
                {},
            ),
        )


# ======================================================================
# Generation Response
# ======================================================================

@dataclass(slots=True, frozen=True)
class GenerationResponse:
    """
    Immutable completed generation.

    Represents the final output produced by the LLM runtime.

    One GenerationResponse typically corresponds to one
    completed inference and becomes the payload used for
    'chat.complete'.
    """

    request_id: str
    content: str
    finish_reason: str = "stop"
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    generation_time: float = 0.0
    metadata: dict[str, Any] = field(default_factory=dict)
    response_id: str = field(default_factory=lambda: uuid.uuid4().hex)

    # ---------------------------------------------------------

    def to_dict(self) -> dict[str, Any]:

        return {

            "response_id": self.response_id,
            "request_id": self.request_id,
            "content": self.content,
            "finish_reason": self.finish_reason,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "total_tokens": self.total_tokens,
            "generation_time": self.generation_time,
            "metadata": self.metadata,
        }

    # ---------------------------------------------------------

    @classmethod
    def from_dict(cls,data: dict[str, Any]) -> "GenerationResponse":

        return cls(

            response_id=data.get("response_id",uuid.uuid4().hex,),
            request_id=data["request_id"],
            content=data.get("content",""),
            finish_reason=data.get("finish_reason","stop"),
            prompt_tokens=data.get("prompt_tokens",0),
            completion_tokens=data.get("completion_tokens",0),
            total_tokens=data.get("total_tokens",0),
            generation_time=data.get("generation_time",0.0),
            metadata=data.get("metadata",{}),
        )