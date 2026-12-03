"""
Aura 2.0
main.py

Aura application entry point.

Responsibilities
----------------
• Construct AuraBootstrap
• Initialize the backend
• Start the runtime
• Keep the application alive
• Perform graceful shutdown

No application logic belongs here.

All construction and wiring is delegated to AuraBootstrap.
"""
from __future__ import annotations
import asyncio
import signal
from backend.bootstrap import AuraBootstrap

# ======================================================================
# Runtime
# ======================================================================

_shutdown_event = asyncio.Event()

def _request_shutdown() -> None:
    """
    Signal handler.
    Requests a graceful application shutdown.
    """
    _shutdown_event.set()

async def run() -> None:
    """
    Main Aura runtime.
    """
    bootstrap = AuraBootstrap()
    await bootstrap.initialize()
    await bootstrap.start()
    try:        
        # Wait indefinitely until a shutdown signal is received.        
        await _shutdown_event.wait()
    finally:
        await bootstrap.stop()


# ======================================================================
# Entry Point
# ======================================================================

async def main() -> None:
    """
    Application entry point.
    """
    loop = asyncio.get_running_loop()    
    # Register graceful shutdown handlers.    
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler( sig, _request_shutdown)
        except NotImplementedError:            
            # add_signal_handler() is not available on all
            # event loops (notably Windows Proactor).            
            signal.signal(sig, lambda *_: _request_shutdown())
    await run()

if __name__ == "__main__":
    asyncio.run(main())