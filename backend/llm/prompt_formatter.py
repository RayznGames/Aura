
"""
Aura 2.0
backend/llm/prompt_formatter.py

Prompt formatting for Aura's LLM runtime.

Responsibilities
----------------
• Convert conversation messages into model prompts
• Support multiple chat templates
• Remain independent from llama.cpp,
  networking, storage, and the MessageBus

This module intentionally contains no business logic.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
import base64
import mimetypes
from pathlib import Path
from typing import Any

from backend.conversation import (
    Conversation,
    Message,
)


# ======================================================================
# Abstract Prompt Formatter
# ======================================================================

class PromptFormatter(ABC):
    """
    Abstract prompt formatter.

    Every supported model family should derive from this class.
    """

    # ---------------------------------------------------------

    @abstractmethod
    def format(   self,    conversation: Conversation,  system_prompt: str | None = None) -> str:
        """
        Build the final prompt for inference.
        """
        raise NotImplementedError
    
    @abstractmethod
    def format_messages(
        self,
        conversation: Conversation,
        system_prompt: str | None = None,
    ) -> list[dict[str, Any]]:
        """
        Build structured chat messages for model inference.
        """
        raise NotImplementedError


# ======================================================================
# Gemma Formatter
# ======================================================================

class GemmaPromptFormatter(PromptFormatter):
    """
    Formatter implementing Google's Gemma chat template.

    Format

        <bos>
        <start_of_turn>system
        ...
        <end_of_turn>

        <start_of_turn>user
        ...
        <end_of_turn>

        ...

        <start_of_turn>model
    """

    BOS = "<bos>"

    TURN_BEGIN = "<start_of_turn>"

    TURN_END = "<end_of_turn>"

    MODEL_ROLE = "model"

    # ---------------------------------------------------------

    def format_messages(self, conversation: Conversation, system_prompt: str | None = None) -> list[dict[str, Any]]:

        messages: list[dict[str, Any]] = []

        if system_prompt:
            messages.append({"role"     : "system",
                             "content"  : "<|think|>\n"+system_prompt})

        for message in conversation.messages:
            attachments = message.metadata.get("attachments", [])

            if not attachments:
                messages.append({"role": message.role.value,
                                 "content": message.content})
                continue

            content: list[dict[str, Any]] = []

            if message.content:
                content.append({
                    "type": "text",
                    "text": message.content,
                })

            for attachment in attachments:
                if attachment.get("type") != "image":
                    continue

                data_uri = self._attachment_data_uri(message,attachment)

                if data_uri is not None:
                    content.append({
                        "type": "image_url",
                        "image_url": {"url": data_uri},
                    })

            messages.append({
                "role": message.role.value,
                "content": content,
            })

        return messages

    # ---------------------------------------------------------

    @staticmethod
    def _attachment_data_uri(message: Message,attachment: dict[str, Any]) -> str | None:
        """
        Load the persisted attachment only when the model actually needs it.

        Conversation JSON therefore contains a small path reference while
        the multimodal prompt still receives the required data URI.
        """
        data = attachment.get("data")

        if (isinstance(data, str) and data.startswith("data:image/")):
            return data
        reference = attachment.get("path")

        if not isinstance(reference, str) or not reference:
            return None

        conversation_id = message.metadata.get("conversation_id")
        storage_root = message.metadata.get("_conversation_storage_root")

        if not conversation_id or not storage_root:
            return None

        root = Path(storage_root).resolve()
        path = (root / conversation_id / reference).resolve()

        if root not in path.parents:
            raise ValueError("Attachment reference escapes conversation storage.")

        if not path.is_file():
            raise FileNotFoundError(f"Attachment not found: {reference}")

        payload = base64.b64encode(path.read_bytes()).decode("ascii")

        mime = (attachment.get("mime_type")
            or mimetypes.guess_type(path.name)[0]
            or "application/octet-stream"
        )

        return f"data:{mime};base64,{payload}"

    # ---------------------------------------------------------

    def format(self,conversation: Conversation,system_prompt: str | None = None) -> str:

        prompt: list[str] = []

        prompt.extend([
            f"{self.TURN_BEGIN}system",
            "\n<|think|>",
            system_prompt or "",
            self.TURN_END + "\n",
        ])

        for message in conversation.messages[-2:]:
            prompt.extend([
                f"{self.TURN_BEGIN}{message.role.value}\n",
                message.content,
                self.TURN_END + "\n",
            ])

        prompt.append(
            f"{self.TURN_BEGIN}{self.MODEL_ROLE}"
        )

        return "".join(prompt)


# ======================================================================
# Formatter Factory
# ======================================================================

class PromptFormatterFactory:
    """
    Creates prompt formatters for supported model families.
    """
    _FORMATTERS = {
        "gemma": GemmaPromptFormatter,
    }

    # ---------------------------------------------------------

    @classmethod
    def create(cls,model_family: str) -> PromptFormatter:

        try:
            formatter = cls._FORMATTERS[model_family.lower()]

        except KeyError as exc:
            raise ValueError(
                f"Unsupported prompt formatter: "
                f"'{model_family}'.") from exc

        return formatter()

    # ---------------------------------------------------------

    @classmethod
    def supported_models(cls) -> tuple[str, ...]:
        return tuple(sorted(cls._FORMATTERS.keys()))

    # ---------------------------------------------------------

    @classmethod
    def register(  cls,   model_family: str,  formatter: type[PromptFormatter]) -> None:
        if not issubclass( formatter,  PromptFormatter):
            raise TypeError(
                "Formatter must derive from "
                "PromptFormatter."
            )
        cls._FORMATTERS[ model_family.lower()] = formatter
