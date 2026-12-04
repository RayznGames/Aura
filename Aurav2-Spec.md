
---

# Aura 2.0 Specification

## Local Autonomous AI Framework

### System Design Specification

Version: 1.0

---

# 1. Project Vision

Aura is a fully local AI framework designed around an event-driven architecture.

The application executes entirely on the user's machine while exposing a modern browser interface.

All AI inference, memory, conversations, autonomous agents, file management and audio remain local.

The browser exists solely as a visualization and interaction layer.

No cloud dependency exists.

---

# 2. Core Design Principles

Aura shall follow these principles:

* Offline-first
* Event-driven architecture
* Single authoritative backend
* Stateless frontend
* Modular subsystems
* Streaming-first communication
* JSON-native persistence
* Extensible plugin architecture
* Long-running autonomous execution

---

# 3. System Architecture

```
                      Browser
                HTML / CSS / Javascript
                        │
                Persistent WebSocket
                        │
                Aura Socket Server
                        │
                Internal Message Bus
                        │
        ┌─────────┬─────────┬──────────┬──────────┐──────────┐
        │         │         │          │          │          │
    Conversation  LLM      Memory     Files      Audio     Agent Manager
     Manager    Manager   Manager    Manager    Manager      │
                  │                                          │
                llama.cpp                                 Task Planner 
```

Only the Socket Server communicates externally.

Everything else communicates through the Message Bus.

---

# 4. Project Update Roadmap

## Phase 1

Browser Interface

Deliverables

* WebSocket server
* HTML interface
* CSS layout
* JavaScript client
* Live token streaming
* Markdown rendering
* Browser replaces Tkinter

---

## Phase 2

Conversation Management

Deliverables

* Conversation sidebar
* Conversation switching
* Conversation creation
* Conversation deletion
* Conversation rename
* Individual JSON storage

---

## Phase 3

Autonomous Agent Framework

Deliverables

* Task planner
* Task queue
* Sequential execution
* Internal agent state
* Agent progress reporting
* Multi-step reasoning

---

# 5. Backend Modules

Aura consists of independent managers.

```
AuraServer

SocketServer

MessageBus

ConversationManager

LLMManager

MemoryManager

ScriptExtractor

FileManager

AudioManager

AgentManager

TaskPlanner

ConfigurationManager
```

Managers never directly manipulate browser state.

Managers expose services.

Managers publish events.

---

# 6. Message Bus

The Message Bus is the internal communication backbone.

Instead of

```
ConversationManager
↓
AudioManager
↓
Browser
```

Aura becomes

```
ConversationManager
↓
Publish Event
↓
Message Bus
↓
Subscribers
↓
AudioManager
SocketServer
MemoryManager
Logger
```

Every subsystem only knows about events.

It never needs to know who receives them.

---

# 7. Event Bus Responsibilities

The Message Bus shall

* Register subscribers
* Publish events
* Dispatch events
* Preserve event order
* Support asynchronous handlers
* Prevent subsystem coupling

---

# 8. Internal Event Model

Every event contains

```json
{
    "event":"conversation.updated",
    "source":"ConversationManager",
    "timestamp":"...",
    "payload":{}
}
```

Events are immutable after publication.

---

# 9. External Communication

Aura exposes exactly one persistent WebSocket.

No REST endpoints are required.

Every browser request is an event packet.

```json
{
    "type":"",
    "request_id":"",
    "payload":{}
}
```

Every browser response is likewise an event packet.

---

# 10. External Event Types

## Chat

```
chat.send
chat.begin
chat.token
chat.complete
chat.cancel
```

---

## Conversation

```
conversation.list
conversation.open
conversation.create
conversation.rename
conversation.delete
conversation.updated
```

---

## Memory

```
memory.summary
memory.updated
```

---

## Files

```
files.list
files.created
files.updated
files.deleted
```

---

## Agent

```
agent.start
agent.progress
agent.step
agent.complete
agent.cancel
```

---

## Errors

```
error
```

---

# 11. Conversation Storage

Each conversation is stored independently. 

```
conversation_files/
    Conversation_0.json
    Conversation_1.json
    Conversation_2.json
```
(Taken the ID folder approach, for stateless retrieval + conversation memory storage)

Format

```json
{
    "id":0,
    "title":"Renderer",
    "created":"ISO8601",
    "modified":"ISO8601",
    "messages":[]
}
```

