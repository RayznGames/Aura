"""
Aura 2.0
backend/socket/packet_codec.py

Packet serialization and deserialization for Aura's browser protocol.

Responsibilities
----------------
• Serialize ClientPacket and ServerPacket objects
• Deserialize incoming JSON packets
• Validate protocol version
• Validate required packet fields
• Raise protocol-specific exceptions

This module contains no networking code.
It is purely responsible for translating between JSON and the
internal packet models.
"""

from __future__ import annotations

import json
from typing import Any

from backend.core import (
    PROTOCOL_VERSION,
    ClientPacket,
    ServerPacket,
    InvalidPacket,
    ProtocolError,
)


class PacketCodec:
    """
    Stateless encoder/decoder for Aura's browser protocol.
    """

    # ---------------------------------------------------------
    # Public Encoding API
    # ---------------------------------------------------------

    @staticmethod
    def encode_server(packet: ServerPacket) -> str:
        """
        Serialize a ServerPacket into JSON.

        Returns
        -------
        str
            JSON encoded packet.
        """
        return json.dumps(
            packet.to_dict(),
            ensure_ascii=False,
            separators=(",", ":"),
        )

    @staticmethod
    def encode_client(packet: ClientPacket) -> str:
        """
        Serialize a ClientPacket into JSON.

        Primarily useful for testing.
        """
        return json.dumps(
            packet.to_dict(),
            ensure_ascii=False,
            separators=(",", ":"),
        )

    # ---------------------------------------------------------
    # Public Decoding API
    # ---------------------------------------------------------

    @staticmethod
    def decode_client(raw: str) -> ClientPacket:
        """
        Deserialize JSON received from the browser.

        Raises
        ------
        InvalidPacket
        ProtocolError
        """

        data = PacketCodec._parse_json(raw)
        PacketCodec._validate(data)

        return ClientPacket(
            type=data["type"],
            request_id=data["request_id"],
            payload=data["payload"],
        )

    @staticmethod
    def decode_server(raw: str) -> ServerPacket:
        """
        Deserialize a ServerPacket.

        Primarily intended for unit testing.
        """

        data = PacketCodec._parse_json(raw)
        PacketCodec._validate(data)

        return ServerPacket(
            type=data["type"],
            request_id=data["request_id"],
            payload=data["payload"],
        )

    # ---------------------------------------------------------
    # Internal Helpers
    # ---------------------------------------------------------

    @staticmethod
    def _parse_json(raw: str) -> dict[str, Any]:
        """
        Parse a JSON packet.
        """

        try:
            data = json.loads(raw)

        except json.JSONDecodeError as exc:
            raise InvalidPacket(
                "Malformed JSON packet."
            ) from exc

        if not isinstance(data, dict):
            raise InvalidPacket(
                "Packet root must be a JSON object."
            )

        return data

    @staticmethod
    def _validate(data: dict[str, Any]) -> None:
        """
        Validate protocol structure.
        """

        version = data.get("version")

        if version is None:
            raise ProtocolError(
                "Missing protocol version."
            )

        if version != PROTOCOL_VERSION:
            raise ProtocolError(
                f"Unsupported protocol version "
                f"{version}. Expected {PROTOCOL_VERSION}."
            )

        required_fields = (
            "type",
            "request_id",
            "payload",
        )

        for field in required_fields:
            if field not in data:
                raise InvalidPacket(
                    f"Missing required field '{field}'."
                )

        if not isinstance(data["type"], str):
            raise InvalidPacket(
                "'type' must be a string."
            )

        if not isinstance(data["request_id"], str):
            raise InvalidPacket(
                "'request_id' must be a string."
            )

        if not isinstance(data["payload"], dict):
            raise InvalidPacket(
                "'payload' must be an object."
            )