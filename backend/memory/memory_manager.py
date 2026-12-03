"""
Aura 2.0
backend/memory/memory_manager.py

Memory orchestration layer.

Responsibilities
----------------
• Create memories
• Open memories
• Delete memories
• Stabilize completed conversation updates
• Persist stabilized memory
• Publish memory.updated events
• Synchronize runtime state

This module owns the business logic for Aura's memory subsystem.

The ModelRuntime is supplied during construction by AuraBootstrap.
"""

from __future__ import annotations

import asyncio
import json
import re
from typing import Any
from backend.llm.generation_request import (GenerationRequest,)
from backend.llm.model_runtime import ModelRuntime
from backend.llm.prompt_formatter import PromptFormatter
from backend.conversation import Conversation, Message, MessageRole
from backend.core import (
    ConfigurationManager,
    Event,
    Events,
    LoggerManager,
    MessageBus,
    StateManager,
)
from .memory_models import (
    Memory,
    MemoryEpisode,
    MemoryMetadata,
    utc_now,
)
from .memory_store import MemoryStore


class MemoryManager:

    SOURCE = "MemoryManager"

     # Run memory inference once every N completed assistant turns.
    STABILIZATION_TURN_INTERVAL = 2
    # ---------------------------------------------------------

    def __init__(self,
                 bus: MessageBus,
                 state: StateManager,
                 store: MemoryStore,
                 configuration: ConfigurationManager,
                 runtime: ModelRuntime,
                 runtime_gate: asyncio.Lock,
                 formatter: PromptFormatter) -> None:

        self._bus = bus
        self._state = state
        self._store = store
        self._configuration = configuration

        self._runtime =  runtime
        self._runtime_gate = runtime_gate

        self._logger = LoggerManager.get(self.SOURCE)

        # Stabilization is serialized so two conversation.updated
        # events cannot mutate the same memory concurrently.
        self._stabilization_lock = asyncio.Lock()
        self._formatter = formatter
        

    # =========================================================
    # Internal methods
    # =========================================================

    async def create(self, conversation_id: str) -> Memory:
        if self._store.exists(conversation_id):
            return self._store.load(conversation_id)

        memory = Memory(
            metadata=MemoryMetadata(
                conversation_id=conversation_id,
            )
        )
        self._store.create(memory)
        return memory

    # ---------------------------------------------------------

    async def load(self, conversation_id: str) -> Memory:
        if not self._store.exists(conversation_id):
            return await self.create(conversation_id)

        return self._store.load(conversation_id)

    # ---------------------------------------------------------

    async def save(self, memory: Memory) -> None:
        self._store.save(memory)

    # ---------------------------------------------------------

    async def delete(self, conversation_id: str) -> None:
        if self._store.exists(conversation_id):
            self._store.delete(conversation_id)

    # ---------------------------------------------------------

    async def exists(self, conversation_id: str) -> bool:
        return self._store.exists(conversation_id)

    # =========================================================
    # Conversation Events
    # =========================================================

    async def on_create(self, event: Event) -> None:
        conversation_id = await self._state.get("conversation","active")

        if conversation_id is None:
            return

        memory = await self.create(conversation_id)

        await self._publish_updated(
            memory,
            event.payload.get("request_id", ""),
        )

    # ---------------------------------------------------------

    async def on_open(self, event: Event) -> None:
        memory = await self.load(event.payload["id"])

        await self._publish_updated(
            memory,
            event.payload.get("request_id", ""),
        )

    # ---------------------------------------------------------

    async def on_delete(self, event: Event) -> None:
        await self.delete(event.payload["id"])

        await self._bus.publish(
            Event(
                event=Events.Memory.UPDATED,
                source=self.SOURCE,
                payload={
                    "request_id":
                        event.payload.get("request_id", ""),
                    "memory": None,
                },
            )
        )

    # ---------------------------------------------------------

    async def on_conversation_updated(self, event: Event) -> None:
        """
        Observe authoritative conversation.updated events.

        Memory stabilization is intentionally NOT performed after every
        assistant response. It runs once every
        STABILIZATION_TURN_INTERVAL completed assistant turns.

        A turn is counted by persisted assistant messages. When the
        threshold is reached, stabilization processes every message that
        has accumulated since the previous stabilization.
        """

        payload = event.payload
        active_id = payload.get("active")

        if not active_id:
            return

        conversations = payload.get("conversations", [])

        conversation_data = next(
            (
                item
                for item in conversations
                if item.get("id") == active_id
            ),
            None,
        )

        if conversation_data is None:
            return

        messages = conversation_data.get("messages", [])

        if not messages:
            return

        # Only assistant completion events are valid stabilization
        # boundaries.
        if messages[-1].get("role") != "assistant":
            return

        # Count completed assistant turns.
        assistant_turns = sum(
            1
            for message in messages
            if message.get("role") == "assistant"
        )

        if assistant_turns == 0:
            return

        # Stabilize only every N completed turns.
        if assistant_turns % self.STABILIZATION_TURN_INTERVAL != 0:
            return

        self._logger.debug(
            "Memory stabilization threshold reached for conversation "
            "'%s': assistant_turns=%d interval=%d",
            active_id,
            assistant_turns,
            self.STABILIZATION_TURN_INTERVAL,
        )

        asyncio.create_task(
            self._stabilize_conversation(
                conversation_data,
                request_id=payload.get("request_id", ""),
            )
        )

    # =========================================================
    # Memory stabilization
    # =========================================================

    async def _stabilize_conversation(self,conversation_data: dict[str, Any],request_id: str = "") -> None:

        async with self._stabilization_lock:
            conversation_id = conversation_data["id"]

            try:
                memory = await self.load(conversation_id)
                messages = conversation_data.get("messages",[])

                current_count = len(messages)
                previous_count = memory.metadata.message_count

                # Nothing new to stabilize.
                if current_count <= previous_count:
                    return

                new_messages = messages[previous_count:]

                if not new_messages:
                    return

                # Stabilization must always operate on completed turns.
                if new_messages[-1].get("role") != "assistant":
                    return

                stabilization_conversation = Conversation(id=conversation_id,)
                stabilization_conversation.messages = [
                    Message(
                        role=MessageRole(message["role"]),
                        content=message.get("content", ""),
                        metadata=message.get("metadata", {}),
                    )
                    for message in new_messages
                ]

                if not self._runtime.loaded:
                    self._logger.error(
                        "Memory stabilization skipped: "
                        "ModelRuntime is not loaded."
                    )
                    return

                # ---------------------------------------------------------
                # Build the small extraction request.
                # ---------------------------------------------------------

                #prompt = self._build_stabilization_prompt()
                #structured_messages = self._formatter.format_messages(conversation=stabilization_conversation,system_prompt=prompt)
                prompt = self._build_stabilization_prompt()

                episode_lines = []

                for message in new_messages:
                    role = message.get("role", "unknown")
                    content = message.get("content", "")

                    episode_lines.append(f"[{role}]\n{content}")

                episode_text = "\n\n".join(episode_lines)

                structured_messages = [
                    {
                        "role": "system",
                        "content": f"<|think|>\n{prompt}",
                    },
                    {
                        "role": "user",
                        "content": (
                            "Analyze the completed conversation episode below.\n\n"
                            "<conversation_episode>\n"
                            f"{episode_text}\n"
                            "</conversation_episode>\n\n"
                            "Extract the durable memory from this episode now. "
                            "Return only the required JSON object."
                        ),
                    },
                ]

                generation = self._configuration.model_section("generation")

                request = GenerationRequest(
                    source="MemoryManager",
                    prompt="",
                    messages=structured_messages,
                    # Memory extraction should be deterministic.
                    temperature=0.2,
                    top_p=generation.get("top_p", 0.95),
                    top_k=generation.get("top_k", 64),
                    repeat_penalty=generation.get("repeat_penalty",1.1,),
                    frequency_penalty=0.0,
                    # The required JSON is intentionally small.
                    max_tokens=4096,
                    stop=tuple(generation.get("stop",("<eos>"),)),
                    stream=False,
                    echo=False,
                    metadata={
                        "conversation_id": conversation_id,
                        "memory_revision":
                            memory.metadata.revision,
                        "message_count": current_count,
                    },
                )
                self._logger.debug(
                    "Memory stabilization messages:\n%s",
                    json.dumps(
                        structured_messages,
                        indent=2,
                        ensure_ascii=False,
                    ),
                )
                # ---------------------------------------------------------
                # Reset only the llama.cpp KV cache, then generate.
                # ---------------------------------------------------------
                async with self._runtime_gate:

                    self._runtime.reset()                   
                    response = await asyncio.to_thread(self._runtime.generate,request)

                # ---------------------------------------------------------
                # Parse the model's six-field episode.
                # ---------------------------------------------------------

                stabilized = self._parse_stabilization_response(response.content)

                # ---------------------------------------------------------
                # Create the immutable episode record.
                # ---------------------------------------------------------

                episode = MemoryEpisode(
                    summary=stabilized["summary"],
                    concepts=stabilized["concepts"],
                    facts=stabilized["facts"],
                    decisions=stabilized["decisions"],
                    open_items=stabilized["open_items"],
                    references=stabilized["references"],
                    raw_conversation=[
                        f"{message.get('role', 'unknown')}: "
                        f"{message.get('content', '')}"
                        for message in new_messages
                    ],
                    metadata={
                        "message_start": previous_count,
                        "message_end": current_count,
                    },
                )

                memory.episodes.append(episode)

                # ---------------------------------------------------------
                # Deterministically merge the new episode into persistent
                # memory. The model does not manage persistent state.
                # ---------------------------------------------------------

                memory.concepts = self._merge_memory_items(memory.concepts,episode.concepts)
                memory.facts = self._merge_memory_items(memory.facts,episode.facts)
                memory.decisions = self._merge_memory_items(memory.decisions,episode.decisions)
                memory.open_items = self._merge_memory_items(memory.open_items,episode.open_items)
                memory.references = self._merge_memory_items(memory.references,episode.references)

                # ---------------------------------------------------------
                # Advance the memory revision only after successful
                # stabilization and persistence preparation.
                # ---------------------------------------------------------

                memory.metadata.message_count = current_count
                memory.metadata.episode_count = len(memory.episodes)
                memory.metadata.revision += 1
                memory.metadata.updated = utc_now()

                await self.save(memory)

                await self._publish_updated(memory,request_id)

                self._logger.info(
                    "Memory stabilized for conversation %s "
                    "(messages=%d, revision=%d).",
                    conversation_id,
                    current_count,
                    memory.metadata.revision,
                )

            except Exception as exc:

                self._logger.exception(
                    "Memory stabilization failed for conversation "
                    "'%s': %s",
                    conversation_id,
                    exc,
                )

                await self._bus.publish(
                    Event(
                        event=Events.ERROR,
                        source=self.SOURCE,
                        payload={
                            "request_id": request_id,
                            "message":
                                "Memory stabilization failed: "
                                f"{exc}",
                        },
                    )
                )

    # ---------------------------------------------------------
    @staticmethod
    def _build_stabilization_prompt() -> str:

        return """
    You are Aura's memory extraction subsystem.

    Your task is to extract durable memory from a completed conversation
    episode supplied by the user message.

    You are NOT participating in the conversation.

    Do not answer, continue, or roleplay the conversation.
    Do not address the user.
    Do not provide advice.
    Do not explain your reasoning.
    Do not reproduce the conversation.
    Do not invent information.

    Extract only information that remains useful after this conversation
    episode is over.

    Return ONLY one valid JSON object.

    Required JSON structure:
    {
    "summary": "concise summary of this episode",
    "concepts": ["durable concepts introduced or clarified"],
    "facts": ["durable factual information established"],
    "decisions": ["decisions made"],
    "open_items": ["unfinished tasks, questions, or follow-ups"],
    "references": ["important files, technologies, identifiers, or references"]
    }

    Rules:
    - Every field is required.
    - "summary" must be a string.
    - Every other field must be an array of strings.
    - Use an empty array when a category contains nothing durable.
    - Keep each item concise.
    - Do not duplicate items.
    - Only record information useful beyond this episode.
    - Do not invent facts or intentions.
    - Do not include temporary conversational wording.
    - Do not respond conversationally.
    - Do not output Markdown.
    - Do not output code fences.
    - The first character of your response must be '{'.
    - The last character of your response must be '}'.
    """.strip()
    # ---------------------------------------------------------

    @staticmethod
    def _parse_stabilization_response(contents: str) -> dict[str, Any]:

        content = re.sub(r'<\|?channel>.*?<channel\|?>', "", "".join(contents), flags=re.DOTALL).strip()   
   
        if not isinstance(content, str):
            raise ValueError("Memory stabilizer returned non-text output.")
        
        text = content.strip()
        if not text:
            raise ValueError("Memory stabilizer returned an empty response.")

        # --------------------------------------------------------------
        # Be tolerant of an accidental Markdown JSON fence without
        # accepting arbitrary surrounding model output.
        # --------------------------------------------------------------

        if text.startswith("```"):

            lines = text.splitlines()

            if lines and lines[0].startswith("```"):
                lines = lines[1:]

            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]

            text = "\n".join(lines).strip()
        try:
            #self._logger.debug("MEMORY INFERENCE OUTPUT:\n",text)
            repaired = re.sub(
            r'\\(?!["\\/bfnrt]|u[0-9a-fA-F]{4})',
            r'\\\\',
            text,        )  
            parsed = json.loads(repaired)

           
        except json.JSONDecodeError as exc:                
                raise ValueError("Memory stabilizer returned invalid JSON.") from exc

        if not isinstance(parsed, dict):
            raise ValueError("Memory stabilizer JSON must be an object.")

        required_fields = {
            "summary",
            "concepts",
            "facts",
            "decisions",
            "open_items",
            "references",
        }

        if set(parsed.keys()) != required_fields:
            raise ValueError("Memory stabilizer JSON has an invalid structure.")

        if not isinstance(parsed["summary"], str):
            raise ValueError("Memory stabilizer summary must be a string.")

        list_fields = (
            "concepts",
            "facts",
            "decisions",
            "open_items",
            "references",
        )

        for field in list_fields:

            value = parsed[field]

            if not isinstance(value, list):
                raise ValueError(
                    f"Memory stabilizer field '{field}' "
                    "must be an array."
                )

            if not all(
                isinstance(item, str)
                for item in value
            ):
                raise ValueError(
                    f"Memory stabilizer field '{field}' "
                    "must contain only strings."
                )

        return {
            "summary": parsed["summary"].strip(),
            "concepts": MemoryManager._string_list(
                parsed["concepts"]
            ),
            "facts": MemoryManager._string_list(
                parsed["facts"]
            ),
            "decisions": MemoryManager._string_list(
                parsed["decisions"]
            ),
            "open_items": MemoryManager._string_list(
                parsed["open_items"]
            ),
            "references": MemoryManager._string_list(
                parsed["references"]
            ),
        }

    # ---------------------------------------------------------

    @staticmethod
    def _string_list(value: Any) -> list[str]:

        if not isinstance(value, list):
            return []

        return list(
            dict.fromkeys(
                str(item).strip()
                for item in value
                if str(item).strip()
            )
        )
    @staticmethod
    def _merge_memory_items(existing: list[str],new_items: list[str]) -> list[str]:
        return list(dict.fromkeys( [*existing,*new_items,] ))
    # =========================================================
    # Publishing
    # =========================================================

    async def _publish_updated(self,memory: Memory,request_id: str = "") -> None:

        await self._bus.publish(
            Event(
                event=Events.Memory.UPDATED,
                source=self.SOURCE,
                payload={
                    "request_id": request_id,
                    "memory": memory.to_dict(),
                },
            )
        )