Future metadata (tags, pinned state, model used, token count) can be added without changing the overall structure.

---

# 12. Frontend

```
web/
    index.html

css/
    layout.css
    chat.css
    sidebar.css
    markdown.css
    themes.css

js/
    socket.js
    chat.js
    sidebar.js
    markdown.js
    state.js
    ui.js

assets/
```

The browser contains no business logic.

Its responsibilities are:

* Rendering
* User interaction
* Markdown
* Syntax highlighting
* Theme management
* Virtual scrolling
* Sending events

---

# 13. Streaming

LLM output streams directly to the browser.

```
User
↓
chat.send
↓
LLM begins
↓
chat.begin
↓
chat.token
↓
chat.token
↓
chat.token
↓
chat.complete
```

No buffering until completion.

---

# 14. Audio

Audio remains backend-only.

```
chat.complete
↓
audio.request
↓
Piper
↓
Playback
```

Future enhancement:
Audio streaming may begin before generation completes.

---

# 15. Script Extraction

```
chat.complete
↓
ScriptExtractor
↓
Filename Generator
↓
FileManager
↓
files.created
```

Browser automatically refreshes the file explorer.

---

# 16. Agent Framework

Agent execution consists of two distinct phases.

### Planning

```
Prompt
↓
Task Planner
↓
Task Array
```

Example

```json
[
    {
        "label":"Research",
        "prompt":"Gather information."
    },
    {
        "label":"Design",
        "prompt":"Design the architecture."
    },
    {
        "label":"Implementation",
        "prompt":"Generate implementation."
    }
]
```

### Execution

```
Task
↓
LLM
↓
Result
↓
Context Update
↓
Next Task
```

Each completed task becomes additional context.

---

# 17. Thread Model

```
Main Thread
↓
Socket Server
↓
Worker Queue
↓
LLM Thread
↓
Message Bus
↓
Browser
```

Heavy operations never block the server.

---

# 18. Future Expansion

The architecture intentionally leaves room for:

* Multiple concurrent agents
* Tool calling
* Local code execution
* RAG/document indexing
* Vision models
* Speech recognition
* Plugin SDK
* Remote client connections (optional)
* Multiple local LLMs
* Distributed agent orchestration

These additions should integrate by subscribing to existing events rather than modifying core managers.

---

# 19. Development Philosophy

Aura is designed as a local operating environment for AI rather than a single chatbot application.

The backend owns computation, state, and orchestration.

The frontend owns presentation and interaction.

Communication is event-driven, asynchronous, and streaming-first.

Every new capability should integrate by publishing and subscribing to events through the Message Bus instead of creating direct dependencies between subsystems. This minimizes coupling, improves maintainability, and enables autonomous agents, plugins, and future features to coexist without requiring architectural redesign.

---

## My assessment

As a software architecture, I'd rate this around **8.5–9/10**. It has a clean separation of concerns, scales naturally into agent workflows, and avoids common pitfalls like tightly coupling the UI to inference logic.

There are only two additions I'd recommend before implementation:

1. **A central `StateManager`** alongside the `MessageBus`. The bus transports events; the state manager owns the current application state (active conversation, loaded model, running agents, settings, etc.). The browser can reconnect and request a complete state snapshot without reconstructing it from historical events.

2. **A versioned event protocol** from the beginning. For example:

```json
{
    "version": 1,
    "type": "chat.token",
    "request_id": "...",
    "payload": {}
}
```

Including a protocol version early makes it much easier to evolve the frontend and backend independently while preserving compatibility. Those two additions would make the architecture robust enough to support substantially more functionality without another major redesign.

# Current Specification Update Roadmap Status

| Area                     | Status         |
| ------------------------ | -------------- |
| Core infrastructure      | Complete       |
| Socket transport         | Complete       |
| Browser infrastructure   | Complete       |
| Conversation persistence | Complete       |
| Bootstrap wiring         | Complete       |
| Application hosting      | Complete       |
| LLM runtime              | Complete       |
| Markdown Rendering       | Complete       |
| Token Streaming          | Complete       |
| Threaed LLM Inference    | Complete       |
| Memory                   | Complete       |
| Agent framework          | Complete       |
| File management          | Not started    |
| Audio                    | Not started    |
| Script extraction        | Not started    |

==================================================

