![Aura ](thumbs/Aura_logo_Crop.png)

Aura is your local hosted Large langiage Model harness with agentic capabilities based arround the Gemma 4 Model Familiy.  
It's as well compatible with other models just with the swap of the think token based on model's required think token.

# Why?
## Fully offline (Totally private)
Its a research and knowledge based OpenSource project, it's goal is clear, detach the users from always online AI inference, and provide with valid solutions for low end hardware, focusing in privacy first and offline always, running in laptops locally and offering helpfull insight inside closed contexts, 

>By now no features to connect Aura to the internet exist but could be implemented trough narrowly scoped tool usage

The Aura harness applies the concept of noise reduction for high-reward responses in stochastic compute. wich means that no matter how long you comversation gets the models output remains accurate even when conversation context would theoretically exceeed the context limit.

## Aura Memory
Aura achieves noise reduction by using the memory subsystem a subsystem that creates conversation episodes that are then used when context becomes larger, reducing the noise form the total output into the mits and piees that matter for that conversation. (Advanced memory retrieval would be the logical next step for improving aura's performance even more.)

## Aura Agent
Aura is not just a conversation LLM it can be used as a local Agent for long horizon tasks, like documenting a large codebase, conceptually rewriting a system with steps, or simple text or code generation that requires more than just one step. 

![Aura Agent ](thumbs/Aura_Agents.png)

The Aura agent module is designed arround low end system requirements, therefore it has less context overflow when in agent mode, the flow is simple: 

1. The user provides a request in Agent mode.
2. Aura reads the request and cretes Plan to fulfill the request, ranging between 3 to 8 steps based on complexity, finally the taskplanner will recieve the Aura's generated plan, and inference on the first step will begin. 
3. Aura will go step by step appending the results in each of the taskplanner's steps.
4. FInal step. Aura recieves all the bits and pieces it has worked on prior steps, and the initial request, with this at hand, it has to generate the last response that fulfills the request.

The agent system yet does not have any code testing environment therefore it can most likely make mistakes that otherwise would be easily solved though recursive testing.

---

# Project Overview

Aura is a fully local, event-driven AI framework designed to run entirely on your machine, offering powerful agentic and conversational capabilities without any cloud dependency. It prioritizes privacy, offline operation, and modularity.

## Main Features
*   **Local & Offline First:** All inference, memory management, file operations, and processing occur locally on the user's hardware. No internet connection is required for core functionality.
*   **Agentic Workflow:** Supports long-horizon tasks by utilizing a structured planning mechanism (Task Planner) to execute multi-step reasoning autonomously.
*   **Noise Reduction Memory:** Advanced memory subsystem that condenses conversation history into meaningful "episodes" to maintain high accuracy even with very large contexts.
*   **Modular Architecture:** Built on an event-driven architecture, allowing for easy extension and integration of new tools, agents, and models (Extensible Plugin Architecture).
*   **Attachment Support** Supports image attachments.
*   **Event-Driven Communication:** Internal systems communicate asynchronously via a centralized Message Bus, ensuring loose coupling between subsystems.

## Philosophy
Aura is designed as a local operating environment for AI rather than a single chatbot application. The backend owns computation, state, and orchestration, while the frontend manages presentation and interaction. Everything communicates through an event-driven system to maximize maintainability.

# Architecture 
Aura is structured as a highly modular framework designed around an **Event-Driven Architecture**. Every _subsystem_ communicates by publishing and subscribing to _events_ via the central **Message Bus**, ensuring no tight coupling between components.

### Core Design Principles
*   Offline-first
*   Event-driven architecture
*   Single authoritative backend
*   Stateless frontend (Browser)
*   Modular subsystems
*   Streaming-first communication
*   JSON-native persistence
*   Extensible plugin architecture
*   Long-running autonomous execution


### System Flow Diagram

The system operates by decoupling the presentation layer from the heavy computational and orchestration logic.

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

# Backend Modules Breakdown

Aura consists of independent managers that expose services and publish events:

* Communication Backbone: **MessageBus** (The internal communication backbone; ensures asynchronous, decoupled messaging.)
* Core Managers:
    * **ConversationManager**: Handles all conversation state and persistence.
    * **MemoryManager**: Manages conversation episodes and context reduction.
    * **FileManager**: Manages local file system interactions.
    * **AgentManager**: Orchestrates long-horizon task execution via the Task Planner.
    * **TaskPlanner**: Responsible for breaking down complex requests into sequential, actionable steps (Planning phase).
    * **LLMManager**: Interfaces with the chosen Large Language Model runtime.

---

# Project Roadmap & Status

We follow an incremental development approach, focusing on solidifying core functionality before expanding agentic capabilities.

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

# Development & Setup
## Installation

### Ubuntu / Debian Linux / WIndows
1. Clone the repository or download and extract the ZIP:

```bash
git clone https://github.com/RayznGames/Aura.git
cd aura
Copy
```

2. Create and activate a virtual environment inside the cloned or extracted folder
```bash
python -m venv .venv
source .venv/bin/activate

```

3. Install requirements 
``` bash
pip install requirements.txt
```

Aura has been fully installed in your computer

## Running Aura

### Ubuntu
1. Run the **`Aura_run.sh`** and that will launch the Aura Backend and web server. 
> A console with a log will appear initializing the Aura Bootstrap. wait until it finishes.
2. Open your browser to access the localhosted interface: **http://127.0.0.1:8000/** (Save it on favourites)


### Windows
1. Open a console terminal, CD inside the Aura folder. Activate the virtual environment finally initialize aura by running 
```
python main.py
```
> A console with a log will appear initializing the Aura Bootstrap. wait until it finishes.
2. Open your browser to access the localhosted interface: **http://127.0.0.1:8000/** (Save it on favourites)

The application runs entirely locally via a persistent WebSocket connection managed by the SocketServer located at `http://127.0.0.1:8000/`.

## Contribution Guidelines
We welcome contributions that enhance modularity, improve performance, or expand agent capabilities. Please refer to our `Aurav2-Spec.md` for details on event modeling and subsystem integration.

This README is built upon the Aura 2.0 Specification. ```