"""
Aura 2.0
backend/memory/memory_store.py

Persistent JSON storage for Aura conversation memories.

Responsibilities
----------------
• Persist Memory objects
• Load Memory objects
• Create new memories
• Delete memories
• Verify memory existence

This module intentionally contains no business logic.
"""

from __future__ import annotations
import json

from pathlib import Path

from backend.core import (
    MemoryNotFound,
    MemoryCorrupted,
)

from .memory_models import (
    Memory,
)

class MemoryStore:
    """
    Persistent JSON storage for conversation memories.
    Each conversation owns exactly one memory document.
    """

    FILE_NAME = "memory.json"

    # ------------------------------------------------------------------
    # Construction
    # ------------------------------------------------------------------

    def __init__( self, conversation_root: str | Path) -> None:

        self._root = Path(conversation_root)
        self._root.mkdir(parents=True,exist_ok=True,)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def exists(self,conversation_id: str,) -> bool:
        """
        Returns True if the conversation memory exists.
        """
        return self._filepath(conversation_id).exists()

    # ------------------------------------------------------------------

    def create(self,memory: Memory) -> Memory:
        """
        Persist a newly created memory.
        """
        self.save(memory)
        return memory

    # ------------------------------------------------------------------

    def save(self,memory: Memory) -> None:
        """
        Persist a memory document.
        """
        path = self._filepath(memory.metadata.conversation_id)

        path.parent.mkdir(parents=True,exist_ok=True,)

        with open(path,"w",encoding="utf-8") as file:
            json.dump(
                memory.to_dict(),
                file,
                indent=4,
                ensure_ascii=False,
            )

    # ------------------------------------------------------------------

    def load(self,conversation_id: str) -> Memory:
        """
        Load a conversation memory.
        """
        path = self._filepath(conversation_id)

        if not path.exists():
            raise MemoryNotFound(f"Memory for conversation "f"'{conversation_id}' does not exist.")

        try:
            with open(path,"r",encoding="utf-8") as file:
                data = json.load(file)

        except json.JSONDecodeError as exc:
            raise MemoryCorrupted(f"Memory '{conversation_id}' is corrupted.") from exc
        return Memory.from_dict(data)

    # ------------------------------------------------------------------

    def delete(self,conversation_id: str) -> None:
        """
        Delete a conversation memory.
        """
        path = self._filepath(conversation_id)

        if not path.exists():
            raise MemoryNotFound(f"Memory for conversation "f"'{conversation_id}' does not exist.")
        path.unlink()
        try:
            path.parent.rmdir()
        except OSError:
            pass

    # ------------------------------------------------------------------

    def list(self) -> list[str]:
        """
        Returns every conversation id that currently
        owns a memory document.
        """
        memories: list[str] = []
        for path in self._root.glob("*/memory.json"):
            memories.append(path.parent.name)
        memories.sort()
        return memories

    # ------------------------------------------------------------------

    def count(self) -> int:
        """
        Returns the total number of stored memories.
        """
        return len(self.list())

    # ------------------------------------------------------------------
    # Internal Helpers
    # ------------------------------------------------------------------

    def _filepath(self,conversation_id: str) -> Path:
        """
        Returns the path to a conversation's memory file.
        conversation_files/
            <conversation_id>/
                memory.json
        """
        return (self._root/ conversation_id/ self.FILE_NAME)