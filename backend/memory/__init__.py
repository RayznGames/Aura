"""
Aura 2.0
backend/memory/__init__.py

Public API for Aura's memory subsystem.
"""

from .memory_models import (
    Memory,
    MemoryEpisode,
    MemoryMetadata,
    utc_now,
)

from .memory_store import (
    MemoryStore,
)

from .memory_manager import (
    MemoryManager,
)

__all__ = [
    # Models
    "Memory",
    "MemoryEpisode",
    "MemoryMetadata",
    "utc_now",

    # Persistence
    "MemoryStore",

    # Manager
    "MemoryManager",
]