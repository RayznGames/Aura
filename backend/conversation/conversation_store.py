
"""
Aura 2.0
backend/conversation/conversation_store.py

Persistent JSON storage for Aura conversations.

Responsibilities
----------------
• Persist Conversation objects
• Load Conversation objects
• Enumerate stored conversations
• Delete conversations

This module intentionally contains no business logic.
"""

from __future__ import annotations

import base64
import json
import mimetypes
import uuid

from pathlib import Path
from typing import Iterable

from backend.core import (
    ConversationAlreadyExists,
    ConversationNotFound,
    InvalidConversationError,
)

from .conversation_models import Conversation


class ConversationStore:
    """
    Persistent JSON storage for conversations.
    """

    FILE_EXTENSION = ".json"

    # ---------------------------------------------------------
    # Construction
    # ---------------------------------------------------------

    def __init__( self, directory: str | Path,) -> None:
        self._directory = Path(directory)
        self._directory.mkdir(parents=True,exist_ok=True,)

    # ---------------------------------------------------------
    # Public API
    # ---------------------------------------------------------

    @property
    def directory(self) -> Path:
        return self._directory

    # ---------------------------------------------------------

    def exists(self,conversation_id: str) -> bool:
        return self._filepath(conversation_id).exists()

    # ---------------------------------------------------------

    def create(self,conversation: Conversation) -> Conversation:
        """
        Persist a newly created conversation.
        """
        if self.exists(conversation.id):
            raise ConversationAlreadyExists(f"Conversation '{conversation.id}' already exists.")
        self.save(conversation)

        return conversation

    # ---------------------------------------------------------

    def save(self, conversation: Conversation) -> None:
        """
        Persist a conversation.
        """
        path = self._filepath(conversation.id)
        path.parent.mkdir( parents=True, exist_ok=True)

        with path.open( "w", encoding="utf-8") as file:
            json.dump(
                conversation.to_dict(),
                file,
                indent=4,
                ensure_ascii=False,
            )

    # ---------------------------------------------------------

    def save_attachment(
        self,
        conversation_id: str,
        data_uri: str,
        filename: str = "image",
        mime_type: str = "application/octet-stream",
    ) -> str:
        """
        Persist an attachment outside conversation.json.

        Returns a conversation-relative path. The conversation JSON stores
        only this reference; binary/base64 content never belongs in the
        conversation document.
        """
        if not isinstance(data_uri, str) or "," not in data_uri:
            raise ValueError("Attachment must be a valid data URI.")

        header, encoded = data_uri.split(",", 1)

        if ";base64" not in header:
            raise ValueError("Attachment data URI must use base64 encoding.")

        try:
            payload = base64.b64decode(
                encoded,
                validate=True,
            )
        except (ValueError, TypeError) as exc:
            raise ValueError("Attachment contains invalid base64 data.") from exc

        mime = (
            mime_type
            if isinstance(mime_type, str) and mime_type.startswith("image/")
            else header.removeprefix("data:").split(";", 1)[0]
        )

        extension = Path(filename).suffix.lower()

        if not extension:
            extension = mimetypes.guess_extension(mime) or ".bin"

        if not extension.startswith("."):
            extension = "." + extension

        attachment_dir = (
            self._directory
            / conversation_id
            / "attachments"
        )
        attachment_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

        attachment_path = (
            attachment_dir
            / f"{uuid.uuid4().hex}{extension}"
        )

        attachment_path.write_bytes(payload)

        return str(
            Path("attachments") / attachment_path.name
        )

    # ---------------------------------------------------------

    def attachment_path(
        self,
        conversation_id: str,
        reference: str,
    ) -> Path:
        """
        Resolve a persisted attachment reference safely.
        """
        conversation_root = (
            self._directory / conversation_id
        ).resolve()

        path = (
            conversation_root / reference
        ).resolve()

        if (
            conversation_root not in path.parents
            and path != conversation_root
        ):
            raise ValueError(
                "Attachment reference escapes conversation storage."
            )

        if not path.is_file():
            raise FileNotFoundError(
                f"Attachment does not exist: {reference}"
            )

        return path

    # ---------------------------------------------------------

    def _migrate_legacy_attachments(
        self,
        conversation: Conversation,
    ) -> bool:
        """
        Convert legacy persisted data URIs into attachment files.

        This makes existing conversations safe without requiring a
        destructive manual migration.
        """
        changed = False

        for message in conversation.messages:
            attachments = message.metadata.get("attachments", [])

            if not isinstance(attachments, list):
                continue

            normalized = []

            for attachment in attachments:
                if not isinstance(attachment, dict):
                    continue

                data = attachment.get("data")

                if (
                    isinstance(data, str)
                    and data.startswith("data:image/")
                ):
                    reference = self.save_attachment(
                        conversation.id,
                        data,
                        filename=str(
                            attachment.get(
                                "name",
                                "image",
                            )
                        ),
                        mime_type=str(
                            attachment.get(
                                "mime_type",
                                "image/png",
                            )
                        ),
                    )

                    migrated = dict(attachment)
                    migrated.pop("data", None)
                    migrated["path"] = reference

                    normalized.append(migrated)
                    changed = True
                    continue

                normalized.append(attachment)

            message.metadata["attachments"] = normalized

        return changed

    # ---------------------------------------------------------

    def load( self, conversation_id: str) -> Conversation:
        """
        Load a conversation.
        """
        path = self._filepath(conversation_id)

        if not path.exists():
            raise ConversationNotFound(f"Conversation '{conversation_id}' does not exist.")
        try:
            with open(path,"r",encoding="utf-8",) as file:
                data = json.load(file)

        except json.JSONDecodeError as exc:
            raise InvalidConversationError(f"Conversation '{conversation_id}' is corrupted.") from exc
        
        conversation = Conversation.from_dict(data)

        if self._migrate_legacy_attachments(conversation):
            self.save(conversation)

        return conversation

    # ---------------------------------------------------------

    def load_all(self) -> list[Conversation]:
        """
        Load every stored conversation.

        Conversations are ordered by most recently modified.
        """
        conversations: list[Conversation] = []
        for path in sorted(
            self._directory.glob("*/conversation.json"),
            key=lambda p: p.stat().st_mtime,
            reverse=True):
            try:
                with open( path, "r", encoding="utf-8") as file:
                    conversation = Conversation.from_dict(
                        json.load(file)
                    )

                if self._migrate_legacy_attachments(conversation):
                    self.save(conversation)

                conversations.append(conversation)

            except Exception:                
                # Ignore corrupted conversations.                
                continue
        return conversations

    # ---------------------------------------------------------

    def delete( self, conversation_id: str) -> None:
        """
        Delete a conversation.
        """
        path = self._filepath(conversation_id)

        if not path.exists():
            raise ConversationNotFound(f"Conversation '{conversation_id}' does not exist.")
        path.unlink()
        
        try:
            path.parent.rmdir()
        except OSError:
            pass

    # ---------------------------------------------------------

    def list(self) -> list[str]:
        """
        Return every stored conversation id.
        """        
        return [path.stem  
                for path in sorted
                (self._directory.glob("*/conversation.json"))]

    # ---------------------------------------------------------

    def count(self) -> int:
        return len(self.list())

    # ---------------------------------------------------------

    def iter_conversations(self,) -> Iterable[Conversation]:
        for conversation_id in self.list():
            yield self.load(conversation_id)

    # ---------------------------------------------------------
    # Internal Helpers
    # ---------------------------------------------------------

    FILE_NAME = "conversation.json"

    def _filepath(self, conversation_id: str) -> Path:
        return (self._directory/conversation_id/self.FILE_NAME )
