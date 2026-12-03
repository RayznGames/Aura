
"""
Aura 2.0
backend/llm/generation_request.py

Canonical generation request model.

Responsibilities
----------------
• Define the immutable GenerationRequest model
• Encapsulate every parameter required for a single inference
• Provide serialization helpers
• Remain independent from llama.cpp, networking,
  storage, and the MessageBus

This module intentionally contains no business logic.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any
import uuid

# ======================================================================
# Generation Request
# ======================================================================

@dataclass(slots=True, frozen=True)
class GenerationRequest:
    """
    Immutable inference request.

    Every LLM generation within Aura is represented by one
    GenerationRequest instance.

    The request is independent from its origin.

    Examples
    --------
    • Browser chat
    • Memory summarization
    • Agent execution
    • Task planner
    • Script extraction
    """

    # ---------------------------------------------------------
    # Identity
    # ---------------------------------------------------------

    request_id: str = field( default_factory=lambda: uuid.uuid4().hex )
    source: str = "Unknown"

    # ---------------------------------------------------------
    # Prompt
    # ---------------------------------------------------------

    prompt: str = ""
    messages: list[dict[str, Any]] | None = None

    # ---------------------------------------------------------
    # Generation Parameters
    # ---------------------------------------------------------

    temperature: float = 1.0
    top_p: float = 0.95
    top_k: int = 64
    repeat_penalty: float = 1.1
    frequency_penalty: float = 0.75
    max_tokens: int = 0
    stop: tuple[str, ...] = ("<eos>", "<end_of_turn>", )

    # ---------------------------------------------------------
    # Runtime Options
    # ---------------------------------------------------------

    stream: bool = True
    echo: bool = False

    # ---------------------------------------------------------
    # Metadata
    # ---------------------------------------------------------

    metadata: dict[str, Any] = field( default_factory=dict )

    # ---------------------------------------------------------
    # Serialization
    # ---------------------------------------------------------

    def to_dict(self) -> dict[str, Any]:
        return {
            "request_id": self.request_id,
            "source": self.source,
            "prompt": self.prompt,
            "temperature": self.temperature,
            "top_p": self.top_p,
            "top_k": self.top_k,
            "repeat_penalty": self.repeat_penalty,
            "frequency_penalty": self.frequency_penalty,
            "max_tokens": self.max_tokens,
            "stop": list(self.stop),
            "stream": self.stream,
            "echo": self.echo,
            "metadata": self.metadata,
        }
    # ---------------------------------------------------------
    @classmethod
    def from_dict( cls,  data: dict[str, Any]) -> "GenerationRequest":
        return cls(
            request_id=     data.get( "request_id", uuid.uuid4().hex, ),
            source=         data.get("source", "Unknown", ),
            prompt=         data.get( "prompt",  "", ),
            temperature=    data.get("temperature", 1.0, ),
            top_p=          data.get( "top_p", 0.95, ),
            top_k=          data.get( "top_k",  64, ),
            repeat_penalty= data.get( "repeat_penalty",  1.1,),
            frequency_penalty=data.get( "frequency_penalty", 0.75, ),
            max_tokens=     data.get("max_tokens", 4096 ),
            stop=           tuple( data.get("stop",( "<eos>","<end_of_turn>" ))),
            stream=         data.get("stream", True),
            echo=           data.get( "echo", False, ),
            metadata=       data.get( "metadata", {}, ),
        )
