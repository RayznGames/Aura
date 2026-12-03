"""
Aura 2.0
backend/core/message_bus.py

Central asynchronous Event Bus.

Every subsystem communicates exclusively through this bus.
Managers never reference one another directly.
"""

from __future__ import annotations

import asyncio
import inspect
import logging

from collections import defaultdict
from typing import Awaitable, Callable

from .events import Event

logger = logging.getLogger("Aura.MessageBus")

# Event callback signature
EventHandler = Callable[[Event], Awaitable[None] | None]

class MessageBus:
    """
    Central publish/subscribe event dispatcher.

    Features
    --------
    • Ordered event delivery
    • Async and sync subscribers
    • Fire-and-forget publishing
    • Awaitable publishing
    • Thread-safe enqueueing
    """

    def __init__(self) -> None:
        self._subscribers: dict[str, list[EventHandler]] = defaultdict(list)
        self._queue: asyncio.Queue[Event] = asyncio.Queue()
        self._running = False
        self._task: asyncio.Task | None = None

    # -------------------------------------------------------
    # Subscription API
    # -------------------------------------------------------

    def subscribe(self,  event_name: str,handler: EventHandler) -> None:
        """
        Subscribe to an event.

        Example:
            bus.subscribe(
                Events.Chat.SEND,
                conversation_manager.on_chat_send
            )
        """
        if handler not in self._subscribers[event_name]:
            self._subscribers[event_name].append(handler)

            logger.debug( "Subscribed %s -> %s",handler.__qualname__,event_name,)

    def unsubscribe( self, event_name: str,handler: EventHandler) -> None:
        if handler in self._subscribers[event_name]:
            self._subscribers[event_name].remove(handler)

    # -------------------------------------------------------
    # Publishing
    # -------------------------------------------------------

    async def publish(self, event: Event) -> None:
        """
        Queue an event for processing.
        """
        await self._queue.put(event)

    def publish_nowait(self, event: Event) -> None:
        """
        Queue an event without awaiting.

        Safe from inside async callbacks.
        """
        self._queue.put_nowait(event)

    # -------------------------------------------------------
    # Dispatcher
    # -------------------------------------------------------

    async def _dispatch(self, event: Event) -> None:
        handlers = self._subscribers.get(event.event)

        if not handlers:
            logger.debug("No subscribers for %s",event.event)
            return

        logger.debug("Dispatching %s -> %d subscribers",event.event,len(handlers))

        for handler in handlers:
            try:
                result = handler(event)
                if inspect.isawaitable(result):
                    await result

            except Exception:
                logger.exception("Subscriber failure during %s",event.event)

    # -------------------------------------------------------
    # Main Loop
    # -------------------------------------------------------

    async def _event_loop(self) -> None:
        while self._running:
            event = await self._queue.get()
            try:
                await self._dispatch(event)

            finally:
                self._queue.task_done()

    # -------------------------------------------------------
    # Lifecycle
    # -------------------------------------------------------

    async def start(self) -> None:
        if self._running:
            return

        self._running = True

        self._task = asyncio.create_task(
            self._event_loop(),
            name="AuraMessageBus",
        )

        logger.info("MessageBus started")

    async def stop(self) -> None:
        if not self._running:
            return

        self._running = False

        # Wake the queue
        await self.publish(Event(event="internal.shutdown",source="MessageBus"))

        if self._task:
            await self._task

        logger.info("MessageBus stopped")

    async def wait_until_empty(self) -> None:
        """
        Wait until every queued event
        has been processed.
        """
        await self._queue.join()

    # -------------------------------------------------------
    # Diagnostics
    # -------------------------------------------------------

    @property
    def queue_size(self) -> int:
        return self._queue.qsize()

    def subscriber_count(self, event_name: str) -> int:
        return len(self._subscribers.get(event_name, []))

    def clear(self) -> None:
        """
        Remove every subscription.
        Intended for testing.
        """
        self._subscribers.clear()