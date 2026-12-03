"""
Aura 2.0
backend/socket/socket_server.py

Single-client WebSocket server.

Responsibilities
----------------
• Start and stop the WebSocket server
• Accept exactly one browser connection
• Receive packets
• Decode browser messages
• Route browser requests
• Send server packets
• Maintain the single browser connection

Aura is intentionally designed around a single local browser UI.

There is no client registry.
There are no client IDs.
There is no broadcasting.
There is exactly one active connection.
"""

from __future__ import annotations

import asyncio
from typing import Optional

import websockets
from websockets.server import WebSocketServerProtocol
from websockets.exceptions import ConnectionClosed

from backend.core import (
    ConfigurationManager,
    LoggerManager,
)

from .packet_codec import PacketCodec
from .request_router import RequestRouter


class SocketServer:
    """
    Aura's external communication boundary.

    Browser
        │
        ▼
    WebSocket
        │
        ▼
    PacketCodec
        │
        ▼
    RequestRouter
        │
        ▼
    MessageBus
    """

    def __init__(
        self,
        configuration: ConfigurationManager,
        router: RequestRouter,
    ) -> None:

        self._config = configuration
        self._router = router

        self._logger = LoggerManager.get("SocketServer")

        self._server = None

        self._websocket: Optional[WebSocketServerProtocol] = None

        self._send_lock = asyncio.Lock()

    # ---------------------------------------------------------
    # Lifecycle
    # ---------------------------------------------------------

    async def start(self) -> None:
        """
        Start the local websocket server.
        """

        host = self._config.get("network", "host")
        port = self._config.get("network", "port")

        self._server = await websockets.serve(
            self._handle_connection,
            host,
            port,
            max_size=16 * 1024 * 1024, #10 MB
        )

        self._logger.info(
            "SocketServer listening on ws://%s:%d",
            host,
            port,
        )

    async def stop(self) -> None:
        """
        Stop the websocket server.
        """

        if self._websocket is not None:
            await self._websocket.close()
            self._websocket = None

        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()
            self._server = None

        self._logger.info("SocketServer stopped.")

    # ---------------------------------------------------------
    # Outgoing
    # ---------------------------------------------------------

    async def send(self, message:str) -> None:
        """
        Send an already serialized packet to the browser.

        If no browser is connected the packet is silently dropped.
        """

        if self._websocket is None:
            return

        async with self._send_lock:

            try:
                await self._websocket.send(message)

            except ConnectionClosed:

                self._logger.info("Browser disconnected during send.")
                self._websocket = None

    # ---------------------------------------------------------
    # Connection Handling
    # ---------------------------------------------------------

    async def _handle_connection(
        self,
        websocket: WebSocketServerProtocol,
    ) -> None:
        """
        Handle the single browser connection.
        """

        if self._websocket is not None:

            self._logger.warning("Rejected additional browser connection.")
            await websocket.close()

            return

        self._websocket = websocket
        self._logger.info("Browser connected.")

        try:
            async for raw_packet in websocket:
                await self._handle_packet(raw_packet)

        except ConnectionClosed:
            self._logger.info("Browser disconnected.")

        finally:

            if self._websocket is websocket:
                self._websocket = None

    # ---------------------------------------------------------
    # Packet Processing
    # ---------------------------------------------------------

    async def _handle_packet(
        self,
        raw_packet: str,
    ) -> None:
        """
        Decode and route an incoming browser packet.
        """

        packet = PacketCodec.decode_client(raw_packet)
        await self._router.route(packet)

    # ---------------------------------------------------------
    # Diagnostics
    # ---------------------------------------------------------

    @property
    def connected(self) -> bool:
        """
        Returns True if the browser is currently connected.
        """
        return self._websocket is not None