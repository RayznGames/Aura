"""
Aura 2.0
backend/llm/__init__.py

Public API for Aura's LLM runtime subsystem.
"""

from .llm_manager import (
    LLMManager,
)

from .model_runtime import (
    ModelRuntime,
)

from .prompt_formatter import (
    PromptFormatter,
    GemmaPromptFormatter,
    PromptFormatterFactory,
)

from .generation_request import (
    GenerationRequest,
)

from .generation_response import (
    GenerationToken,
    GenerationResponse,
)

from .runtime_statistics import (
    RuntimeStatistics,
    RuntimeSnapshot,
)

__all__ = [

    # Manager
    "LLMManager",

    # Runtime
    "ModelRuntime",

    # Prompt Formatting
    "PromptFormatter",
    "GemmaPromptFormatter",
    "PromptFormatterFactory",

    # Generation Models
    "GenerationRequest",
    "GenerationToken",
    "GenerationResponse",

    # Runtime Statistics
    "RuntimeStatistics",
    "RuntimeSnapshot",

]