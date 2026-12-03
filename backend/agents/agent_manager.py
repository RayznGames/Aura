"""Event-driven agent orchestration built on Aura's existing LLM runtime."""
from __future__ import annotations

import asyncio
import re
import time
from copy import deepcopy
from typing import Any

from backend.core import Event, Events, LoggerManager, MessageBus, StateManager, ConfigurationManager
from backend.conversation import ConversationManager, Message, MessageRole, utc_now
from backend.llm import GenerationRequest, ModelRuntime, PromptFormatter
from .task_planner import TaskPlan, TaskStep


class AgentManager:
    SOURCE = "AgentManager"

    def __init__(self, bus: MessageBus, state: StateManager,
                 conversations: ConversationManager, runtime: ModelRuntime,
                 formatter: PromptFormatter, memory_manager: Any,
                 llm_manager: Any, configuration: ConfigurationManager,
                 runtime_gate: asyncio.Lock) -> None:
        self._bus = bus
        self._state = state
        self._conversations = conversations
        self._runtime = runtime
        self._formatter = formatter
        self._memory_manager = memory_manager
        self._llm_manager = llm_manager
        self._configuration = configuration
        self._runtime_gate = runtime_gate
        self._logger = LoggerManager.get(self.SOURCE)
        self._task: asyncio.Task | None = None
        self._cancel_requested = False
        self._active_agent_id: str | None = None

    async def on_start(self, event: Event) -> None:
        if self._task is not None and not self._task.done():
            await self._publish_error(event.payload.get("request_id", ""), "An agent is already running.")
            return
        content = event.payload.get("content", "")
        if not isinstance(content, str) or not content.strip():
            await self._publish_error(event.payload.get("request_id", ""), "Agent prompt cannot be empty.")
            return
        self._cancel_requested = False
        self._active_agent_id = event.payload.get("request_id") or event.event_id
        attachments = event.payload.get("attachments", [])
        self._pending_attachments = attachments if isinstance(attachments, list) else []
        self._task = asyncio.create_task(
            self._run(content.strip(), event.payload.get("request_id", "")),
            name=f"AuraAgent-{self._active_agent_id}",
        )

    async def on_cancel(self, event: Event) -> None:
        self._cancel_requested = True
        if self._task is None or self._task.done():
            return
        await self._publish_progress({"status": "cancelling", "message": "Cancellation requested."})

    async def _run(self, goal: str, request_id: str) -> None:
        plan: TaskPlan | None = None
        conversation_id: str | None = None
        active_step: TaskStep | None = None
        try:
            # Reuse the normal conversation persistence path for the user turn,
            # without publishing chat.send (which would also start ordinary inference).
            # Mark the agent active after the user turn is persisted, so the
            # standard conversation path can still save this initial prompt.
            await self._conversations.on_chat_send(Event(
                event=Events.Chat.SEND,
                source=self.SOURCE,
                payload={"content": goal, "request_id": request_id,
                         "attachments": getattr(self, "_pending_attachments", [])},
            ))
            await self._state.set(True, "agents", "active")
            conversation = await self._conversations._active_conversation()
            conversation_id = conversation.id

            await self._publish_progress({
                "status": "planning", "goal": goal,
                "conversation_id": conversation_id,
                "message": "Creating task plan…",
            })
            planner_prompt = ("""Create a concise, ordered step-by-step plan to complete the user's task.
                Return ONLY valid JSON matching this schema
                Required JSON schema:
                ```json
                {
                "goal":"Step goal",
                "steps":
                [
                    {"title":"short title",
                    "prompt":"specific instructions for this step"},
                ]
                }
                ```
                Each step prompt must be independently actionable and should build on earlier steps.
                Use 2-8 steps where appropriate. Do not include Markdown fences.\n\n"""
                f"USER TASK:\n{goal}"
            )
            #this infer is for planning and uses special bolena parameter
            plan_text = await self._infer(planner_prompt, request_id=f"{request_id}:plan", 
                                                        conversation_id=conversation_id, isPlannning=True)
            plan = TaskPlan.from_model_output(plan_text, goal)

            # The orchestrator owns finalization; the planner cannot omit or
            # accidentally duplicate the final synthesis step.
            plan.steps.append(TaskStep(
                title="Final synthesis",
                prompt="Consolidate the completed task results into the final answer.",
                kind="synthesis",
            ))

            plan.status = "running"
            await self._save_plan(conversation_id, plan.to_dict(), request_id)
            await self._publish_progress({
                "status": "running", "conversation_id": conversation_id,
                "task_plan": plan.to_dict(), "message": "Task plan created.",
            })

            for index, step in enumerate(plan.steps):
                if self._cancel_requested:
                    plan.status = "cancelled"
                    break
                plan.current_step = index
                step.status = "running"
                active_step = step
                await self._save_plan(conversation_id, plan.to_dict(), request_id)
                await self._publish_progress({
                    "status": "running", "conversation_id": conversation_id,
                    "task_plan": plan.to_dict(), "current_step": index,
                    "message": f"Working on step {index + 1}: {step.title}",
                })

                if step.kind == "synthesis":
                    step_prompt = self._build_synthesis_prompt(goal, plan.steps)
                else:
                    step_prompt = self._build_step_prompt(
                        goal=goal,
                        step=step,
                        index=index,
                        total=len(plan.steps),
                        prior_steps=plan.steps[:index],
                    )
                result = await self._infer(step_prompt, request_id=f"{request_id}:step:{index + 1}", conversation_id=conversation_id)
                if self._cancel_requested:
                    step.status = "cancelled"
                    plan.status = "cancelled"
                    break

                step.result = result.strip()
                step.status = "completed"
                active_step = None
                plan.current_step = index + 1
                await self._append_step_result(conversation_id, step.title, step.result, index + 1, request_id)
                await self._save_plan(conversation_id, plan.to_dict(), request_id)
                await self._bus.publish(Event(
                    event=Events.Agent.STEP,
                    source=self.SOURCE,
                    payload={"request_id": request_id, "conversation_id": conversation_id,
                             "index": index, "step": step.to_dict(), "task_plan": plan.to_dict()},
                ))

            if plan.status != "cancelled":
                plan.status = "completed"
            await self._save_plan(conversation_id, plan.to_dict(), request_id)
            await self._bus.publish(Event(
                event=Events.Agent.COMPLETE,
                source=self.SOURCE,
                payload={"request_id": request_id, "conversation_id": conversation_id,
                         "status": plan.status, "task_plan": plan.to_dict()},
            ))
        except Exception as exc:
            self._logger.exception("Agent run failed")
            if plan is not None:
                plan.status = "failed"
                if active_step is not None and active_step.status == "running":
                    active_step.status = "failed"
                if conversation_id is not None:
                    try:
                        await self._save_plan(conversation_id, plan.to_dict(), request_id)
                    except Exception:
                        self._logger.exception("Could not persist failed agent plan")
            await self._publish_error(request_id, str(exc))
        finally:
            await self._state.set(False, "agents", "active")
            self._active_agent_id = None
            self._pending_attachments = []
            self._cancel_requested = False

    @staticmethod
    def _build_step_prompt(
        goal: str,
        step: TaskStep,
        index: int,
        total: int,
        prior_steps: list[TaskStep],
    ) -> str:
        completed = [
            f"{prior.title}:\\n{prior.result}"
            for prior in prior_steps
            if prior.kind == "task" and prior.status == "completed" and prior.result
        ]
        return (
            f"ORIGINAL USER REQUEST:\\n{goal}\\n\\n"
            "PREVIOUS COMPLETED STEPS (context only; do not repeat them):\\n"
            f"{chr(10).join(completed) if completed else '(none)'}\\n\\n"
            f"CURRENT STEP ({index + 1}/{total}): {step.title}\\n"
            f"STEP INSTRUCTIONS:\\n{step.prompt}\\n\\n"
            "Execute the current step. Return its concrete deliverable, not a new plan. "
            "and not a summary of the entire task. Preserve technical details, code, assumptions, "
            "and decisions that later steps may need. Identify unknowns instead of inventing facts."
        )

    @staticmethod
    def _build_synthesis_prompt(goal: str, steps: list[TaskStep]) -> str:
        results = [
            f"## {step.title}\\n{step.result.strip()}"
            for step in steps
            if step.kind == "task" and step.status == "completed" and step.result and step.result.strip()
        ]
        return (
            "You are producing the final response of a multi-step workflow.\\n\\n"
            f"ORIGINAL USER REQUEST:\\n{goal}\\n\\n"
            "COMPLETED STEP RESULTS:\\n"
            f"{chr(10).join(results) if results else '(No completed step results were produced.)'}\\n\\n"
            "REQUIREMENTS:\\n"
            "1. Answer the original request directly, using it as the acceptance criteria.\\n"
            "2. Combine the results into one coherent response, not disconnected summaries.\\n"
            "3. Remove repetition and resolve inconsistencies only where the evidence supports it.\\n"
            "4. Preserve important code, filenames, commands, decisions, details, and caveats.\\n"
            "5. Do not invent results, tests, facts, or implementation details. State material gaps or "
            "conflicts clearly.\\n"
            "6. For implementation requests, provide usable implementation details and concise integration "
            "or test notes.\\n"
            "Return only the final user-facing answer. Do not describe the synthesis process."
        )

    async def _infer(self, prompt: str, request_id: str, conversation_id: str, isPlannning: bool = False) -> str:
        generation = self._configuration.model_section("generation")
        memory_context = ""
        try:
            memory = await self._memory_manager.load(conversation_id)
            memory_context = self._llm_manager._build_memory_context(memory)
        except Exception:
            self._logger.debug("No memory context available for agent inference.", exc_info=True)

        system_prompt = (
            """You are Aura operating in agent mode.                                                          
                    1. Follow the current step instructions precisely.
                    2. Use previous task results as context, 
                    3. Avoid repeating completed work, and return the step's result.
                    \n\nRelevant conversation memory:\n """ + memory_context
        )

        # Temperature Setting for planning
        temperature:float = generation["temperature"]
        if(isPlannning == True):     
            temperature = 0.2

        request = GenerationRequest(
            request_id=request_id,
            source=self.SOURCE,
            messages=[{"role": "system", "content": system_prompt},
                      {"role": "user", "content": prompt}],
            temperature=temperature,
            top_p=generation["top_p"],
            top_k=generation["top_k"],
            repeat_penalty=generation["repeat_penalty"],
            frequency_penalty=generation["frequency_penalty"],
            max_tokens=generation["max_tokens"],
            stop=tuple(generation["stop"]),
        )
        chunks: list[str] = []
        async with self._runtime_gate:
            generator = await asyncio.to_thread(self._runtime.generate_stream, request)
            while not self._cancel_requested:
                token = await asyncio.to_thread(next, generator, None)
                if token is None:
                    break
                chunks.append(token.token)
        return re.sub(r"<\|?channel>.*?<channel\|?>", "", "".join(chunks), flags=re.DOTALL).strip()

    async def _append_step_result(self, conversation_id: str, title: str,
                                  result: str, index: int, request_id: str) -> None:
        conversation = self._conversations.store.load(conversation_id)
        conversation.messages.append(Message(
            role=MessageRole.ASSISTANT,
            content=f"### Agent step {index}: {title}\n\n{result}",
            metadata={"agent": True, "agent_step": index, "agent_title": title},
        ))
        conversation.modified = utc_now()
        self._conversations.store.save(conversation)
        await self._conversations._publish_updated(request_id)

    async def _save_plan(self, conversation_id: str, plan: dict[str, Any], request_id: str) -> None:
        conversation = self._conversations.store.load(conversation_id)
        conversation.metadata["task_plan"] = deepcopy(plan)
        conversation.modified = utc_now()
        self._conversations.store.save(conversation)
        await self._conversations._publish_updated(request_id)

    async def _publish_progress(self, payload: dict[str, Any]) -> None:
        await self._bus.publish(Event(
            event=Events.Agent.PROGRESS,
            source=self.SOURCE,
            payload={"request_id": self._active_agent_id or "", **payload},
        ))

    async def _publish_error(self, request_id: str, message: str) -> None:
        await self._bus.publish(Event(
            event=Events.ERROR,
            source=self.SOURCE,
            payload={"request_id": request_id, "message": message, "source": self.SOURCE},
        ))
