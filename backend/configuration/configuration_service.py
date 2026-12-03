"""
Aura 2.0
backend/configuration/configuration_service.py

Frontend configuration protocol service.

Responsibilities
----------------
• Handle browser configuration requests
• Read and save model profiles
• Publish configuration responses

This module contains no browser or WebSocket logic.
"""

from __future__ import annotations

from typing import Any

from backend.core import (
    ConfigurationManager,
    Event,
    Events,
    MessageBus,
)
from backend.llm import (
    LLMManager,
)

class ConfigurationService:

    SOURCE = "ConfigurationService"

    # ==================================================================
    # Construction
    # ==================================================================

    def __init__(
        self,
        message_bus: MessageBus,
        configuration: ConfigurationManager,
        llm: LLMManager,
    ) -> None:

        self._bus = message_bus
        self._configuration = configuration
        self._llm = llm

    # ==================================================================
    # Model Profiles
    # ==================================================================
    async def on_model_create(self, event: Event) -> None:
        """
        Create a new model profile from supplied configuration.
        """
        profile = event.payload.get("profile")
        configuration = event.payload.get("configuration")

        if not isinstance(profile, str) or not profile.strip():
            await self._publish_error(event,"Missing model profile name.")
            return

        if not isinstance(configuration, dict):
            await self._publish_error(event,"Missing model profile configuration.")
            return

        try:
            self._configuration.create_profile(profile,configuration)

        except Exception as exc:
            await self._publish_error(event,str(exc))
            return

        await self._bus.publish(
            Event(
                event=Events.Configuration.MODEL_CREATED,
                source=self.SOURCE,
                payload={
                    "request_id":
                        event.payload.get(
                            "request_id",
                            "",
                        ),

                    "profile":
                        profile,

                    "configuration":
                        configuration,
                },
            )
        )

    async def on_model_list(self,event: Event) -> None:
        """
        Return the available model profiles and active profile.
        """
        profiles = self._configuration.list_profiles()

        await self._bus.publish(
            Event(
                event=Events.Configuration.MODEL_LISTED,
                source=self.SOURCE,
                payload={
                    "request_id":
                        event.payload.get(
                            "request_id",
                            "",
                        ),

                    "profiles":
                        profiles,

                    "active":
                        self._configuration.active_profile,
                },
            )
        )
    # ------------------------------------------------------------------
    async def on_model_activate(self,event: Event) -> None:

        profile = event.payload.get("profile")

        if not isinstance(profile, str):
            await self._publish_error(event,"Missing model profile name.")
            return

        await self._llm.activate_profile(profile, event.payload.get("request_id","",))
    # ------------------------------------------------------------------

    async def on_model_get(self,event: Event) -> None:
        """
        Return a model profile.

        If no profile is supplied, return the currently
        active profile.
        """
        profile = event.payload.get("profile")

        if profile is None:
            profile = self._configuration.active_profile

        if profile is None:
            await self._publish_error(event,"No model profile is available.")
            return

        try:
            configuration = (self._configuration.load_profile(profile))

        except Exception as exc:
            await self._publish_error(event,str(exc),)
            return

        await self._bus.publish(
            Event(
                event=Events.Configuration.MODEL_UPDATED,
                source=self.SOURCE,
                payload={
                    "request_id":
                        event.payload.get("request_id",""),
                    "profile":
                        profile,
                    "active":
                        profile == self._configuration.active_profile,
                    "configuration":
                        configuration,
                },
            )
        )

    # ------------------------------------------------------------------

    async def on_model_save(
        self,
        event: Event,
    ) -> None:
        """
        Save a model profile.

        The profile is validated by ConfigurationManager
        before it is persisted.
        """

        profile = event.payload.get(
            "profile"
        )

        configuration = event.payload.get(
            "configuration"
        )

        if not isinstance(
            profile,
            str,
        ):

            await self._publish_error(
                event,
                "Missing model profile name.",
            )
            return

        if not isinstance(
            configuration,
            dict,
        ):

            await self._publish_error(
                event,
                "Missing model profile configuration.",
            )
            return

        try:

            self._configuration.save_profile(
                profile,
                configuration,
            )

        except Exception as exc:

            await self._publish_error(
                event,
                str(exc),
            )
            return

        await self._bus.publish(
            Event(
                event=Events.Configuration.MODEL_SAVED,
                source=self.SOURCE,
                payload={
                    "request_id":
                        event.payload.get(
                            "request_id",
                            "",
                        ),

                    "profile":
                        profile,

                    "configuration":
                        configuration,

                    "active":
                        profile ==
                        self._configuration.active_profile,
                },
            )
        )

    # ==================================================================
    # Errors
    # ==================================================================

    async def _publish_error(
        self,
        event: Event,
        message: str,
    ) -> None:

        await self._bus.publish(
            Event(
                event=Events.ERROR,
                source=self.SOURCE,
                payload={
                    "request_id":
                        event.payload.get(
                            "request_id",
                            "",
                        ),

                    "message":
                        message,
                },
            )
        )