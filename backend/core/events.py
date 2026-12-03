"""
Aura 2.0
backend/core/events.py

Core event models used throughout the application.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict
import uuid


PROTOCOL_VERSION = 1


class EventPriority(Enum):
    LOW = 0
    NORMAL = 1
    HIGH = 2
    CRITICAL = 3


@dataclass(slots=True, frozen=True)
class Event:
    """
    Immutable internal event.

    Every subsystem communicates exclusively through Event objects.
    """

    event: str
    source: str
    payload: Dict[str, Any] = field(default_factory=dict)

    version: int = PROTOCOL_VERSION
    priority: EventPriority = EventPriority.NORMAL

    event_id: str = field(default_factory=lambda: uuid.uuid4().hex)

    timestamp: str = field(
        default_factory=lambda: datetime.now(
            timezone.utc
        ).isoformat()
    )

    def to_dict(self) -> dict:
        return {
            "version": self.version,
            "id": self.event_id,
            "event": self.event,
            "source": self.source,
            "timestamp": self.timestamp,
            "priority": self.priority.name,
            "payload": self.payload,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Event":
        return cls(
            event=data["event"],
            source=data["source"],
            payload=data.get("payload", {}),
            version=data.get("version", PROTOCOL_VERSION),
            priority=EventPriority[
                data.get("priority", "NORMAL")
            ],
        )


# -------------------------------------------------------------------
# Browser Protocol
# -------------------------------------------------------------------


@dataclass(slots=True)
class ClientPacket:
    """
    Packet received from the browser.
    """

    type: str
    request_id: str
    payload: Dict[str, Any]

    def to_dict(self) -> dict:
        return {
            "version": PROTOCOL_VERSION,
            "type": self.type,
            "request_id": self.request_id,
            "payload": self.payload,
        }


@dataclass(slots=True)
class ServerPacket:
    """
    Packet sent to the browser.
    """

    type: str
    request_id: str
    payload: Dict[str, Any]

    def to_dict(self) -> dict:
        return {
            "version": PROTOCOL_VERSION,
            "type": self.type,
            "request_id": self.request_id,
            "payload": self.payload,
        }


# -------------------------------------------------------------------
# Event Constants
# -------------------------------------------------------------------


class Events:

    class Chat:
        SEND = "chat.send"
        BEGIN = "chat.begin"
        TOKEN = "chat.token"
        COMPLETE = "chat.complete"
        CANCEL = "chat.cancel"

    class Conversation:
        LIST = "conversation.list"
        OPEN = "conversation.open"
        CREATE = "conversation.create"
        DELETE = "conversation.delete"
        RENAME = "conversation.rename"
        UPDATED = "conversation.updated"

    class Memory:
        SUMMARY = "memory.summary"
        UPDATED = "memory.updated"

    class Files:
        LIST = "files.list"
        CREATED = "files.created"
        UPDATED = "files.updated"
        DELETED = "files.deleted"

    class Agent:
        START = "agent.start"
        STEP = "agent.step"
        PROGRESS = "agent.progress"
        COMPLETE = "agent.complete"
        CANCEL = "agent.cancel"

    class Configuration:
        MODEL_LIST = "configuration.model.list"
        MODEL_GET = "configuration.model.get"
        MODEL_SAVE = "configuration.model.save"
        MODEL_CREATE = "configuration.model.create"
        MODEL_ACTIVATE = "configuration.model.activate"

        MODEL_LISTED = "configuration.model.listed"
        MODEL_UPDATED = "configuration.model.updated"
        MODEL_SAVED = "configuration.model.saved"
        MODEL_CREATED = "configuration.model.created"
        MODEL_ACTIVATED = "configuration.model.activated"

    ERROR = "error"