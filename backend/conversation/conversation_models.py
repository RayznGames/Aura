
"""
Aura 2.0
backend/conversation/conversation_models.py

Canonical data models for Aura conversations.

Responsibilities
----------------
• Define Conversation and Message models
• Provide JSON serialization helpers
• Remain completely independent from storage,
  networking, and the MessageBus

This module intentionally contains no business logic.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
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
# Message Roles
# ======================================================================

class MessageRole(Enum):
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"


# ======================================================================
# Message
# ======================================================================

@dataclass(slots=True)
class Message:
    """
    Represents a single message inside a conversation.
    """

    role: MessageRole
    content: str

    id: str = field(default_factory=lambda: uuid.uuid4().hex)

    created: str = field(default_factory=utc_now)

    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def attachments(self) -> list[dict[str, Any]]:
        value = self.metadata.get("attachments", [])
        return value if isinstance(value, list) else []

    # ---------------------------------------------------------


    # ---------------------------------------------------------

    def to_dict(self) -> dict[str, Any]:

        return {
            "id": self.id,
            "role": self.role.value,
            "content": self.content,
            "created": self.created,
            "metadata": self.metadata,
        }

    # ---------------------------------------------------------

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Message":

        return cls(
            id=data["id"],
            role=MessageRole(data["role"]),
            content=data["content"],
            created=data["created"],
            metadata=data.get("metadata", {}),
        )


# ======================================================================
# Conversation
# ======================================================================

@dataclass(slots=True)
class Conversation:
    """
    Canonical in-memory representation of a conversation.
    """

    title: str = "New Conversation"

    id: str = field(default_factory=lambda: uuid.uuid4().hex)

    created: str = field(default_factory=utc_now)

    modified: str = field(default_factory=utc_now)

    messages: list[Message] = field(default_factory=list)

    metadata: dict[str, Any] = field(default_factory=dict)

    # ---------------------------------------------------------

    def to_dict(self) -> dict[str, Any]:

        return {
            "id": self.id,
            "title": self.title,
            "created": self.created,
            "modified": self.modified,
            "messages": [
                message.to_dict()
                for message in self.messages
            ],
            "metadata": self.metadata,
        }

    # ---------------------------------------------------------

    @classmethod
    def from_dict(
        cls,
        data: dict[str, Any],
    ) -> "Conversation":

        return cls(
            id=data["id"],
            title=data.get("title", "New Conversation"),
            created=data["created"],
            modified=data.get(
                "modified",
                data["created"],
            ),
            messages=[
                Message.from_dict(message)
                for message in data.get("messages", [])
            ],
            metadata=data.get("metadata", {}),
        )
