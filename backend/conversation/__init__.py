"""
Aura 2.0
backend/conversation/__init__.py

Public API for Aura's conversation subsystem.
"""

from .conversation_models import (
    Conversation,
    Message,
    MessageRole,
    utc_now,
)

from .conversation_store import (
    ConversationStore,
)

from .conversation_manager import (
    ConversationManager,
)

__all__ = [

    # Models
    "Conversation",
    "Message",
    "MessageRole",
    "utc_now",

    # Persistence
    "ConversationStore",

    # Manager
    "ConversationManager",
]