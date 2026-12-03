"""
Aura 2.0
backend/core/exceptions.py

Central exception hierarchy for Aura.

Every exception raised by the backend should inherit from AuraError.
This provides a single catch point for the SocketServer and prevents
implementation-specific exceptions from leaking into the frontend.
"""

from __future__ import annotations


# ======================================================================
# Base Exception
# ======================================================================

class AuraError(Exception):
    """
    Base class for every Aura exception.
    """

    default_message = "An unknown Aura error occurred."

    def __init__(self, message: str | None = None):
        self.message = message or self.default_message
        super().__init__(self.message)


# ======================================================================
# Configuration
# ======================================================================

class ConfigurationError(AuraError):
    default_message = "Invalid configuration."


class ConfigurationMissingError(ConfigurationError):
    default_message = "Configuration file not found."


class ConfigurationValidationError(ConfigurationError):
    default_message = "Configuration validation failed."


# ======================================================================
# Event Bus
# ======================================================================

class EventError(AuraError):
    default_message = "Event processing failed."


class EventDispatchError(EventError):
    default_message = "Failed to dispatch event."


class SubscriberError(EventError):
    default_message = "Subscriber execution failed."


# ======================================================================
# Service Registry
# ======================================================================

class ServiceRegistryError(AuraError):
    default_message = "Service registry error."


class ServiceAlreadyRegistered(ServiceRegistryError):
    default_message = "Service already registered."


class ServiceNotFound(ServiceRegistryError):
    default_message = "Requested service does not exist."


# ======================================================================
# Conversation
# ======================================================================

class ConversationError(AuraError):
    default_message = "Conversation error."


class ConversationNotFound(ConversationError):
    default_message = "Conversation not found."


class ConversationAlreadyExists(ConversationError):
    default_message = "Conversation already exists."


class InvalidConversationError(ConversationError):
    default_message = "Conversation data is invalid."


# ======================================================================
# Memory
# ======================================================================

class MemoryError(AuraError):
    default_message = "Memory manager error."


class MemoryNotFound(MemoryError):
    default_message = "Requested memory does not exist."


class MemoryCorrupted(MemoryError):
    default_message = "Memory database is corrupted."


# ======================================================================
# LLM
# ======================================================================

class LLMError(AuraError):
    default_message = "LLM operation failed."


class ModelNotLoaded(LLMError):
    default_message = "No model is currently loaded."


class ModelLoadError(LLMError):
    default_message = "Failed to load model."


class GenerationCancelled(LLMError):
    default_message = "Generation cancelled."


class GenerationTimeout(LLMError):
    default_message = "Generation timed out."


# ======================================================================
# Agent
# ======================================================================

class AgentError(AuraError):
    default_message = "Agent execution failed."


class AgentAlreadyRunning(AgentError):
    default_message = "Agent is already running."


class AgentNotRunning(AgentError):
    default_message = "Agent is not running."


class TaskPlannerError(AgentError):
    default_message = "Task planner failed."


# ======================================================================
# Files
# ======================================================================

class FileManagerError(AuraError):
    default_message = "File manager error."


class FileNotFound(FileManagerError):
    default_message = "Requested file not found."


class FileAlreadyExists(FileManagerError):
    default_message = "File already exists."


class InvalidFileType(FileManagerError):
    default_message = "Unsupported file type."


# ======================================================================
# Audio
# ======================================================================

class AudioError(AuraError):
    default_message = "Audio subsystem error."


class VoiceNotLoaded(AudioError):
    default_message = "Voice model not loaded."


class PlaybackError(AudioError):
    default_message = "Audio playback failed."


# ======================================================================
# Networking
# ======================================================================

class NetworkError(AuraError):
    default_message = "Network error."


class SocketClosed(NetworkError):
    default_message = "Socket connection closed."


class InvalidPacket(NetworkError):
    default_message = "Invalid network packet."


class ProtocolError(NetworkError):
    default_message = "Protocol violation."


# ======================================================================
# Plugins
# ======================================================================

class PluginError(AuraError):
    default_message = "Plugin error."


class PluginLoadError(PluginError):
    default_message = "Plugin failed to load."


class PluginDependencyError(PluginError):
    default_message = "Plugin dependency missing."


# ======================================================================
# Internal
# ======================================================================

class InternalError(AuraError):
    default_message = "Internal Aura error."


class UnsupportedOperation(InternalError):
    default_message = "Operation is not supported."


class StateError(InternalError):
    default_message = "Invalid application state."