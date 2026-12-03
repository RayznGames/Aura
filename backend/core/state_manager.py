"""
Aura 2.0
backend/core/state_manager.py

Central runtime state manager.

Responsibilities
----------------
• Own the application's runtime state
• Provide asynchronous, thread-safe state access
• Support hierarchical path traversal
• Maintain a runtime version counter
• Provide runtime snapshots

Unlike the MessageBus, which transports events, the StateManager owns
the current application state.

This module intentionally contains no application logic.
"""

from __future__ import annotations

import asyncio

from copy import deepcopy
from typing import Any

from .events import Event


class StateManager:
    """
    Central runtime state.

    StateManager is the single authoritative source of
    Aura's runtime state.

    Every mutation increments the version counter.
    """
    # ------------------------------------------------------------------
    # Construction
    # ------------------------------------------------------------------

    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._version = 0
        self._state = {

            #
            # Conversation
            #
            "conversation": {
                "active": None,
                "loaded": [],
            },

            #
            # LLM Runtime
            #
            "model": {
                "loaded": False,
                "busy": False,
                "current_model": None,
                "context_length": 0,
                "tokens_generated": 0,
                "last_generation_time": 0.0,
            },

            #
            # Future Subsystems
            #
            "agents": {
                "active": False,
            },
            "clients": {},
            "files": {},
            "memory": {},
            "settings": {},

            #
            # Runtime
            #
            "runtime": {
                "started": None,
                "uptime": 0,
            },

        }

    # ==================================================================
    # Generic API
    # ==================================================================

    async def get(
        self,
        *path: str,
    ) -> Any:
        """
        Retrieve a value from the runtime state.

        Example
        -------
            await state.get(
                "conversation",
                "active"
            )
        """

        async with self._lock:
            value = self._state

            for key in path:
                value = value[key]

            return deepcopy(value)

    # ------------------------------------------------------------------

    async def set( self, value: Any, *path: str) -> None:
        """
        Set a value within the runtime state.

        Example
        -------
            await state.set(
                conversation_id,
                "conversation",
                "active"
            )
        """
        async with self._lock:
            ref = self._state

            for key in path[:-1]:
                ref = ref[key]

            previous = ref.get(path[-1])

            if previous == value:
                return

            ref[path[-1]] = value
            self._version += 1

    # ------------------------------------------------------------------

    async def update( self, mapping: dict[str, Any], *path: str) -> None:
        """
        Update a dictionary node.

        Example
        -------
            await state.update(
                {
                    "busy": False,
                    "loaded": True,
                },
                "model"
            )
        """
        async with self._lock:
            ref = self._state

            for key in path:
                ref = ref[key]

            ref.update(mapping)
            self._version += 1

    # ------------------------------------------------------------------

    async def remove( self,  key: str,  *path: str) -> None:
        """
        Remove a value from a dictionary node.
        """
        async with self._lock:
            ref = self._state

            for p in path:
                ref = ref[p]

            if key in ref:
                ref.pop(key)
                self._version += 1

    # ==================================================================
    # Snapshot
    # ==================================================================

    async def snapshot( self) -> dict[str, Any]:
        """
        Return a complete runtime snapshot.
        """
        async with self._lock:
            return {
                "version": self._version,
                "state": deepcopy( self._state)
                }

    # ==================================================================
    # Reset
    # ==================================================================

    async def clear( self,) -> None:
        """
        Restore the default runtime state.
        """
        async with self._lock:
            self._version = 0
            self._state = deepcopy( StateManager()._state)

    # ==================================================================
    # Event Integration
    # ==================================================================

    async def on_conversation_open( self, event: Event) -> None:

        await self.set( event.payload["conversation_id"],
                        "conversation",
                        "active",
        )

    # ------------------------------------------------------------------

    async def on_model_loaded( self,  event: Event ) -> None:

        await self.update(
            {
                "loaded": True,
                "busy": False,
                "current_model":
                    event.payload["model"],
                "context_length":
                    event.payload.get(
                        "context_length",
                        0,
                    ),
            },
            "model",
        )

    # ------------------------------------------------------------------

    async def on_generation_begin( self, event: Event) -> None:

        await self.set(
            True,
            "model",
            "busy",
        )

    # ------------------------------------------------------------------

    async def on_generation_complete( self,  event: Event) -> None:

        await self.update(
            {
                "busy": False,
                "tokens_generated":
                    event.payload.get( "tokens_generated", 0 ),
                "last_generation_time":
                    event.payload.get("generation_time",  0.0),
            },
            "model",

        )

    # ------------------------------------------------------------------
    async def on_agent_started(self,  event: Event) -> None:

        async with self._lock:
            self._state["agents"][event.payload["agent"]] = {
                "status": "running",
                "task": event.payload.get( "task" )
            }
            self._version += 1

    # ------------------------------------------------------------------
    async def on_agent_completed( self,  event: Event) -> None:

        async with self._lock:
            agent = event.payload["agent"]

            if agent not in self._state["agents"]:
                return

            self._state["agents"][agent]["status"] = "completed"
            self._version += 1

    # Diagnostics
    @property
    def version(self) -> int:
        return self._version

    # ------------------------------------------------------------------

    @property
    def state(self) -> dict[str, Any]:
        return deepcopy( self._state )
