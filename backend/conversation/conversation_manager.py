"""
Aura 2.0
backend/conversation/conversation_manager.py

Conversation orchestration layer.

Responsibilities
----------------
• Create conversations
• Open conversations
• Rename conversations
• Delete conversations
• Persist chat messages
• Synchronize the StateManager
• Publish conversation.updated events

This module owns the business logic for Aura's conversation
subsystem.

It never communicates with the browser directly.
Every interaction occurs through the MessageBus.
"""

from __future__ import annotations

from backend.core import (
    Event,
    Events,
    MessageBus,
    StateManager,
)

from .conversation_models import (
    Conversation,
    Message,
    MessageRole,
    utc_now,
)

from .conversation_store import ConversationStore


class ConversationManager:
    """
    Event-driven conversation manager.

    Every state mutation originates from an Event and results
    in a conversation.updated event.
    """

    SOURCE = "ConversationManager"

    # ---------------------------------------------------------
    # Construction
    # ---------------------------------------------------------

    def __init__(
        self,
        bus: MessageBus,
        state: StateManager,
        store: ConversationStore,
    ) -> None:

        self._bus = bus
        self._state = state
        self._store = store

    # =========================================================
    # Conversation Events
    # =========================================================

    async def on_create(self, event: Event) -> None:
        """
        Handle conversation.create
        """
        conversation = Conversation()

        self._store.create(conversation)
        await self._state.set(conversation.id,"conversation","active")
        await self._publish_updated(event.payload.get("request_id", ""))

    # ---------------------------------------------------------

    async def on_open(self, event: Event) -> None:
        """
        Handle conversation.open
        """
        conversation_id = event.payload["id"]
        
        # Validate existence.
        self._store.load(conversation_id)
        await self._state.set(conversation_id,"conversation","active")
        await self._publish_updated(event.payload.get("request_id", ""))

    # ---------------------------------------------------------

    async def on_rename(self, event: Event) -> None:
        """
        Handle conversation.rename
        """
        conversation = self._store.load(event.payload["id"])

        conversation.title = event.payload["title"]
        conversation.modified = utc_now()
        self._store.save(conversation)

        await self._publish_updated(event.payload.get("request_id", ""))

    # ---------------------------------------------------------

    async def on_delete(self, event: Event) -> None:
        """
        Handle conversation.delete
        """
        conversation_id = event.payload["id"]

        self._store.delete(conversation_id)

        active = await self._state.get("conversation","active")
        if active == conversation_id:
            await self._state.set(None,"conversation","active")

        await self._publish_updated(event.payload.get("request_id", ""))

    # ---------------------------------------------------------

    async def on_list(self, event: Event) -> None:
        """
        Handle conversation.list
        """
        await self._publish_updated(event.payload.get("request_id", ""))

    # =========================================================
    # Chat Events
    # =========================================================

    async def on_chat_send(self, event: Event) -> None:
        """
        Persist the user message.

        Expected payload:
        {
            "content": "...",
            "request_id": "..."
        }
        """
        if (await self._state.get("agents")).get("active", False):
            await self._bus.publish(Event(
                event=Events.ERROR,
                source=self.SOURCE,
                payload={
                    "request_id": event.payload.get("request_id", ""),
                    "source": self.SOURCE,
                    "message": "Cannot send a normal chat message while an agent is running.",
                },
            ))
            return

        conversation = await self._active_conversation()

        attachments = event.payload.get("attachments", [])
        normalized_attachments = []

        if isinstance(attachments, list):
            for attachment in attachments:
                if not isinstance(attachment, dict):
                    continue
                if attachment.get("type") != "image":
                    continue

                data = attachment.get("data")

                if (
                    not isinstance(data, str)
                    or not data.startswith("data:image/")
                ):
                    continue

                reference = self._store.save_attachment(
                    conversation.id,
                    data,
                    filename=str(
                        attachment.get("name", "image")
                    ),
                    mime_type=str(
                        attachment.get("mime_type", "image/png")
                    ),
                )

                normalized_attachments.append({
                    "type": "image",
                    "name": str(attachment.get("name", "image")),
                    "mime_type": str(
                        attachment.get("mime_type", "image/png")
                    ),
                    "path": reference,
                })

        metadata = {}

        if normalized_attachments:
            metadata["attachments"] = normalized_attachments

        conversation.messages.append(
            Message(
                role=MessageRole.USER,
                content=event.payload["content"],
                metadata=metadata,
            )
        )
        conversation.modified = utc_now()
        self._store.save(conversation)
        
        await self._publish_updated(
            event.payload.get("request_id", ""),
            source=event.source,
        )

    # ---------------------------------------------------------

    async def on_chat_complete(self, event: Event) -> None:
        """
        Persist the assistant response.

        Expected payload:

        {
            "content": "...",
            "request_id": "..."
        }
        """
        conversation = await self._active_conversation()
        conversation.messages.append(
            Message(role=MessageRole.ASSISTANT,
                    content=event.payload["content"],
                    metadata={"generation_time": event.payload.get("generation_time"),
                            "completion_tokens": event.payload.get("completion_tokens")},
            )
        )
        conversation.modified = utc_now()
        self._store.save(conversation)

        await self._publish_updated(event.payload.get("request_id", ""))

    @property
    def store(self) -> ConversationStore:
        return self._store

    # =========================================================
    # Internal Helpers
    # =========================================================

    async def _active_conversation(self) -> Conversation:
        """
        Returns the active conversation.

        If no active conversation exists, one is created
        automatically and becomes the active conversation.
        """
        conversation_id = await self._state.get("conversation","active")        
        # Already active.        
        if conversation_id is not None:
            return self._store.load(conversation_id)

        # Create a new conversation.        
        conversation = Conversation()
        self._store.create(conversation)

        await self._state.set(conversation.id,"conversation","active")
        return conversation
    # ---------------------------------------------------------

    async def _publish_updated(
        self,
        request_id: str = "",
        source: str | None = None,
    ) -> None:
        """
        Publish the complete conversation state.

        ``source`` allows internal workflows (such as agents) to identify
        their updates so downstream subscribers can avoid treating every
        intermediate result as a normal user conversation turn.
        """
        active = await self._state.get("conversation","active")
        payload = {
            "request_id": request_id,
            "active": active,
            "conversations": [
                conversation.to_dict()
                for conversation
                in self._store.load_all()
            ],
        }

        await self._bus.publish(
            Event(event=Events.Conversation.UPDATED,
                source=source or self.SOURCE,
                payload=payload,
            )
        )


