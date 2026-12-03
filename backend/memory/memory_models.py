"""
Aura 2.0
backend/memory/memory_models.py

Canonical data models for Aura's memory subsystem.

Responsibilities
----------------
• Define every memory model
• Provide JSON serialization helpers
• Remain independent from storage,
  networking, inference, and the MessageBus

This module intentionally contains no business logic.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any
import uuid


# ======================================================================
# Helpers
# ======================================================================

def utc_now() -> str:
    """
    Returns the current UTC timestamp in ISO-8601 format.
    """
    return datetime.now(timezone.utc).isoformat()


# ======================================================================
# Metadata
# ======================================================================

@dataclass(slots=True)
class MemoryMetadata:

    conversation_id: str

    created: str = field(default_factory=utc_now)

    updated: str = field(default_factory=utc_now)

    revision: int = 1

    episode_count: int = 0

    message_count: int = 0

    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:

        return {
            "conversation_id": self.conversation_id,
            "created": self.created,
            "updated": self.updated,
            "revision": self.revision,
            "episode_count": self.episode_count,
            "message_count": self.message_count,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "MemoryMetadata":

        return cls(
            conversation_id=    data["conversation_id"],
            created=            data["created"],
            updated=            data["updated"],
            revision=           data.get("revision", 1),
            episode_count=      data.get("episode_count", 0),
            message_count=      data.get("message_count", 0),
            metadata=           data.get("metadata", {}),
        )


# ======================================================================
# Episode
# ======================================================================

@dataclass(slots=True)
class MemoryEpisode:

    summary: str = ""

    concepts: list[str] = field(default_factory=list)

    facts: list[str] = field(default_factory=list)

    decisions: list[str] = field(default_factory=list)

    open_items: list[str] = field(default_factory=list)

    references: list[str] = field(default_factory=list)

    raw_conversation: list[str] = field(default_factory=list)

    id: str = field(default_factory=lambda: uuid.uuid4().hex)

    created: str = field(default_factory=utc_now)

    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:

        return {
            "id": self.id,
            "created": self.created,
            "summary": self.summary,
            "concepts": self.concepts,
            "facts": self.facts,
            "decisions": self.decisions,
            "open_items": self.open_items,
            "references": self.references,
            "raw_conversation": self.raw_conversation,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: dict[ str, Any]) -> "MemoryEpisode":

        return cls(
            id=data["id"],
            created=data["created"],
            summary=data.get("summary", ""),
            concepts=data.get("concepts", []),
            facts=data.get("facts", []),
            decisions=data.get("decisions", []),
            open_items=data.get("open_items", []),
            references=data.get("references", []),
            raw_conversation=data.get("raw_conversation", []),
            metadata=data.get("metadata", {}),
        )


# ======================================================================
# Memory
# ======================================================================

@dataclass(slots=True)
class Memory:

    metadata: MemoryMetadata

    episodes: list[MemoryEpisode] = field(default_factory=list)

    concepts: list[str] = field(default_factory=list)

    facts: list[str] = field(default_factory=list)

    decisions: list[str] = field(default_factory=list)

    open_items: list[str] = field(default_factory=list)

    references: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:

        return {
            "metadata": self.metadata.to_dict(),
            "episodes": [
                episode.to_dict()
                for episode in self.episodes
            ],
            "concepts": self.concepts,
            "facts": self.facts,
            "decisions": self.decisions,
            "open_items": self.open_items,
            "references": self.references,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Memory":

        return cls(
            metadata=MemoryMetadata.from_dict(data["metadata"]),
            episodes=[
                MemoryEpisode.from_dict(item)
                for item in data.get("episodes", [])
            ],
            concepts=data.get("concepts", []),
            facts=data.get("facts", []),
            decisions=data.get("decisions", []),
            open_items=data.get("open_items", []),
            references=data.get("references", []),
        )