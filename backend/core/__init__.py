"""
Aura 2.0
backend/core/__init__.py

Core infrastructure exports.

The core package contains the foundational infrastructure used by every
backend subsystem.

Modules
-------
events.py
message_bus.py
state_manager.py
configuration_manager.py
service_registry.py
logger.py
exceptions.py
"""

from .events import (
    PROTOCOL_VERSION,
    Event,
    EventPriority,
    Events,
    ClientPacket,
    ServerPacket,
)

from .message_bus import (
    MessageBus,
)

from .state_manager import (
    StateManager,
)

from .configuration_manager import (
    ConfigurationManager,
)

from .service_registry import (
    ServiceRegistry,
    services,
)

from .logger import (
    LoggerManager,
    logger,
)

from .exceptions import (
    AuraError,

    ConfigurationError,
    ConfigurationMissingError,
    ConfigurationValidationError,

    EventError,
    EventDispatchError,
    SubscriberError,

    ServiceRegistryError,
    ServiceAlreadyRegistered,
    ServiceNotFound,

    ConversationError,
    ConversationNotFound,
    ConversationAlreadyExists,
    InvalidConversationError,

    MemoryError,
    MemoryNotFound,
    MemoryCorrupted,

    LLMError,
    ModelNotLoaded,
    ModelLoadError,
    GenerationCancelled,
    GenerationTimeout,

    AgentError,
    AgentAlreadyRunning,
    AgentNotRunning,
    TaskPlannerError,

    FileManagerError,
    FileNotFound,
    FileAlreadyExists,
    InvalidFileType,

    AudioError,
    VoiceNotLoaded,
    PlaybackError,

    NetworkError,
    SocketClosed,
    InvalidPacket,
    ProtocolError,

    PluginError,
    PluginLoadError,
    PluginDependencyError,

    InternalError,
    UnsupportedOperation,
    StateError,
)

__all__ = [

    # Event System
    "PROTOCOL_VERSION",
    "Event",
    "EventPriority",
    "Events",
    "ClientPacket",
    "ServerPacket",

    # Core Infrastructure
    "MessageBus",
    "StateManager",
    "ConfigurationManager",

    # Dependency Injection
    "ServiceRegistry",
    "services",

    # Logging
    "LoggerManager",
    "logger",

    # Base Exception
    "AuraError",

    # Configuration
    "ConfigurationError",
    "ConfigurationMissingError",
    "ConfigurationValidationError",

    # Event Bus
    "EventError",
    "EventDispatchError",
    "SubscriberError",

    # Registry
    "ServiceRegistryError",
    "ServiceAlreadyRegistered",
    "ServiceNotFound",

    # Conversations
    "ConversationError",
    "ConversationNotFound",
    "ConversationAlreadyExists",
    "InvalidConversationError",

    # Memory
    "MemoryError",
    "MemoryNotFound",
    "MemoryCorrupted",

    # LLM
    "LLMError",
    "ModelNotLoaded",
    "ModelLoadError",
    "GenerationCancelled",
    "GenerationTimeout",

    # Agents
    "AgentError",
    "AgentAlreadyRunning",
    "AgentNotRunning",
    "TaskPlannerError",

    # Files
    "FileManagerError",
    "FileNotFound",
    "FileAlreadyExists",
    "InvalidFileType",

    # Audio
    "AudioError",
    "VoiceNotLoaded",
    "PlaybackError",

    # Networking
    "NetworkError",
    "SocketClosed",
    "InvalidPacket",
    "ProtocolError",

    # Plugins
    "PluginError",
    "PluginLoadError",
    "PluginDependencyError",

    # Internal
    "InternalError",
    "UnsupportedOperation",
    "StateError",
]