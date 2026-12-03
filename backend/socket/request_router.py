"""
Aura 2.0
backend/socket/request_router.py

Translates browser packets into internal Aura events.

Responsibilities
----------------
• Convert ClientPacket -> Event
• Perform protocol-level routing only
• Publish Events onto the MessageBus

This module intentionally contains NO business logic.

It does not know how conversations, models, memory, agents,
or files work. It only translates protocol packets into the
internal event model understood by the backend.
"""

from __future__ import annotations

from backend.core import (
    ClientPacket,
    Event,
    MessageBus,
)


class RequestRouter:
    """
    Routes browser requests into the internal MessageBus.
    Browser
        │
        ▼
    ClientPacket
        │
        ▼
    Event
        │
        ▼
    MessageBus
    """

    SOURCE = "Browser"

    # ---------------------------------------------------------
    # Construction
    # ---------------------------------------------------------

    def __init__(self, message_bus: MessageBus) -> None:
        self._bus = message_bus

    # ---------------------------------------------------------
    # Public API
    # ---------------------------------------------------------

    async def route(self, packet: ClientPacket) -> Event:
        """
        Convert a ClientPacket into an internal Event and
        publish it onto the MessageBus.

        Parameters
        ----------
        packet:
            Browser packet.

        Returns
        -------
        Event
            The generated Event.
        """

        event = self._to_event(packet)
        print(event.event)
        await self._bus.publish(event)
        return event

    # ---------------------------------------------------------
    # Internal Translation
    # ---------------------------------------------------------

    def _to_event(self, packet: ClientPacket) -> Event:
        """
        Translate a browser packet into an Event.

        The packet type becomes the internal event name.

        The request_id is preserved inside the payload so
        downstream managers (and the EventForwarder) can
        correlate responses with the originating request.
        """

        payload = dict(packet.payload)
        payload["request_id"] = packet.request_id

        return Event(
            event=packet.type,
            source=self.SOURCE,
            payload=payload,
        )