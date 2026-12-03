"""
Aura 2.0
backend/core/service_registry.py

Dependency Injection / Service Registry

The ServiceRegistry owns every application-wide singleton.

Managers register themselves once during application startup and are
retrieved by any subsystem that requires them.

This removes hard-coded imports and allows modules to remain completely
decoupled.
"""
from __future__ import annotations
from threading import RLock
from typing import Any, TypeVar

T = TypeVar("T")

class ServiceAlreadyRegistered(RuntimeError):
    """Raised when attempting to register a duplicate service."""

class ServiceNotFound(KeyError):
    """Raised when a requested service does not exist."""

class ServiceRegistry:
    """
    Global service registry.

    Example
    -------
        registry = ServiceRegistry()
        registry.register("bus", MessageBus())
        registry.register("config", ConfigurationManager())
        bus = registry.get("bus")

    Services should generally be registered once during application
    startup and then treated as singletons.
    """

    def __init__(self):
        self._services: dict[str, Any] = {}
        self._lock = RLock()
  
    # Registration   
    def register(self,
                name: str,
                service: Any,
                *,
                overwrite: bool = False) -> Any:

        with self._lock:
            if (not overwrite and name in self._services):
                raise ServiceAlreadyRegistered(f"'{name}' is already registered.")
            
            self._services[name] = service
            return service

    # Removal
    def unregister(self, name: str):
        with self._lock:
            self._services.pop(name, None)
    
    # Lookup
    def get(self, name: str) -> Any:
        try:
            return self._services[name]

        except KeyError as exc:
            raise ServiceNotFound(f"No service named '{name}' exists.") from exc

    def get_typed(self, name: str, cls: type[T]) -> T:
        service = self.get(name)

        if not isinstance(service, cls):
            raise TypeError(f"'{name}' is not of type {cls.__name__}")
        return service

    # Queries
    def exists(self, name: str) -> bool:
        return name in self._services

    def names(self):
        return tuple(self._services.keys())

    def values(self):
        return tuple(self._services.values())

    def items(self):
        return tuple(self._services.items())

    # ---------------------------------------------------------
    # Maintenance
    # ---------------------------------------------------------

    def clear(self):
        with self._lock:
            self._services.clear()

    # ---------------------------------------------------------
    # Container Interface
    # ---------------------------------------------------------

    def __getitem__(self, name: str):
        return self.get(name)

    def __contains__(self, name: str):
        return self.exists(name)

    def __len__(self):
        return len(self._services)

    def __iter__(self):
        return iter(self._services)

    # ---------------------------------------------------------
    # Diagnostics
    # ---------------------------------------------------------

    def describe(self) -> dict[str, str]:
        """
        Returns a dictionary of:

            service_name -> class_name

        Useful for diagnostics and debugging.
        """
        return {name: service.__class__.__name__
                for name, service
                in self._services.items()}


# -------------------------------------------------------------
# Global Application Registry
#
# Aura intentionally has ONE registry instance shared by the
# entire backend.
# -------------------------------------------------------------

services = ServiceRegistry()