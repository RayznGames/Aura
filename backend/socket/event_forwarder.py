"""
Aura 2.0
backend/socket/event_forwarder.py

Forwards internal Aura events to the browser.

Responsibilities
----------------
• Subscribe to the MessageBus
• Convert Event -> ServerPacket
• Serialize packets
• Send packets through the SocketServer

This module contains no business logic.

Every event published onto the MessageBus may be forwarded to the
browser. Managers remain completely unaware of the frontend.
"""

from __future__ import annotations

from backend.core import (
    Event,
    ServerPacket,
    MessageBus,
)

from .packet_codec import PacketCodec


class EventForwarder:
    """
    Bridges the internal MessageBus and the browser.

    MessageBus
        │
        ▼
      Event
        │
        ▼
    ServerPacket
        │
        ▼
    PacketCodec
        │
        ▼
    SocketServer.send()
    """

    # ---------------------------------------------------------
    # Construction
    # ---------------------------------------------------------

    def __init__(
        self,
        message_bus: MessageBus,
        socket_server,
    ) -> None:
        self._bus = message_bus
        self._socket = socket_server

    # ---------------------------------------------------------
    # Subscription API
    # ---------------------------------------------------------

    def subscribe(self, *event_names: str) -> None:
        """
        Subscribe to one or more MessageBus events.

        Example
        -------
            forwarder.subscribe(
                Events.Chat.BEGIN,
                Events.Chat.TOKEN,
                Events.Chat.COMPLETE,
            )
        """

        for event_name in event_names:
            self._bus.subscribe(
                event_name,
                self.forward,
            )

    # ---------------------------------------------------------
    # Event Handler
    # ---------------------------------------------------------

    async def forward(self, event: Event) -> None:
        """
        Forward an internal Event to the browser.

        If the originating browser request contained a
        request_id, it is echoed back in the response packet.
        """

        packet = ServerPacket(
            type=event.event,
            request_id=event.payload.get("request_id", ""),
            payload=event.payload,
        )

        encoded = PacketCodec.encode_server(packet)

        await self._socket.send(encoded)