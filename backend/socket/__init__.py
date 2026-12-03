"""
Aura 2.0
backend/socket/__init__.py

Public API for Aura's socket subsystem.
"""

from .socket_server import (
    SocketServer,
)

from .request_router import (
    RequestRouter,
)

from .packet_codec import (
    PacketCodec,
)

from .event_forwarder import (
    EventForwarder,
)

__all__ = [

    # Server
    "SocketServer",

    # Request Routing
    "RequestRouter",

    # Packet Serialization
    "PacketCodec",

    # Browser Bridge
    "EventForwarder",

]