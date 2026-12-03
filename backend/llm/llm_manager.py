"""
Aura 2.0
backend/llm/llm_manager.py

Event-driven LLM manager.

Responsibilities
----------------
• Own the LLM runtime lifecycle
• Subscribe to chat-related events
• Coordinate prompt formatting
• Coordinate inference execution
• Publish streaming chat events
• Synchronize runtime state

This module intentionally contains no inference logic.

Inference belongs to ModelRuntime.
Prompt construction belongs to PromptFormatter.
"""

from __future__ import annotations

from copy import deepcopy

import asyncio
import time
import re

from backend.core import (
    Event,
    Events,
    LoggerManager,
    MessageBus,
    StateManager,
    ConfigurationManager
)

from backend.conversation import (
    ConversationManager,
)

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from backend.memory import MemoryManager, Memory

from .generation_request import (
    GenerationRequest,
)

from .generation_response import (
    GenerationResponse,
)

from .model_runtime import (
    ModelRuntime,
)

from .prompt_formatter import (
    PromptFormatter,
)


class LLMManager:
    """
    Event-driven orchestration layer.

    Coordinates Aura's language model runtime while remaining
    independent from networking, persistence and browser logic.
    """

    # ------------------------------------------------------------------
    # Construction
    # ------------------------------------------------------------------

    def __init__(self, message_bus: MessageBus,
                state: StateManager,
                conversations: ConversationManager,
                runtime: ModelRuntime,
                formatter: PromptFormatter,
                memory_manager: MemoryManager,
                configuration: ConfigurationManager,
                runtime_gate: asyncio.Lock,) -> None:

        self._bus = message_bus
        self._state = state
        self._conversations = conversations
        self._runtime = runtime
        self._formatter = formatter
        self._memory_manager = memory_manager
        self._logger = LoggerManager.get("LLMManager" )
        self._current_request:str | None = None
        self._cancel_requested = False
        self._configuration = configuration
        self._runtime_gate = runtime_gate

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    async def start(self) -> None:
        """
        Start the LLM subsystem.
        """
        self._runtime.load()

        await self._state.set(
            True,
            "model",
            "loaded",
        )
        await self._state.set(
            self._runtime.model_name,
            "model",
            "current_model",
        )

        await self._state.set(  
            False ,        
            "model",
            "context_length",
        )

        self._logger.info(
            "LLM runtime started."
        )
    # ------------------------------------------------------------------
    def _build_memory_context(self, memory:Memory) -> str:
        """
        Convert the current Memory object into prompt context.

        This is intentionally read-only.
        It does not modify the memory model.
        """
        sections:list[str] = []

        def add_section(title: str, values: list[str]) -> None:
            if not values:
                return

            sections.append(
                f"{title}:\n"
                + "\n".join(f"- {value}" for value in values)
            )

        # ---------------------------------------------------------
        # Persistent memory
        # ---------------------------------------------------------

        add_section("Concepts", memory.concepts)
        add_section("Facts", memory.facts)
        add_section("Decisions", memory.decisions)
        add_section("Open items", memory.open_items)
        add_section("References", memory.references)

    # ---------------------------------------------------------
    # Memory episodes
    # ---------------------------------------------------------
        for episode in memory.episodes:

            if episode.summary:
                sections.append(
                    f"Summary:\n{episode.summary}"
                )

            if episode.concepts:
                sections.append(
                    "Concepts:\n- "
                    + "\n- ".join(episode.concepts)
                )

            if episode.facts:
                sections.append(
                    "Facts:\n- "
                    + "\n- ".join(episode.facts)
                )

            if episode.decisions:
                sections.append(
                    "Decisions:\n- "
                    + "\n- ".join(episode.decisions)
                )

            if episode.open_items:
                sections.append(
                    "Open items:\n- "
                    + "\n- ".join(episode.open_items)
                )

            if episode.references:
                sections.append(
                    "References:\n- "
                    + "\n- ".join(episode.references)
                )

        if not sections:
            return ""

        return (
            "<aura_memory>\n"
            "Persistent memory relevant to this conversation:\n\n"
            + "\n\n".join(sections)
            + "\n</aura_memory>")

    # ------------------------------------------------------------------
    async def activate_profile(self,profile: str,request_id: str = "") -> None:
        """
        Activate a model profile and replace the
        currently loaded llama.cpp runtime.

        The operation is rejected while generation
        is active.
        """

        # --------------------------------------------------------------
        # Already active
        # --------------------------------------------------------------

        if profile == self._configuration.active_profile:

            await self._bus.publish(
                Event(
                    event=Events.Configuration.MODEL_ACTIVATED,
                    source="LLMManager",
                    payload={
                        "request_id": request_id,
                        "profile": profile,
                        "previous_profile": profile,
                        "changed": False,
                    },
                )
            )

            return

        # --------------------------------------------------------------
        # Never switch during inference.
        # --------------------------------------------------------------

        if self._runtime.statistics.busy:

            await self._publish_error(
                request_id,
                "Cannot activate a model profile "
                "while generation is active.",
            )

            return

        previous_profile = (
            self._configuration.active_profile
        )

        # --------------------------------------------------------------
        # Validate/load the target profile BEFORE changing
        # the active configuration.
        # --------------------------------------------------------------

        try:

            self._configuration.load_profile(
                profile
            )

        except Exception as exc:

            await self._publish_error(
                request_id,
                str(exc),
            )

            return

        self._logger.info(
            "Switching model profile: %s -> %s",
            previous_profile,
            profile,
        )

        # --------------------------------------------------------------
        # Remove current runtime.
        # --------------------------------------------------------------

        self._runtime.unload()

        await self._state.set(
            False,
            "model",
            "loaded",
        )

        # --------------------------------------------------------------
        # Activate the new configuration.
        # --------------------------------------------------------------

        try:

            self._configuration.activate(
                profile
            )

            # ----------------------------------------------------------
            # ModelRuntime reads the newly active profile here.
            # ----------------------------------------------------------

            self._runtime.load()

        except Exception as exc:

            self._logger.error(
                "Failed to activate model profile '%s': %s",
                profile,
                exc,
            )

            # ----------------------------------------------------------
            # Roll back configuration and runtime.
            # ----------------------------------------------------------

            if previous_profile is not None:

                try:

                    self._configuration.activate(
                        previous_profile
                    )

                    self._runtime.load()

                    await self._state.set(
                        True,
                        "model",
                        "loaded",
                    )

                    await self._state.set(
                        self._runtime.model_name,
                        "model",
                        "current_model",
                    )

                except Exception as rollback_exc:

                    await self._state.set(
                        False,
                        "model",
                        "loaded",
                    )

                    await self._publish_error(
                        request_id,
                        "Model switch failed and "
                        f"rollback failed: {rollback_exc}",
                    )

                    return

            await self._publish_error(
                request_id,
                str(exc),
            )

            return

        # --------------------------------------------------------------
        # Update runtime state.
        # --------------------------------------------------------------

        await self._state.set(
            True,
            "model",
            "loaded",
        )

        await self._state.set(
            self._runtime.model_name,
            "model",
            "current_model",
        )

        # --------------------------------------------------------------
        # Notify browser.
        # --------------------------------------------------------------

        await self._bus.publish(
            Event(
                event=Events.Configuration.MODEL_ACTIVATED,
                source="LLMManager",
                payload={
                    "request_id": request_id,
                    "profile": profile,
                    "previous_profile": previous_profile,
                    "changed": True,
                },
            )
        )

        self._logger.info(
            "Model profile activated: %s",
            profile,
        )
    # ------------------------------------------------------------------

    async def stop(self) -> None:
        """
        Shutdown the runtime.
        """

        self._runtime.unload()

        await self._state.set(
            False,
            "model",
            "loaded",
        )

        await self._state.set(
            False,
            "model",
            "busy",
        )

        await self._state.set(
            None,
            "model",
            "current_model",
        )

        self._logger.info(
            "LLM runtime stopped."
        )
            
    # ------------------------------------------------------------------
    # Chat Events
    # ------------------------------------------------------------------

    async def on_chat_send(self,event: Event) -> None:
        """
        Handle a chat generation request.

        The event handler only prepares the request and starts the
        generation task. It must return immediately so the MessageBus
        remains available to dispatch chat.begin and chat.token events.
        """

        if self._runtime.statistics.busy:
            self._logger.warning("Ignoring generation request while busy.")
            return

        if (await self._state.get("agents")).get("active", False):
            self._logger.warning("Ignoring normal chat generation while an agent is running.")
            return

        conversation = await self._conversations._active_conversation()

        if conversation is None:
            self._logger.warning("No active conversation.")
            return
        
        memory = await self._memory_manager.load(conversation.id)
        memory_context = self._build_memory_context(memory)

        system_p = f"""You are Aura, an AI model deployed in a local AI inference engine created by RayznGames. 
                        Act human-like, do not state this information unless requested.
                        Answer the user's request directly and completely.
                        When the task requires explanation, provide sufficient detail to fully address and complete the request.                                             
                         1. Understand the intent behind the request
                         2. create a step-by-step plan to identify the intent and create a viable plan to satisfy and complete the user's request 
                         3. Follow carefully the step by step plan and ensure every step is completed successfully 
                        Spare no effort and time in the response, spare no tokens to generate the answer or code necessary 
                        make sure it satisfies the request or creates a viable plan to satisfy the request in the future, 
                        with proper structure, and detail\n{memory_context}"""
        
        formatting_conversation = conversation
        if any(message.metadata.get("attachments")
               for message in conversation.messages[-6:]):
            formatting_conversation = deepcopy(conversation)

            for message in formatting_conversation.messages:
                if message.metadata.get("attachments"):
                    message.metadata["_conversation_storage_root"] = str(self._conversations.store.directory)
                    message.metadata["conversation_id"] = conversation.id

        llm = self._configuration.model_section("generation")

        structured_messages = self._formatter.format_messages(conversation=formatting_conversation, system_prompt=system_p,)

        self._logger.debug(llm)

        request = GenerationRequest(
            request_id=event.payload.get("request_id", ""),
            source=event.source,
            prompt="",
            messages=structured_messages,
            temperature=llm["temperature"],
            top_p=llm["top_p"],
            top_k=llm["top_k"],
            repeat_penalty=llm["repeat_penalty"],
            frequency_penalty=llm["frequency_penalty"],
            max_tokens=llm["max_tokens"],
            stop=tuple(llm["stop"]),
        )

        self._current_request = request.request_id
        self._cancel_requested = False

        await self._state.set(True,"model","busy")

        asyncio.create_task(
            self._run_generation(request),
            name=f"AuraGeneration-{request.request_id}",
        )

    async def _run_generation(self,request: GenerationRequest) -> None:
            """
            Execute one LLM generation independently from the MessageBus
            chat.send handler.

            The synchronous llama.cpp generator runs in a worker thread.
            Tokens are returned to the asyncio event loop one at a time.
            """
            await self._publish_begin(request)
            start = time.perf_counter()
            completion: list[str] = []

            try:  
                async with self._runtime_gate:
                    generator = await asyncio.to_thread(
                        self._runtime.generate_stream,
                        request,
                    )

                    while True:
                        token = await asyncio.to_thread(
                            next,
                            generator,
                            None,
                        )
                        if token is None:
                            break

                        if self._cancel_requested:
                            break

                        completion.append(token.token)
                        await self._publish_token(token)

                    elapsed = (time.perf_counter()- start)
                    
                    contents = re.sub(r'<\|?channel>.*?<channel\|?>', "", "".join(completion), flags=re.DOTALL).strip()
                    response = GenerationResponse(
                        request_id=request.request_id,
                        content= contents, #"".join(completion),
                        generation_time=elapsed,
                        completion_tokens=len(completion),
                    )

                    await self._state.set(
                        self._runtime.statistics.tokens_generated,
                        "model",
                        "tokens_generated",
                    )

                    await self._state.set(
                        elapsed,
                        "model",
                        "last_generation_time",
                    )

                    await self._publish_complete(response)

            except Exception as exc:
                await self._publish_error(request.request_id,str(exc))

            finally:
                await self._state.set(False,"model","busy")
                self._current_request = None
                self._cancel_requested = False
    # ------------------------------------------------------------------

    async def on_chat_cancel(self,  event: Event) -> None:
        """
        Request cancellation of the active generation.
        """
        if self._current_request is None:
            return
        
        self._cancel_requested = True
        self._logger.info("Generation cancelled.")

    # ------------------------------------------------------------------
    # Event Publishing
    # ------------------------------------------------------------------

    async def _publish_begin(self,request: GenerationRequest) -> None:

        await self._bus.publish(
            Event(event=Events.Chat.BEGIN,
                source="LLMManager",
                payload={ "request_id":request.request_id}
                )

        )

    # ------------------------------------------------------------------

    async def _publish_token( self, token) -> None:

        await self._bus.publish(

            Event( event=Events.Chat.TOKEN,
                    source="LLMManager",
                    payload={"request_id": token.request_id,
                             "token": token.token,
                             "index": token.index}                             
                )
        )

    # ------------------------------------------------------------------

    async def _publish_complete(self, response: GenerationResponse) -> None:

        await self._bus.publish(

            Event( event=Events.Chat.COMPLETE,
                    source="LLMManager",
                    payload={ "request_id": response.request_id,
                            "content": response.content,
                            "generation_time": response.generation_time,
                            "completion_tokens": response.completion_tokens}, 
                            )
        )

    # ------------------------------------------------------------------

    async def _publish_error( self, request_id: str,  message: str,) -> None:

        self._logger.exception(message)

        await self._bus.publish(
            Event(event=Events.ERROR,
                source="LLMManager",
                payload={"request_id": request_id, "message": message} )
        )

    @property
    def runtime_gate(self) -> asyncio.Lock:
        return self._runtime_gate
