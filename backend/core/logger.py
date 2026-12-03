"""
Aura 2.0
backend/core/logger.py

Centralized logging for Aura.

Responsibilities
----------------
• Console logging
• File logging
• Rotating log files
• Standardized formatting
• Logger factory
• Shared application logger

Every subsystem should obtain loggers through LoggerManager.
"""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path


class LoggerManager:
    """
    Creates and manages application loggers.

    Example
    -------
        logger = LoggerManager.initialize()

        bus_logger = LoggerManager.get("MessageBus")
        llm_logger = LoggerManager.get("LLM")
    """

    _initialized = False

    _root_name = "Aura"

    _log_directory = Path("logs")

    _log_file = _log_directory / "aura.log"

    _formatter = logging.Formatter(
        "[%(asctime)s]"
        " [%(levelname)s]"
        " [%(name)s]"
        " %(message)s",
        "%Y-%m-%d %H:%M:%S"
    )

    @classmethod
    def initialize(
        cls,
        level: int = logging.INFO,
        max_bytes: int = 10 * 1024 * 1024,
        backup_count: int = 5,
    ) -> logging.Logger:

        if cls._initialized:
            return logging.getLogger(cls._root_name)

        cls._log_directory.mkdir(
            parents=True,
            exist_ok=True,
        )

        root = logging.getLogger(cls._root_name)

        root.setLevel(level)

        root.propagate = False

        console = logging.StreamHandler()

        console.setFormatter(cls._formatter)

        console.setLevel(level)

        file_handler = RotatingFileHandler(
            cls._log_file,
            maxBytes=max_bytes,
            backupCount=backup_count,
            encoding="utf-8",
        )

        file_handler.setFormatter(cls._formatter)

        file_handler.setLevel(level)

        root.addHandler(console)

        root.addHandler(file_handler)

        cls._initialized = True

        root.info("Aura logging initialized.")

        return root

    @classmethod
    def shutdown(cls):

        root = logging.getLogger(cls._root_name)

        handlers = root.handlers[:]

        for handler in handlers:

            handler.close()

            root.removeHandler(handler)

        cls._initialized = False

    @classmethod
    def get(cls, subsystem: str) -> logging.Logger:
        """
        Returns:

            Aura.MessageBus
            Aura.SocketServer
            Aura.MemoryManager
            Aura.LLMManager
            ...
        """

        if not cls._initialized:
            cls.initialize()

        return logging.getLogger(
            f"{cls._root_name}.{subsystem}"
        )

    @classmethod
    def set_level(cls, level: int):

        root = logging.getLogger(cls._root_name)

        root.setLevel(level)

        for handler in root.handlers:
            handler.setLevel(level)

    @classmethod
    def logfile(cls) -> Path:

        return cls._log_file


# ---------------------------------------------------------
# Convenience Global Logger
# ---------------------------------------------------------

logger = LoggerManager.get("Core")