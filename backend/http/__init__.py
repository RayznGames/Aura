"""
Aura 2.0
backend/http/__init__.py

Public API for Aura's HTTP subsystem.
"""

from .http_server import (
    HttpServer,
)

__all__ = [

    # Embedded HTTP Server
    "HttpServer",

]