"""Task-plan data model and validation for Aura agents."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
import json
import re
import uuid


@dataclass(slots=True)
class TaskStep:
    title: str
    prompt: str
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:10])
    result: str | None = None
    status: str = "pending"
    kind: str = "task"

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "prompt": self.prompt,
            "result": self.result,
            "status": self.status,
            "kind": self.kind,
        }


@dataclass(slots=True)
class TaskPlan:
    goal: str
    steps: list[TaskStep]
    status: str = "planned"
    current_step: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "goal": self.goal,
            "status": self.status,
            "current_step": self.current_step,
            "steps": [step.to_dict() for step in self.steps],
        }

    @classmethod
    def from_model_output(cls, output: str, goal: str) -> "TaskPlan":
        """Parse strict JSON, allowing a surrounding Markdown code fence."""
        text = output.strip()
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.IGNORECASE)
        start, end = text.find("{"), text.rfind("}")
        if start < 0 or end <= start:
            raise ValueError("Task planner output did not contain a JSON object.\n"+text)
        try:
            data = json.loads(text[start:end + 1])
        except json.JSONDecodeError as exc:
            
            raise ValueError(f"Task planner returned invalid JSON: {exc} \n Output:\n" + text) from exc

        raw_steps = data.get("steps") if isinstance(data, dict) else None
        if not isinstance(raw_steps, list) or not raw_steps:
            raise ValueError("Task plan must contain a non-empty 'steps' array.")
        if len(raw_steps) > 20:
            raise ValueError("Task plan exceeds the 20-step safety limit.")

        steps: list[TaskStep] = []
        for index, raw in enumerate(raw_steps, start=1):
            if not isinstance(raw, dict):
                raise ValueError(f"Task step {index} must be an object.")
            title = raw.get("title") or raw.get("name") or f"Step {index}"
            prompt = raw.get("prompt")
            if not isinstance(title, str) or not title.strip():
                raise ValueError(f"Task step {index} has an invalid title.")
            if not isinstance(prompt, str) or not prompt.strip():
                raise ValueError(f"Task step {index} has an invalid prompt.")
            steps.append(TaskStep(title=title.strip(), prompt=prompt.strip()))

        plan_goal = data.get("goal", goal) if isinstance(data, dict) else goal
        return cls(goal=str(plan_goal).strip() or goal, steps=steps)
