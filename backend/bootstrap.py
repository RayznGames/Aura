"""
Aura 2.0
backend/bootstrap.py

Application bootstrap.

Responsibilities
----------------
• Construct every application subsystem
• Register shared services
• Wire MessageBus subscriptions
• Start and stop the application
• Own the backend runtime lifecycle

This module intentionally contains no business logic.
"""

from __future__ import annotations

from pathlib import Path

from backend.core import (
    ConfigurationManager,
    LoggerManager,
    MessageBus,
    ServiceRegistry,
    StateManager,
    Events,
    services,
)

from backend.conversation import (
    ConversationManager,
    ConversationStore,
)

from backend.memory import (
    MemoryManager,
    MemoryStore,
)

from backend.llm import (
    LLMManager,
    ModelRuntime,
    PromptFormatterFactory,
)

from backend.socket import (
    SocketServer,
    RequestRouter,
    EventForwarder,
)

from backend.http import HttpServer
from backend.configuration import ConfigurationService
from backend.agents import AgentManager
import asyncio


class AuraBootstrap:
    """
    Constructs and wires the Aura backend.
    """

    def __init__(self,
        configuration_directory: str | Path = "config",
        conversation_directory: str | Path = "conversation_files",
        web_directory: str | Path = "web",) -> None:

        self._configuration_directory = Path(configuration_directory)
        self._conversation_directory = Path(conversation_directory)
        self._web_directory = Path(web_directory)
        self._logger = None

        # Core
        self._configuration: ConfigurationManager | None = None
        self._bus: MessageBus | None = None
        self._state: StateManager | None = None

        # Configuration
        self._configuration_service: ConfigurationService | None = None

        # Conversation
        self._conversation_store: ConversationStore | None = None
        self._conversation_manager: ConversationManager | None = None

        #Inference Control Gate
        self._runtime_gate: asyncio.Lock | None = None

        # Memory
        self._memory_store: MemoryStore | None = None
        self._memory_manager: MemoryManager | None = None

        # LLM
        self._runtime: ModelRuntime | None = None
        self._formatter = None
        self._llm_manager: LLMManager | None = None
        self._agent_manager: AgentManager | None = None

        # Networking
        self._router: RequestRouter | None = None
        self._socket: SocketServer | None = None
        self._forwarder: EventForwarder | None = None

        # Frontend
        self._http: HttpServer | None = None

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    async def initialize(self) -> None:
        self._initialize_logging()
        self._build_core()
        self._build_conversation()
        self._build_llm_runtime()
        self._build_memory()
        self._build_llm()
        self._build_agents()
 
        self._build_configuration_service()
        self._build_network()
        self._register_services()
        self._wire_events()

        self._logger.info(
            "Aura bootstrap completed."
        )

    # ------------------------------------------------------------------

    async def start(self) -> None:
        await self._bus.start()
        await self._llm_manager.start()
        await self._socket.start()
        await self._http.start()

        self._logger.info(
            "Aura runtime started."
        )

    # ------------------------------------------------------------------

    async def stop(self) -> None:
        if self._http is not None:
            await self._http.stop()

        if self._socket is not None:
            await self._socket.stop()

        if self._llm_manager is not None:
            await self._llm_manager.stop()

        if self._bus is not None:
            await self._bus.stop()

        self._logger.info(
            "Aura runtime stopped."
        )
        LoggerManager.shutdown()

    # ------------------------------------------------------------------
    # Construction
    # ------------------------------------------------------------------

    def _initialize_logging(self) -> None:
        LoggerManager.initialize()
        self._logger = LoggerManager.get("Bootstrap")

    # ------------------------------------------------------------------

    def _build_core(self) -> None:
        self._configuration = ConfigurationManager(self._configuration_directory)
        self._bus = MessageBus()
        self._state = StateManager()
        self._runtime_gate = asyncio.Lock()

    # ------------------------------------------------------------------

    def _build_conversation(self) -> None:
        self._conversation_store = ConversationStore(self._conversation_directory)

        self._conversation_manager = ConversationManager(
            bus=self._bus,
            state=self._state,
            store=self._conversation_store,
        )

    # ------------------------------------------------------------------

    def _build_memory(self) -> None:
        assert self._runtime is not None
        assert self._runtime_gate is not None

        self._memory_store = MemoryStore(self._conversation_directory)

        self._memory_manager = MemoryManager(
            bus=self._bus,
            state=self._state,
            store=self._memory_store,
            configuration=self._configuration,
            runtime=self._runtime,
            runtime_gate=self._runtime_gate,    
            formatter=self._formatter        
        )

    # ------------------------------------------------------------------

    def _build_llm(self) -> None:
        assert self._runtime is not None
        assert self._memory_manager is not None

        self._llm_manager = LLMManager(
            message_bus=self._bus,
            state=self._state,
            conversations=self._conversation_manager,
            runtime=self._runtime,
            formatter=self._formatter,
            memory_manager=self._memory_manager,
            configuration=self._configuration,
            runtime_gate=self._runtime_gate,
        )

    def _build_llm_runtime(self) -> None:
        model_family = self._configuration.get("llm","model_family",default="gemma")
        self._runtime = ModelRuntime(configuration=self._configuration)
        self._formatter = PromptFormatterFactory.create(model_family)
    # ------------------------------------------------------------------

    def _build_agents(self) -> None:
        assert self._bus is not None
        assert self._state is not None
        assert self._conversation_manager is not None
        assert self._runtime is not None
        assert self._memory_manager is not None
        assert self._llm_manager is not None
        assert self._configuration is not None
        assert self._runtime_gate is not None

        self._agent_manager = AgentManager(
            bus=self._bus,
            state=self._state,
            conversations=self._conversation_manager,
            runtime=self._runtime,
            formatter=self._formatter,
            memory_manager=self._memory_manager,
            llm_manager=self._llm_manager,
            configuration=self._configuration,
            runtime_gate=self._runtime_gate,
        )

    # ------------------------------------------------------------------

    def _build_configuration_service(self) -> None:
        self._configuration_service = ConfigurationService(
            message_bus=self._bus,
            configuration=self._configuration,
            llm=self._llm_manager,
        )

    # ------------------------------------------------------------------

    def _build_network(self) -> None:
        self._router = RequestRouter(self._bus)

        self._socket = SocketServer(
            configuration=self._configuration,
            router=self._router,
        )

        self._forwarder = EventForwarder(
            message_bus=self._bus,
            socket_server=self._socket,
        )

        self._http = HttpServer(
            configuration=self._configuration,
            web_root=self._web_directory,
            conversation_root=self._conversation_directory,
        )

    # ------------------------------------------------------------------
    # Service Registration
    # ------------------------------------------------------------------

    def _register_services(self) -> None:
        registry: ServiceRegistry = services
        registry.clear()

        registry.register(
            "configuration",
            self._configuration,
        )
        registry.register(
            "configuration_service",
            self._configuration_service,
        )
        registry.register(
            "bus",
            self._bus,
        )
        registry.register(
            "state",
            self._state,
        )

        registry.register(
            "conversation_store",
            self._conversation_store,
        )
        registry.register(
            "conversation_manager",
            self._conversation_manager,
        )

        registry.register(
            "memory_store",
            self._memory_store,
        )
        registry.register(
            "memory_manager",
            self._memory_manager,
        )

        registry.register(
            "model_runtime",
            self._runtime,
        )
        registry.register(
            "prompt_formatter",
            self._formatter,
        )
        registry.register(
            "llm_manager",
            self._llm_manager,
        )
        registry.register(
            "agent_manager",
            self._agent_manager,
        )

        registry.register(
            "request_router",
            self._router,
        )
        registry.register(
            "socket_server",
            self._socket,
        )
        registry.register(
            "event_forwarder",
            self._forwarder,
        )
        registry.register(
            "http_server",
            self._http,
        )

    # ------------------------------------------------------------------
    # Event Wiring
    # ------------------------------------------------------------------

    async def _on_conversation_updated_for_memory(self, event) -> None:
        """Run memory stabilization only for ordinary conversation updates.

        Agent runs persist intermediate results and task-plan metadata through
        conversation.updated so the UI stays synchronized. Those updates are
        workflow internals, not normal chat turns, and must not trigger memory.
        """
        if event.source == AgentManager.SOURCE:
            return
        if self._memory_manager is not None:
            await self._memory_manager.on_conversation_updated(event)

    def _wire_events(self) -> None:

        # Configuration
        self._bus.subscribe(
            Events.Configuration.MODEL_LIST,
            self._configuration_service.on_model_list,
        )
        self._bus.subscribe(
            Events.Configuration.MODEL_GET,
            self._configuration_service.on_model_get,
        )
        self._bus.subscribe(
            Events.Configuration.MODEL_SAVE,
            self._configuration_service.on_model_save,
        )
        self._bus.subscribe(
            Events.Configuration.MODEL_CREATE,
            self._configuration_service.on_model_create,
        )
        self._bus.subscribe(
            Events.Configuration.MODEL_ACTIVATE,
            self._configuration_service.on_model_activate,
        )

        # Conversation
        self._bus.subscribe(
            Events.Conversation.CREATE,
            self._conversation_manager.on_create,
        )
        self._bus.subscribe(
            Events.Conversation.OPEN,
            self._conversation_manager.on_open,
        )
        self._bus.subscribe(
            Events.Conversation.RENAME,
            self._conversation_manager.on_rename,
        )
        self._bus.subscribe(
            Events.Conversation.DELETE,
            self._conversation_manager.on_delete,
        )
        self._bus.subscribe(
            Events.Conversation.LIST,
            self._conversation_manager.on_list,
        )

        # Chat persistence
        self._bus.subscribe(
            Events.Chat.SEND,
            self._conversation_manager.on_chat_send,
        )
        self._bus.subscribe(
            Events.Chat.COMPLETE,
            self._conversation_manager.on_chat_complete,
        )

        # Memory lifecycle
        self._bus.subscribe(
            Events.Conversation.CREATE,
            self._memory_manager.on_create,
        )
        self._bus.subscribe(
            Events.Conversation.OPEN,
            self._memory_manager.on_open,
        )
        self._bus.subscribe(
            Events.Conversation.DELETE,
            self._memory_manager.on_delete,
        )

        # Memory stabilization is driven by the authoritative
        # conversation.updated event, after conversation persistence.
        self._bus.subscribe(
            Events.Conversation.UPDATED,
            self._on_conversation_updated_for_memory,
        )

        # LLM
        self._bus.subscribe(
            Events.Chat.SEND,
            self._llm_manager.on_chat_send,
        )
        self._bus.subscribe(
            Events.Chat.CANCEL,
            self._llm_manager.on_chat_cancel,
        )

        # Agent orchestration. Agent mode deliberately uses its own event,
        # so the ordinary chat.send inference subscriber is not triggered.
        self._bus.subscribe(
            Events.Agent.START,
            self._agent_manager.on_start,
        )
        self._bus.subscribe(
            Events.Agent.CANCEL,
            self._agent_manager.on_cancel,
        )

        # Browser event forwarding
        self._forwarder.subscribe(
            Events.Conversation.UPDATED,
            Events.Chat.BEGIN,
            Events.Chat.TOKEN,
            Events.Chat.COMPLETE,
            Events.Memory.UPDATED,
            Events.Files.CREATED,
            Events.Files.UPDATED,
            Events.Files.DELETED,
            Events.Agent.START,
            Events.Agent.PROGRESS,
            Events.Agent.STEP,
            Events.Agent.COMPLETE,
            Events.Configuration.MODEL_LISTED,
            Events.Configuration.MODEL_UPDATED,
            Events.Configuration.MODEL_SAVED,
            Events.Configuration.MODEL_CREATED,
            Events.Configuration.MODEL_ACTIVATED,
            Events.ERROR,
        )

    # ------------------------------------------------------------------
    # Public Properties
    # ------------------------------------------------------------------

    @property
    def configuration(self) -> ConfigurationManager:
        return self._configuration

    @property
    def message_bus(self) -> MessageBus:
        return self._bus
    @property
    def state_manager(self) -> StateManager:
        return self._state

    @property
    def conversation_manager(self) -> ConversationManager:
        return self._conversation_manager

    @property
    def memory_manager(self) -> MemoryManager:
        return self._memory_manager

    @property
    def llm_manager(self) -> LLMManager:
        return self._llm_manager

    @property
    def model_runtime(self) -> ModelRuntime:
        return self._runtime

    @property
    def socket_server(self) -> SocketServer:
        return self._socket

    @property
    def http_server(self) -> HttpServer:
        return self._http


