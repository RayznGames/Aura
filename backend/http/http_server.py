"""
Aura 2.0
backend/http/http_server.py

Embedded HTTP server for the Aura frontend.

Responsibilities
----------------
• Serve the browser frontend
• Serve static assets
• Own the HTTP server lifecycle
• Remain independent from the WebSocket server

This module intentionally contains no application logic.
"""

from __future__ import annotations

import asyncio
import threading

from functools import partial
from http.server import (
    SimpleHTTPRequestHandler,
    ThreadingHTTPServer,
)
from urllib.parse import unquote, urlparse
from pathlib import Path

from backend.core import (
    ConfigurationManager,
    LoggerManager,
)

class AuraRequestHandler(SimpleHTTPRequestHandler):

    def __init__(self,*args,web_root: Path,conversation_root: Path,**kwargs):

        self._conversation_root = conversation_root
        super().__init__(*args,directory=str(web_root),**kwargs,)


    def translate_path(self, path: str) -> str:

        parsed = urlparse(path)
        request_path = unquote(parsed.path)
        prefix = "/attachments/"

        if request_path.startswith(prefix):

            relative = request_path[len(prefix):]
            candidate = (self._conversation_root / relative).resolve()

            if (self._conversation_root not in candidate.parents or not candidate.is_file()):
                return str(self._conversation_root / "__missing__")
            
            return str(candidate)
        
        return super().translate_path(path)

class HttpServer:
    """
    Embedded HTTP server.

    Serves the Aura frontend from the project's web directory.

    Example
    -------
        http://127.0.0.1:8000/
    """

    # ------------------------------------------------------------------
    # Construction
    # ------------------------------------------------------------------

    def __init__(self, configuration: ConfigurationManager, web_root: str | Path = "web", 
                 conversation_root: str | Path = "conversation_files") -> None:

        self._configuration = configuration
        self._web_root = Path(web_root).resolve()
        self._conversation_root = Path(conversation_root).resolve()
        self._logger = LoggerManager.get("HttpServer")
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    async def start(self) -> None:
        """
        Start the embedded HTTP server.
        """
        #The hosting IP for the server
        host = self._configuration.get(
            "http",
            "host",
            default="127.0.0.1",
        )

        #the port the server will be served from.
        port = self._configuration.get(
            "http",
            "port",
            default=8000,
        )

        #Custom handler for HTTP SimplerequestsHandler for addition pf conversation path.
        handler = partial(
            AuraRequestHandler,
            web_root=self._web_root,
            conversation_root=self._conversation_root,
        )

        # The HTTP server hosted at cinfigured Host and port. 
        self._server = ThreadingHTTPServer(
            (host, port),
            handler,
        )

        #Initialization of the serving of the hosted server trough a thread woth serve forever
        self._thread = threading.Thread(
            target=self._server.serve_forever,
            daemon=True,
            name="AuraHttpServer",
        )

        self._thread.start()


        self._logger.info(
            "HTTP server listening on http://%s:%d",
            host,
            port,
        )

        await asyncio.sleep(0)

    # ------------------------------------------------------------------

    async def stop(self) -> None:
        """
        Stop the embedded HTTP server.
        """
        if self._server is None:
            return

        self._server.shutdown()
        self._server.server_close()

        if self._thread is not None:
            self._thread.join()

        self._logger.info("HTTP server stopped.")
        self._server = None
        self._thread = None

        await asyncio.sleep(0)

    # ------------------------------------------------------------------
    # Diagnostics
    # ------------------------------------------------------------------

    @property
    def running(self) -> bool:

        return self._server is not None

    @property
    def address(self) -> str:

        host = self._configuration.get(
            "http",
            "host",
            default="127.0.0.1",
        )

        port = self._configuration.get(
            "http",
            "port",
            default=8000,
        )

        return f"http://{host}:{port}/"