# TaskMesh — Complete Owner's Manual (`PROJECT_BOOKLET.md`)

> **About this booklet:** Written as a standalone Principal Architect's guide to the entire `C:\Malenia\TASK_MESH` repository so you can understand 100% of what exists, why each piece is here, how data moves through it, and where the vibecoded cracks are — **without opening a single source file**.
>
> **Audit scope:** Every code file in the repository was read in full:
> - **66** Python files under `taskmesh/`
> - **47** active TypeScript/TSX files under `frontend/apps/` and `frontend/shared/` (+ configs, HTML, CSS)
> - **33** abandoned legacy TypeScript/TSX files under `frontend/src/` (+ CSS/assets)
> - **2** dead legacy vanilla JS/CSS dashboard files (`taskmesh/orchestrator/static/js/app.js`, `style.css`) + **35** orphaned Vite build artifacts across both `static/assets/` folders
> - **24** test files (**89** test functions total) under `tests/`
> - **5** benchmark scripts + JSON run artifacts under `benchmarks/`
> - **5** helper scripts under `scripts/`
> - **4** root Python scripts (`build.py`, `run_beta_task.py`, `run_visual_check.py`, `submit_beta_binary.py`) + root data/docs/PPTX clutter
> - **52** documentation files under `docs/` (51 Markdown + 1 PDF)
> - Live `taskmesh.db` SQLite schema & row counts inspected directly (`806,912` bytes)

---

## Table of Contents

- [Chapter 1: The Big Picture](#chapter-1-the-big-picture)
  - [What This Project Does](#what-this-project-does)
  - [Feature Inventory (What Actually Works vs. Partial vs. Broken)](#feature-inventory-what-actually-works-vs-partial-vs-broken)
  - [Tech Stack & Why It's Here](#tech-stack--why-its-here)
- [Chapter 2: Architecture & How Everything Connects](#chapter-2-architecture--how-everything-connects)
  - [High-Level System Diagram](#high-level-system-diagram)
  - [End-to-End User & Data Flows](#end-to-end-user--data-flows)
    - [Flow 1: Submitting & Running a Binary Image Inference Task (YOLO + Color Analysis)](#flow-1-submitting--running-a-binary-image-inference-task-yolo--color-analysis)
    - [Flow 2: Node Registration, Heartbeat/Telemetry & Crash Failover](#flow-2-node-registration-heartbeattelemetry--crash-failover)
    - [Flow 3: Login, RBAC & Live Dashboard WebSocket](#flow-3-login-rbac--live-dashboard-websocket)
    - [Flow 4: Generic JSON Task Lifecycle, Retries, Checkpoints & DLQ](#flow-4-generic-json-task-lifecycle-retries-checkpoints--dlq)
    - [Flow 5: Primary-to-Standby Orchestrator Failover](#flow-5-primary-to-standby-orchestrator-failover)
    - [Flow 6: Local Worker Agent Console Control Flow](#flow-6-local-worker-agent-console-control-flow)
  - [Core Mechanics](#core-mechanics)
- [Chapter 3: Complete File-by-File & Program Breakdown](#chapter-3-complete-file-by-file--program-breakdown)
  - [3.1 Root Files & Unrelated Seminar Clutter](#31-root-files--unrelated-seminar-clutter)
  - [3.2 Backend Core, Protocol & Transport (`taskmesh/`)](#32-backend-core-protocol--transport-taskmesh)
  - [3.3 Backend Security, Persistence & Reliability (`taskmesh/`)](#33-backend-security-persistence--reliability-taskmesh)
  - [3.4 Backend Orchestrator, Scheduling & Intelligence (`taskmesh/`)](#34-backend-orchestrator-scheduling--intelligence-taskmesh)
  - [3.5 Backend Cluster, Discovery, Queue & CLI (`taskmesh/`)](#35-backend-cluster-discovery-queue--cli-taskmesh)
  - [3.6 Backend Node Agent, Console & Handlers (`taskmesh/`)](#36-backend-node-agent-console--handlers-taskmesh)
  - [3.7 Active Frontend Monorepo (`frontend/apps/` & `frontend/shared/`)](#37-active-frontend-monorepo-frontendapps--frontendshared)
  - [3.8 Static Build Output & Legacy Vanilla JS UI (`taskmesh/*/static/`)](#38-static-build-output--legacy-vanilla-js-ui-taskmeshstatic)
  - [3.9 Legacy Abandoned Frontend (`frontend/src/` & Root Vite Files)](#39-legacy-abandoned-frontend-frontendsrc--root-vite-files)
  - [3.10 Benchmarks (`benchmarks/`)](#310-benchmarks-benchmarks)
  - [3.11 Utility Scripts (`scripts/`)](#311-utility-scripts-scripts)
  - [3.12 Test Suite (`tests/`)](#312-test-suite-tests)
  - [3.13 Documentation Archive (`docs/`)](#313-documentation-archive-docs)
- [Chapter 4: Data Models, Database & APIs](#chapter-4-data-models-database--apis)
  - [Database Schema & Live Contents (`taskmesh.db`)](#database-schema--live-contents-taskmeshdb)
  - [In-Memory State Stores (Volatile on Restart)](#in-memory-state-stores-volatile-on-restart)
  - [Core Enums & Pydantic Models](#core-enums--pydantic-models)
  - [Wire Protocols (JSON Envelope, `TMCH` Binary Frame, UDP Discovery)](#wire-protocols-json-envelope-tmch-binary-frame-udp-discovery)
  - [Orchestrator REST & WebSocket API Reference (55 Endpoints)](#orchestrator-rest--websocket-api-reference-55-endpoints)
  - [Worker Agent Console API Reference (17 Endpoints)](#worker-agent-console-api-reference-17-endpoints)
  - [CLI Commands Reference](#cli-commands-reference)
- [Chapter 5: Configuration, Secrets & Operations](#chapter-5-configuration-secrets--operations)
  - [Complete Environment Variable Reference](#complete-environment-variable-reference)
  - [How to Run Locally, Test, Build & Deploy](#how-to-run-locally-test-build--deploy)
- [Chapter 6: The "Vibecode Audit" (What to Watch Out For)](#chapter-6-the-vibecode-audit-what-to-watch-out-for)
  - [Dead Code, Duplicates & Leftovers](#dead-code-duplicates--leftovers)
  - [Fragile, Buggy, Dishonest & Security-Critical Areas](#fragile-buggy-dishonest--security-critical-areas)
  - [Recommended First Fixes (Top 5)](#recommended-first-fixes-top-5)

---

# Chapter 1: The Big Picture

## What This Project Does

**TaskMesh** (`v0.2.0`) is a lightweight distributed task runner and adaptive scheduler built in Python (FastAPI + WebSockets + SQLite) with two separate React 19 web dashboards.

Think of it like a **small pizza kitchen with one head dispatcher and several cooks**:
- The **Orchestrator** (`taskmesh-server`, default port `8000`) is the head dispatcher. Clients submit jobs ("orders") to it via HTTP API, a CLI (`taskmeshctl`), or the Orchestrator Web UI.
- **Worker Node Agents** (`taskmesh-node`) are the cooks. Each runs on a machine (either the same laptop or another laptop on the same Wi-Fi/LAN), opens a persistent WebSocket back to the Orchestrator, announces what hardware and AI models it has, and executes tasks assigned to it.
- Each worker can also serve its own **Worker Agent Console** (e.g., ports `8081`, `8082`) — a separate local React web app locked strictly to that single worker's identity.
- Its showcase workload is **real computer vision**: you upload a JPEG/PNG image, the Orchestrator chunks the raw bytes using a custom 48-byte binary header (`TMCH`), ships it over WebSocket to a worker, and the worker runs **YOLOv8n object detection + OpenCV CIELAB K-means dominant color extraction**, draws bounding boxes + a color palette bar onto the image, uploads the annotated JPEG back to the Orchestrator, and displays side-by-side results in the UI.
- On top of basic dispatch, the project layers an **Adaptive Scheduler** that tries to combine six academic-sounding techniques: **EWMA** performance tracking, **Deficit Round Robin (DRR)** fairness, **Contract-Net-style** weighted bidding, **Multiplicative Weight Update (MWU)** weight tuning, **tabular Q-learning** slot selection, and a **wireless local-vs-remote latency estimator**.

**Brutal honesty upfront:** The *plumbing* (multi-process WebSocket dispatch, SQLite task storage, binary chunking, real YOLOv8n + color analysis, worker console, RBAC backend, standby snapshot/promote) genuinely works. However, several of the headline "intelligent" and "security" features are **silently broken, mathematically misleading, or papered over with hardcoded fallbacks** — most notably:
1. A single `model_copy()` bug in `NodeRegistry` throws away every node's completion count, failure count, and EWMA performance update in real time.
2. A missing `import datetime` in `agent.py` silently makes node RTT always `0.0` (which `hardware.py` disguises as `2.5 ms`).
3. Both active frontend auth files silently auto-login as `admin` / `admin123` on load and on logout.
4. When YOLO fails, `ai_inference.py` fabricates a fake `"car"` bounding box with `0.942` / `0.885` confidence.
5. Eight of the fourteen Orchestrator UI pages rely on **Tailwind CSS**, which is **not installed**.
6. An entire unrelated college seminar PowerPoint project (`build.py`, `prompt_spec.txt`, `.pptx`, `.pdf`, `slides_png/`) is dumped in the repository root.

---

## Feature Inventory (What Actually Works vs. Partial vs. Broken)

| Feature | Status | Honest Reality |
|---|---|---|
| **Multi-process Orchestrator + Worker Nodes over WebSocket** | ✅ Working | Nodes register, heartbeat, send telemetry, receive JSON assignments, return results. (Has a reconnect race if a node flaps quickly.) |
| **SQLite task persistence & restart recovery** | ⚠️ Partial | `PENDING` and `RUNNING` tasks survive restart (capped at 500 each). `RETRYING`, `SCHEDULED` (including recurring), idempotency keys, checkpoints, and DLQ are **in-memory only** and lost on restart. |
| **Priority queue & task lifecycle** | ✅ Working | Max-priority min-heap with FIFO tie-breaking. Submit, cancel, retry, progress, timeout all work. (Bug: cancelled tasks can be resurrected by `_delayed_tasks_loop` or retry requeue.) |
| **Custom `TMCH` binary image transfer & chunking** | ✅ Working | 48-byte header + 64KB chunks + SHA-256 verification. (Bug: no chunk-level auth, `ChunkAssembler` lacks locking/duplicate handling, UTF-8 truncation risk on IDs > 36 bytes.) |
| **Real YOLOv8n + CIELAB K-means color inference** | ⚠️ Partial | Works for real when `ultralytics`, `torch`, `opencv-python` and `yolov8n.pt` are present. **Dishonest fallback:** fabricates fake `"car"` detections (`0.942`/`0.885`) if YOLO fails. Has path traversal -> `.pt` pickle RCE via `model`/`node_id` payload fields. |
| **Built-in generic tasks (`log`, `sleep`, `echo`, `cpu_test`, `matrix_multiply`, `benchmark`)** | ✅ Working | All run in `WorkerPool`. No upper bounds on `duration`/`iterations`/`steps`, and sync handlers cannot be killed mid-thread on cancel/timeout. |
| **Baseline schedulers (`round_robin`, `least_loaded`, `highest_bid`)** | ✅ Working | All selectable via CLI, API, or UI. (`least_loaded` gives missing-telemetry nodes an optimistic load of `50.0`.) |
| **Adaptive scheduler (EWMA + DRR + Bidding + MWU + RL + Wireless)** | ⚠️ Partial / Broken | Runs and picks nodes, **but**: `EWMA` updates and `total_completed`/`total_failed` are discarded by `model_copy()`; `QLearningScheduler` always passes `next_state=None` (it's a stateless bandit, `gamma` unused); `calculate_node_bid` is centralized (not Contract-Net) and exceeds `[0, 1]`; wireless override bypasses DRR and corrupts RL credit assignment; upload Mbps measures local WS buffer writes, not Wi-Fi; benchmarks show turning off RL & MWU is **44% faster** with identical allocation. |
| **Retries, exponential backoff & Dead Letter Queue (DLQ)** | ⚠️ Partial | Retry and DLQ work in memory. Docstring claims full jitter but implements equal jitter; `2**(attempt-1)` can `OverflowError`; DLQ vanishes on restart; `recover()` leaves stale `progress`/`result`/`checkpoint`. |
| **Checkpointing** | ⚠️ Partial | Messages flow from worker -> orchestrator and attach on recovery. Stored in memory only (lost on restart), no ordering guard, and none of the built-in handlers emit checkpoints. |
| **Idempotency keys** | ⚠️ Partial | Deduplicates sequential submits in memory. Lost on restart, unbounded RAM growth, and has an async TOCTOU race for concurrent duplicate requests. |
| **Primary-to-Standby Orchestrator HA failover** | ⚠️ Partial | Standby polls `/v1/standby/snapshot` and promotes after 3 failures. Mutates internal dicts without locks, doesn't cancel old replication loop, loses `RETRYING`/`SCHEDULED` tasks, and UI falsely shows `"ACTIVE PRIMARY"` when status fetch fails. |
| **UDP LAN node discovery (port `37020`)** | ⚠️ Partial | Node advertises, `taskmeshctl discover` listens. Orchestrator doesn't use it; announcement bytes are frozen at startup (stale RAM/status/timestamp); one malformed packet aborts `DiscoveryClient`. |
| **Authentication, RBAC & Audit logging** | ⚠️ Partial / Flawed | Backend PBKDF2 + SQLite sessions + RBAC + audit log work. **Major holes:** `TASKMESH_TOKEN_SECRET` is dead code (tokens aren't signed); `update_user` doesn't revoke sessions on role/scope change; `join_token` grants full `SUPER_ADMIN` with plain `==`; frontend **auto-logins as `admin`/`admin123`**; frontend uses **colon** permission strings (`tasks:submit`) while backend uses **dot** strings (`tasks.submit`), breaking all non-admin roles. |
| **HMAC-SHA256 message signing & replay protection** | ⚠️ Partial | Off by default (`secure_mode=False`). Pipe-delimited serialization lacks escaping; `_seen_message_ids` leaks memory forever; `REGISTER_ACK`, `drain`, `resume`, and binary frames are unsigned. |
| **Orchestrator React Dashboard (`apps/orchestrator`)** | ⚠️ Partial / Buggy | 14 pages build and serve. **Broken:** 8 pages rely on missing Tailwind CSS; `ClusterNodes` crashes on **Maint** button (`api.setNodeMaintenance` doesn't exist); auto-login breaks Sign Out; `SubmitTaskModal` ignores `timeoutSeconds`; `WorkloadResults`/`TaskDetailsDrawer` invent fake fallback strings (`'1 Car'`, `'3000 × 3000 px'`, `'810 × 1080'`); `LogsEvents` opens a duplicate WS and `/v1/system/logs` is always empty. |
| **Worker Agent Console (`apps/worker` + `console_server.py`)** | ⚠️ Partial / Buggy | 7 pages bound to one worker. **Broken:** `WorkerHeader`/`WorkerOverview` hardcode `ONLINE` badge; `/api/worker/logs` returns **oldest** logs (`logs[:limit]`); pause & maintenance flags aren't checked by `agent.py`; concurrency resize doesn't resize thread pool; 4 imported `@shared/types` don't exist; hardcoded `testserver`/`testclient` security bypasses remain in production code. |
| **`taskmeshctl` CLI** | ⚠️ Partial / Buggy | Commands work when using env vars or default token. **Bug:** `--token` flag is parsed and **completely ignored**! HTTP errors exit with code `0`. |
| **Dynamic runtime config (`PATCH /v1/system/config`)** | ❌ Broken | Updates `self.config` in memory only and **never propagates** `ewma_alpha`, `mwu_eta`, or `rl_epsilon` to the running scheduler/learners. |
| **System Logs view (`/v1/system/logs`)** | ❌ Broken | `DashboardEventHub.log()` is **never called anywhere** in `taskmesh/`. Backend always returns `[]`. |
| **Distributed benchmarks (`benchmark_distributed.py`, `experiment_runner.py`)** | ❌ Broken / Misleading | Post-hardening, they send no `Authorization` header (fail with 401). Saved results ran identical hardware on localhost, hit the `0.05 ms` latency fallback on 100% of trials, and hardcoded `failures: 0`. |
| **Legacy `frontend/src/` & `static/js/app.js`** | 💀 Dead | Completely unused duplicates left behind after refactors. |
| **Root `build.py` + `prompt_spec.txt` + PPTX/PDF/slides** | 💀 Unrelated | A separate classroom seminar slide deck generator dumped in the repo root. |

---

## Tech Stack & Why It's Here

| Technology / Library | Where Used | Exact Role in TaskMesh |
|---|---|---|
| **Python >= 3.11** (tested on 3.14.3) | Entire backend, CLI, scripts, tests | Core runtime for Orchestrator, Node Agents, scheduling math, and tooling. |
| **FastAPI >= 0.110.0** | `orchestrator/server.py`, `node/console_server.py` | HTTP REST API framework, WebSocket endpoints, CORS middleware, static SPA serving. |
| **Uvicorn >= 0.28.0** | `orchestrator/main.py`, `node/console_server.py` | ASGI server running both FastAPI apps. |
| **Pydantic >= 2.6.0** | `core/models.py`, `core/config.py`, `protocol/messages.py`, APIs | Request/response validation, domain models, config loading, JSON serialization. |
| **websockets >= 12.0** | `node/agent.py` (client), `cluster/registry.py` (type hint only) | Persistent bidirectional WS channel between worker nodes and orchestrator. |
| **httpx >= 0.27.0** | `cli/main.py`, `orchestrator/runtime.py`, tests, benchmarks | HTTP client for `taskmeshctl`, standby snapshot polling, and async ASGI test calls. |
| **psutil >= 5.9.0** | `node/hardware.py`, `benchmarks/experiment_runner.py` | Reads host CPU cores, frequency, CPU%, RAM total/available/used%. |
| **numpy >= 1.26.0** | `handlers/ai_inference.py`, `benchmarks/` | Image pixel arrays, CIELAB conversion, synthetic tensor allocation, benchmark stats. |
| **PyTorch >= 2.0.0** *(optional `[ai]`)* | `node/hardware.py`, `node/model_provisioner.py` | Detects CUDA GPU availability, VRAM, and underpins Ultralytics YOLO inference. |
| **Ultralytics >= 8.0.0** *(optional `[ai]`)* | `node/model_provisioner.py`, `handlers/ai_inference.py` | Loads and runs `yolov8n.pt` (COCO 80-class object detection). |
| **OpenCV (`opencv-python`) >= 4.8.0** *(optional `[ai]`)* | `orchestrator/server.py`, `handlers/ai_inference.py`, `scripts/manual_wifi_test.py` | Validates uploaded images, decodes/encodes JPEGs, runs CIELAB K-means color clustering, draws boxes/palettes, Canny fallback. |
| **SQLite 3** (stdlib `sqlite3`) | `persistence/repositories.py`, `security/auth.py`, `security/audit.py` | File-backed relational store (`taskmesh.db`) for tasks, users, sessions, and audit logs. |
| **pytest >= 8.0.0 / pytest-asyncio >= 0.23.0** *(optional `[test]`)* | `tests/` | Automated test suite (89 test functions, `asyncio_mode = "auto"`). |
| **React 19.3.1 / React DOM 19.3.1** | `frontend/apps/*`, `frontend/shared/` | UI framework for both the Orchestrator Control Center and Worker Agent Console SPAs. |
| **Vite 8.3.5 + `@vitejs/plugin-react`** | `frontend/apps/*/vite.config.ts` | Dev servers (ports `5173`/`5174`), API/WS proxies, and production bundling into `taskmesh/*/static/`. |
| **TypeScript ~7.0.2** | `frontend/` | Typing for frontend code (note: `tsconfig.app.json` only checks dead `src/`, NOT `apps/` or `shared/`!). |
| **lucide-react** | `frontend/apps/*`, `frontend/shared/` | Icon library across both dashboards. |
| **oxlint** | `frontend/.oxlintrc.json` | Fast linter for React/TS/OXC rules. |
| **Playwright** *(not in `pyproject.toml`)* | `run_visual_check.py`, `scripts/capture_*.py`, `scripts/generate_dossier_pdf.py` | Browser automation for screenshots and HTML-to-PDF rendering (hardcoded to local Chrome/Edge). |
| **python-pptx / lxml** *(not in `pyproject.toml`)* | `build.py` | Unrelated seminar slide deck generator. |
| **Google Fonts CDN & KaTeX CDN** | `frontend/apps/*/index.html`, `scripts/generate_dossier_pdf.py` | External fonts (`Plus Jakarta Sans`, `JetBrains Mono`) and math rendering (break gracefully / fail offline). |

---

# Chapter 2: Architecture & How Everything Connects

## High-Level System Diagram

TaskMesh uses a **hub-and-spoke control plane** with an **optional passive standby** and **independent per-worker consoles**:

```mermaid
flowchart TB
    subgraph Clients["Clients & Operators"]
        UserBrowser1["Browser: Orchestrator UI<br/>(:8000 built or :5173 Vite dev)"]
        UserBrowser2["Browser: Worker Console UI<br/>(:8081/:8082 built or :5174 Vite dev)"]
        CLI["taskmeshctl CLI<br/>(taskmesh/cli/main.py)"]
        Scripts["One-off Scripts / Benchmarks"]
    end

    subgraph Primary["Primary Orchestrator Process (port 8000)"]
        OrchAPI["FastAPI Server<br/>(orchestrator/server.py)<br/>55 HTTP/WS endpoints"]
        Runtime["OrchestratorRuntime<br/>(orchestrator/runtime.py)"]
        EventHub["DashboardEventHub<br/>(in-memory WS fan-out)"]
        PQ["PriorityQueue<br/>(in-memory heap)"]
        Registry["NodeRegistry<br/>(in-memory profiles + sockets)"]
        Sched["Scheduler<br/>(Adaptive / RR / LeastLoaded / HighestBid)"]
        NetEst["NetworkEstimator<br/>(in-memory EWMA RTT/Mbps)"]
        MemStores["Volatile In-Memory Stores<br/>• IdempotencyStore<br/>• CheckpointManager<br/>• DLQManager<br/>• _delayed_tasks / _decisions"]
        PayStore["BinaryPayloadStore<br/>(RAM + .taskmesh/artifacts/*.bin)"]
        Sec["SecurityManager (HMAC)<br/>AuthManager (PBKDF2+Sessions)<br/>AuditLogger"]
        DB[("SQLite: taskmesh.db<br/>• tasks<br/>• users<br/>• user_sessions<br/>• audit_logs")]
    end

    subgraph Standby["Optional Standby Orchestrator (e.g. port 8001)"]
        StandbyRT["OrchestratorRuntime<br/>(standby_mode=True)<br/>polls snapshot every 5s"]
    end

    subgraph Worker["Worker Node Process (taskmesh-node)"]
        Agent["NodeAgent<br/>(node/agent.py)"]
        Pool["WorkerPool<br/>(Semaphore + ThreadPoolExecutor)"]
        Handlers["Handlers<br/>• builtin.py (6 tasks)<br/>• ai_inference.py (YOLO + CIELAB)"]
        Prov["ModelProvisioner<br/>(~/.taskmesh/models/yolov8n.pt)"]
        ChunkAsm["ChunkAssembler<br/>(48-byte TMCH reassembly)"]
        HW["hardware.py<br/>(psutil + torch.cuda)"]
        Disco["NodeDiscoveryAdvertiser<br/>(UDP :37020)"]
        Console["Worker Console Server<br/>(node/console_server.py)<br/>17 HTTP endpoints, e.g. :8081"]
        WorkerArt["In-Memory _artifacts<br/>& _task_history (100)<br/>& _logs_buffer (200)"]
    end

    UserBrowser1 -->|"HTTP REST /v1/*<br/>WS /v1/ws/dashboard"| OrchAPI
    CLI -->|"HTTP REST /v1/*"| OrchAPI
    CLI -.->|"UDP broadcast :37020"| Disco
    Scripts -->|"HTTP REST /v1/*"| OrchAPI
    UserBrowser2 -->|"HTTP REST /api/worker/*"| Console

    OrchAPI --> Runtime
    Runtime --> EventHub
    Runtime --> PQ
    Runtime --> Registry
    Runtime --> Sched
    Sched --> NetEst
    Runtime --> NetEst
    Runtime --> MemStores
    Runtime --> PayStore
    Runtime --> Sec
    Sec --> DB
    Runtime --> DB

    StandbyRT -->|"GET /v1/standby/snapshot<br/>(Bearer join_token)"| OrchAPI

    Agent <-->|"WS /v1/ws/nodes<br/>JSON ProtocolMessage + TMCH binary frames"| OrchAPI
    Agent -->|"POST /v1/tasks/{id}/artifacts/annotated-image<br/>(X-Node-Token over HTTP)"| OrchAPI
    Agent --> Pool
    Pool --> Handlers
    Handlers --> Prov
    Agent --> ChunkAsm
    Agent --> HW
    Agent --> Disco
    Agent --> WorkerArt
    Console --> Agent
    Console --> WorkerArt
```

---

## End-to-End User & Data Flows

### Flow 1: Submitting & Running a Binary Image Inference Task (YOLO + Color Analysis)

```mermaid
sequenceDiagram
    actor User
    participant UI as Orchestrator UI<br/>(SubmitTaskModal / WorkloadResults)
    participant API as server.py<br/>(/v1/tasks/binary)
    participant RT as OrchestratorRuntime<br/>(runtime.py)
    participant PS as BinaryPayloadStore<br/>(RAM + .taskmesh/artifacts)
    participant DB as SQLite (tasks)
    participant Agent as NodeAgent<br/>(agent.py)
    participant Pool as WorkerPool + ai_inference.py

    User->>UI: Pick JPEG/PNG, model=yolov8n, conf, palette_size
    UI->>API: POST /v1/tasks/binary (FormData + Bearer token)
    API->>API: Validate size <= 25MB & cv2.imdecode (16–8192px)
    API->>RT: submit_task(TaskCreate, binary_data)
    RT->>PS: add_payload(task_id, bytes) [writes 2 keys to RAM & disk]
    RT->>DB: save(Task status=PENDING)
    RT->>RT: PriorityQueue.enqueue(task)
    RT-->>API: 201 Created (Task)
    API-->>UI: Task JSON (broadcasts task.submitted on dashboard WS)

    loop _dispatch_loop
        RT->>RT: dequeue() -> scheduler.select_node(task, ONLINE nodes)
        RT->>RT: task.next_attempt(node_id, lease_s) -> status=RUNNING
        RT->>DB: save(Task)
        RT->>Agent: WS TEXT: TASK_ASSIGNMENT (signed if secure_mode)
        RT->>Agent: WS BINARY: TMCH 48-byte header + 64KB chunks
        RT->>RT: Time local send loop -> update upload_mbps_ewma (flawed!)
    end

    Agent->>Agent: _listen_loop parses TMCH frames -> ChunkAssembler -> SHA-256 check
    Agent->>Agent: _process_assignment waits on _payload_events[task_id] (<=25s)
    Agent->>Pool: execute_assignment(binary_payload) in ThreadPoolExecutor
    Pool->>Pool: ModelProvisioner loads yolov8n.pt (or Canny fake "car" fallback!)
    Pool->>Pool: YOLOv8n detect -> CIELAB K-means palette -> draw annotated JPEG
    Pool-->>Agent: TaskResult (with _annotated_image_bytes popped)
    Agent->>API: POST /v1/tasks/{id}/artifacts/annotated-image (X-Node-Token)
    API->>PS: add_artifact(art_out_id, bytes) [writes 3 keys to RAM & disk]
    Agent->>API: WS TEXT: TASK_COMPLETED (TaskResult JSON)
    API->>RT: _process_task_completed (validates attempt_id)
    RT->>DB: save(Task status=COMPLETED)
    RT->>RT: Update node stats & EWMA (BUG: lost via model_copy()!)
    RT-->>UI: WS broadcast task.completed
    User->>UI: Open WorkloadResults / TaskDetailsDrawer
    UI->>API: GET /v1/tasks/{id}/input-image & /annotated-image (Bearer)
    API->>PS: Return raw JPEG bytes
    API-->>UI: Side-by-side images + palette + boxes
```

### Flow 2: Node Registration, Heartbeat/Telemetry & Crash Failover

```mermaid
sequenceDiagram
    participant Agent as NodeAgent (agent.py)
    participant WS as server.py (/v1/ws/nodes)
    participant Reg as NodeRegistry (registry.py)
    participant RT as OrchestratorRuntime (runtime.py)
    participant DB as SQLite (tasks)

    Agent->>WS: Connect ws://host:8000/v1/ws/nodes
    Agent->>WS: REGISTER_NODE (node_id, join_token, capabilities)
    WS->>WS: Validate HMAC (if secure_mode) & token == join_token
    WS->>Reg: register(NodeProfile, ws) -> compute_base_score()
    WS-->>Agent: REGISTER_ACK (accepted=True, UNSIGNED!)

    par Heartbeat & Telemetry Loops
        Agent->>WS: HEARTBEAT (every 3s) + PING (when seq % 3 == 0)
        WS->>RT: handle_node_message()
        RT->>Reg: update_heartbeat(node_id)
        RT->>RT: "RTT" = now - msg.timestamp (clock skew, NOT RTT!)
        WS-->>Agent: PONG (orig_timestamp)
        Note over Agent: BUG: datetime not imported!<br/>NameError silently swallowed -> rtt_ms_ewma stays 0.0!
    and
        Agent->>WS: TELEMETRY (every 5s; gpu_p hardcoded 10.0%)
        WS->>RT: update_telemetry() + overwrite upload/download EWMA
    end

    Note over Agent,WS: Scenario A: Clean/unclean WS drop
    WS->>Reg: mark_offline(node_id) [RACE: ignores newer socket!]
    WS->>RT: _recover_tasks_for_failed_node(node_id)
    RT->>DB: find_by_assigned_node(node_id) -> status=RUNNING
    RT->>RT: Attach latest_checkpoint, reset PENDING, save & re-enqueue

    Note over Agent,RT: Scenario B: Silent hang (no WS close)
    loop _health_monitor_loop (every 3s)
        RT->>Reg: Check elapsed > node_timeout_seconds (9s)
        RT->>Reg: mark_offline(node_id)
        RT->>RT: _recover_tasks_for_failed_node(node_id)
    end
```

### Flow 3: Login, RBAC & Live Dashboard WebSocket

```mermaid
sequenceDiagram
    actor User
    participant FE as Orchestrator React App<br/>(AuthContext.tsx / App.tsx)
    participant API as server.py
    participant Auth as AuthManager (auth.py)
    participant DB as SQLite (users, user_sessions)
    participant Hub as DashboardEventHub

    User->>FE: Opens http://localhost:8000 (no token)
    Note over FE: VIBECODE BUG: AuthContext.tsx & App.tsx<br/>automatically POST /v1/auth/login with admin/admin123!
    FE->>API: POST /v1/auth/login {username, password}
    API->>Auth: authenticate() -> PBKDF2-HMAC-SHA256 (100k iter)
    Auth->>DB: SELECT user, INSERT SHA-256(token) into user_sessions
    Auth-->>API: Unsigned random hex token (24h expiry)
    API-->>FE: {user, token, permissions}
    FE->>FE: Store token in localStorage['taskmesh_token']
    FE->>API: WS /v1/ws/dashboard?token=<token> (query string!)
    API->>Auth: validate_token() -> checks RAM cache then DB
    API->>API: require cluster.view
    API->>Hub: register(ws)
    Hub-->>FE: initial_sync (ClusterHealthResponse)
    loop Every 3 seconds (in addition to WS!)
        FE->>API: GET health, nodes, tasks, decisions, dlq
    end
    Note over User,FE: If user clicks "Sign Out":<br/>localStorage clears -> App.tsx immediately auto-logins as admin again!
    Note over FE,API: If user is non-admin (e.g. operator):<br/>FE checks can('tasks:submit') (colons) while BE grants 'tasks.submit' (dots)!
```

### Flow 4: Generic JSON Task Lifecycle, Retries, Checkpoints & DLQ
1. Client sends `POST /v1/tasks` with `TaskCreate` (`task_type`, `payload`, `priority`, optional `idempotency_key`, `scheduled_at`, `repeat_every_seconds`, `retry_policy`).
2. `OrchestratorRuntime.submit_task()` checks `IdempotencyStore` (RAM only), creates `Task`, saves to SQLite `tasks`.
   - If `scheduled_at` is in the future → status `SCHEDULED`, appended to `_delayed_tasks` list; `_delayed_tasks_loop` wakes every `0.5s` and moves due tasks to `PENDING` + queue.
   - Otherwise → status `PENDING`, pushed into `PriorityQueue`.
3. `_dispatch_loop` dequeues, selects an eligible node, calls `task.next_attempt(node_id, lease_seconds)` (generates `attempt_id = "{task_id}-A{n}"`), saves, sends `TASK_ASSIGNMENT` over WS.
4. Worker runs handler in `WorkerPool` (`Semaphore` + `ThreadPoolExecutor`), optionally emits `TASK_PROGRESS` / `TASK_CHECKPOINT` (no built-in handler actually emits them), and sends `TASK_COMPLETED` or `TASK_FAILED`.
5. On `TASK_COMPLETED`: Orchestrator verifies non-terminal status & matching `attempt_id`, marks `COMPLETED`, saves, broadcasts `task.completed`. If `repeat_every_seconds > 0`, spawns a new `SCHEDULED` copy (dropping capability/metadata fields!).
6. On `TASK_FAILED`: `evaluate_retry()` checks `task.retry_count + 1 <= max_attempts`.
   - If retrying: sets `RETRYING`, computes exponential backoff with equal jitter, spawns an untracked `asyncio.create_task(delayed_requeue(...))` (which can resurrect cancelled tasks!).
   - If exhausted: calls `DLQManager.add()` (in-memory only), sets status `DLQ`, saves, broadcasts `task.failed`.
7. If an operator recovers a DLQ task (`POST /v1/dlq/{id}/recover`), `DLQManager.recover()` resets `status=PENDING`, `retry_count=0`, saves, and re-enqueues (leaving stale `progress`/`result`/`checkpoint`).

### Flow 5: Primary-to-Standby Orchestrator Failover
1. Standby starts with `--standby --primary-url http://<primary>:8000` (so `standby_mode=True`).
2. Only `_standby_replication_loop` runs. Every `snapshot_interval_seconds` (default `5.0s`), it calls `GET {primary_url}/v1/standby/snapshot` with `Authorization: Bearer {join_token}`.
3. Primary serializes up to 5,000 tasks, all nodes, checkpoints, MWU weights, Q-table, and DRR deficits into JSON.
4. Standby overwrites its SQLite tasks, `registry._nodes`, checkpoints, and scheduler learning dicts (without locks!).
5. After **3 consecutive HTTP failures**, standby calls `promote_to_primary()`: flips `standby_mode=False`, reloads up to 500 `RUNNING` + 500 `PENDING` tasks from SQLite, and starts the 4 primary loops (leaving the old replication task uncancelled).
6. Connected workers notice primary WS death and cycle their connection loop to `standby_url`.

### Flow 6: Local Worker Agent Console Control Flow
1. `NodeAgent.start()` spawns `start_console_server(self, port=console_port)` inside the same asyncio event loop (when `--console-port` is set).
2. Browser opens `http://127.0.0.1:8081/`. It loads the built `taskmesh/node/static/index.html`.
3. `App.tsx` polls `GET /api/worker/identity` every 3s. Because the browser connects from `127.0.0.1`, `console_server.py` returns the ephemeral `console_token` in plain JSON.
4. For read views (`overview`, `hardware`, `tasks`, `pool`, `network`, `logs`), the UI calls unauthenticated `GET /api/worker/*` routes reading directly from `agent.*` memory.
5. For mutations (`drain`, `resume`, `maintenance`, `concurrency`, `pause_assignments`), `workerClient.ts` attaches `X-Worker-Token: <console_token>`, passes Host/Origin + global 30/min rate limit checks, and mutates `agent` fields directly (without notifying the orchestrator, and without `agent.py` checking `_paused_assignments` or `MAINTENANCE`!).

---

## Core Mechanics

| Concern | Where It Lives | How It Actually Works |
|---|---|---|
| **Application State** | Split across SQLite + 10+ Python RAM structures + browser `localStorage` | Durable in `taskmesh.db`: `tasks`, `users`, `user_sessions`, `audit_logs`. Volatile in Orchestrator RAM: `NodeRegistry`, `PriorityQueue`, `IdempotencyStore`, `CheckpointManager`, `DLQManager`, `NetworkEstimator`, `_delayed_tasks`, `_decisions`, `_running_attempts`, scheduler learning state (`mwu.weights`, `q_table`, `drr._deficits`), `DashboardEventHub` history. Disk-persisted artifacts (also cached in RAM with zero eviction): `.taskmesh/artifacts/*.bin`. Volatile in Worker RAM: `_task_history` (100), `_logs_buffer` (200), `_artifacts` (unbounded), `_binary_payloads`. Browser: `localStorage['taskmesh_token']`. |
| **Authentication & Permissions** | `security/auth.py` + `orchestrator/server.py` + `security/hmac_auth.py` + `node/console_server.py` + `apps/orchestrator/src/auth/AuthContext.tsx` | Three separate auth mechanisms: (1) **Dashboard/API Users**: PBKDF2-HMAC-SHA256 (100k iter) -> unsigned 48-char random hex token stored SHA-256 hashed in SQLite `user_sessions` (24h expiry) + dot-notation RBAC (4 roles). (2) **Cluster Service / Node Join**: shared static `join_token` (default `"default-mesh-secret"`); grants full `SUPER_ADMIN` on HTTP/dashboard WS! Optional HMAC-SHA256 signing on WS JSON messages (`secure_mode=False` default). (3) **Worker Console**: ephemeral `console_token` per process handed out to loopback clients on `GET /api/worker/identity`; mutations require `X-Worker-Token` / `Bearer`. |
| **Error Handling** | `core/errors.py`, `orchestrator/server.py`, `orchestrator/runtime.py`, `node/agent.py`, `shared/components/ErrorBoundary.tsx` | Domain exceptions (`TaskMeshError` subclasses) map selectively to HTTP 400/404/409. **Pervasive bad pattern:** broad `except Exception: pass` or silent logging in `agent.py`, `hardware.py`, `payload_store.py`, `audit.py`, `ai_inference.py`, and frontend `.catch(() => [])`, hiding crashes like missing `import datetime` and failed disk writes. Frontend uses `alert()` in 7+ components and sets `actionError` without rendering it in `TaskQueue.tsx`. React wraps roots in `ErrorBoundary.tsx`. |
| **Background Jobs / Loops** | `orchestrator/runtime.py`, `node/agent.py`, `discovery/broadcast.py`, `frontend/` | **Orchestrator primary (4 tasks):** `_dispatch_loop` (0.5s poll), `_health_monitor_loop` (every `heartbeat_interval_seconds`), `_lease_checker_loop` (hardcoded 5.0s), `_delayed_tasks_loop` (0.5s). **Orchestrator standby (1 task):** `_standby_replication_loop` (`snapshot_interval_seconds`). **Ad-hoc fire-and-forget:** retry `delayed_requeue()` tasks (untracked). **Node Agent:** `_heartbeat_loop`, `_telemetry_loop`, `_listen_loop`, per-task `_process_assignment`, optional `NodeDiscoveryAdvertiser._listener_loop`, optional embedded `uvicorn` console server. **Frontend:** multiple overlapping `setInterval` pollers (3s–5s) running simultaneously alongside WebSocket updates. |

---

# Chapter 3: Complete File-by-File & Program Breakdown

Every meaningful file in the repository is documented below with its **Why It Exists**, **What It Does**, and **Connections** (callers & dependencies).

## 3.1 Root Files & Unrelated Seminar Clutter

| File Path | Lines / Size | Why It Exists | What It Does | Connections |
|---|---|---|---|---|
| `pyproject.toml` | 49 lines | Python package metadata, dependencies, CLI entrypoints, pytest config. | Declares `taskmesh v0.2.0`, core deps (`fastapi`, `uvicorn`, `pydantic`, `websockets`, `httpx`, `psutil`, `numpy`), optional `[ai]` (`torch`, `ultralytics`, `opencv-python`) and `[test]` (`pytest`, `pytest-asyncio`), 5 console scripts (`taskmesh`, `taskmesh-server`, `taskmesh-node`, `taskmesh-cluster`, `taskmeshctl`), and `asyncio_mode = "auto"`. | Read by `pip install` / `setuptools` / `pytest`. Omits `playwright`, `python-pptx`, `lxml` used by helper scripts. |
| `.gitignore` | 12 lines | Keeps secrets, local DBs, caches, and weights out of git. | Ignores `.env`, `*.db`, `coverage.out`, `bin/`, `__pycache__/`, `*.pyc`, `*.egg-info/`, `.pytest_cache/`, `taskmesh-data.json`, `.taskmesh/`, `*.pt`. | Notice it does **not** ignore `beta_*_result.json`, `slides_png/`, `*.pptx`, or orphaned `static/assets/`. |
| `README.md` | 402 lines | Main repo landing page & quickstart. | Architecture diagram, feature table, LAN/Wi-Fi guide, React 19 UI overview, CLI examples, benchmark tables, test output. **Stale/misleading:** claims `79` tests across `22` files (actual: `89` across `24`); states `30s` HMAC timestamp skew (code uses `60s`, dossier PDF says `60s`); hypes distributed benchmark without disclosing identical localhost hardware or `0.05 ms` fallback latencies. | Standalone documentation. |
| `CHANGELOG.md` | 8 lines | Release history placeholder. | Only an `## Unreleased` stub with 5 generic bullet points (CI workflow, Makefile, etc. — none of which exist in the repo!). | Standalone doc stub. |
| `run_beta_task.py` | 67 lines | One-off demo script submitting a base64 JSON `image_inference` task to `worker-beta`. | Hardcodes `admin`/`admin123` login against `http://127.0.0.1:8000`, drains `worker-alpha`, resumes `worker-beta`, encodes `input_image.jpg` as base64 in JSON (`POST /v1/tasks`), polls 25×2s, restores `worker-alpha`, writes `beta_task_result.json`. **Bug:** reads `t.get('assigned_node')` instead of `assigned_node_id` (prints `None`). | Calls `POST /v1/auth/login`, `/v1/nodes/*/drain|resume`, `/v1/tasks`. Reads `input_image.jpg`, writes `beta_task_result.json`. |
| `submit_beta_binary.py` | 50 lines | One-off demo script submitting a binary multipart `image_inference` task to `worker-beta`. | Same hardcoded `admin`/`admin123` + drain/resume dance, uploads `input_image.jpg` via `POST /v1/tasks/binary` (`requests`), polls 30×2s (correctly reads `assigned_node_id`), writes `beta_real_task_result.json`. | Calls Orchestrator HTTP API. Uses `requests` (not even in `pyproject.toml`). |
| `run_visual_check.py` | 299 lines | Automated Playwright visual QA harness for the two-app split. | Launches orchestrator (`:8000`) + 3 nodes (`node-alpha:8081`, `node-beta:8082`, `node-edge-gamma:8083`), submits 5 tasks (no auth header on `/v1/tasks` — fails post-hardening!), opens Chrome to verify no mode-switcher or worker dropdown exists, logs in as `admin`/`admin123`, screenshots 13 orchestrator views + 7 alpha views + 2 beta views, cleans up processes. **Hardcodes** `OUTPUT_DIR = C:\Users\ASUS\.gemini\antigravity\brain\29993f87-...\visual_check` and `CHROME_PATH`. | Spawns `taskmesh.orchestrator.main`, `taskmesh.node.main`; uses `playwright.sync_api`. |
| `build.py` | 1,608 lines | **UNRELATED** seminar presentation generator (NOT a TaskMesh build script!). | Uses `python-pptx` + `lxml` to programmatically generate a 30-slide light-theme academic talk (*"Adaptive Distributed AI Inference in Heterogeneous Edge Networks"* covering papers ASET, Flocky, and DATOR) saved to `c:\Malenia\TASK_MESH\Adaptive_Distributed_AI_Inference_Seminar.pptx`. | Reads nothing in `taskmesh/`. Driven by `prompt_spec.txt`. |
| `prompt_spec.txt` | 68 lines | **UNRELATED** stray AI prompt artifact. | Saved `<USER_REQUEST>` from `2026-10-07` instructing an assistant to rebuild the classroom PPTX using `build.py` and `check.py` (14pt minimum font, Calibri, fixed palette). | Zero connection to TaskMesh. |
| `Adaptive_Distributed_AI_Inference_Seminar.pptx` | 98.7 KB | Output of `build.py`. | 30-slide PowerPoint deck on ASET, Flocky, and DATOR. | Generated by `build.py`. |
| `Adaptive_Distributed_AI_Inference_Seminar.pdf` | 778.9 KB | PDF export of seminar PPTX. | Static PDF of the 30 slides. | Exported from `.pptx`. |
| `slides_png/Slide1.PNG` – `Slide30.PNG` | 30 PNGs | QA renders of the seminar deck. | Rendered slide images from `prompt_spec.txt`'s visual QA loop. | Unrelated to TaskMesh. |
| `input_image.jpg` | 134.2 KB | Sample image for CV demos. | Bus photo used by `run_beta_task.py` and `submit_beta_binary.py`. | Read by demo scripts. |
| `yolov8n.pt` | 6.40 MB | Local YOLOv8 nano weights (gitignored via `*.pt`). | Pretrained COCO 80-class detection model (`6,549,796` bytes). | Copied/loaded by `ModelProvisioner` if present in CWD. |
| `taskmesh.db` | 788 KB | Live local SQLite DB (gitignored via `*.db`). | Contains 4 tables with live leftovers: `tasks` (14), `audit_logs` (148), `users` (2), `user_sessions` (279). | Read/written by `SQLiteTaskRepository`, `AuthManager`, `AuditLogger`. |
| `beta_task_result.json` | 180.9 KB | Saved output from `run_beta_task.py`. | Task `task_708d1f92b353` on `worker-beta` (`2026-11-02`). 183,228 chars are inline base64 image data; `binary_meta: null`; fell back to `numpy-cpu` with empty detections & colors. | Artifact from demo script. |
| `beta_real_task_result.json` | 10.8 KB | Saved output from `submit_beta_binary.py`. | Task `task_de9b7d8fdde0` on `worker-beta` (`2026-11-02`). Real TMCH binary transfer (`137,419` B, 3 chunks) + real YOLOv8n (`8.4.33`) CPU inference (`6,002.82 ms`, 6 detections, 8 colors). **Leaks local path** `C:\Users\ASUS\.taskmesh\worker-beta\models\yolov8n.pt`. | Referenced by `scripts/capture_multi_worker_screenshots.py`. |
| `.taskmesh/artifacts/*.bin` | 81 files / 44.07 MB | Disk artifact store (gitignored). | Stored binary inputs, outputs, and annotated JPEGs saved with 2x–3x duplicate keys (`task_*`, `art_in_*`, `art_out_*`, `annotated_*`). | Managed by `BinaryPayloadStore`. |

---

## 3.2 Backend Core, Protocol & Transport (`taskmesh/`)

### Package Root & `taskmesh/core/`

- **`taskmesh/__init__.py` (3 lines)**
  - **Why:** Marks `taskmesh` as a Python package and holds package version.
  - **What:** Declares `__version__ = "0.2.0"`.
  - **Connections:** No imports. Referenced across tooling.

- **`taskmesh/core/__init__.py` (55 lines)**
  - **Why:** Barrel re-export for core domain symbols.
  - **What:** Exports 25 symbols in `__all__` (`MessageType`, `NodeStatus`, `SchedulerMode`, `TaskStatus`, all 9 errors, core models, `utc_now`, `OrchestratorConfig`, `NodeConfig`). Omits `OffloadPolicy` and `BinaryPayloadMeta`.
  - **Connections:** Imports `core.{enums,errors,models,config}`.

- **`taskmesh/core/config.py` (71 lines)**
  - **Why:** Centralized Pydantic settings loaded from `TASKMESH_*` env vars for Orchestrator and Node Agent.
  - **What:** `OrchestratorConfig` (24 fields: network bind, `join_token="default-mesh-secret"`, `db_url`, timers, `scheduler_mode`, EWMA/MWU/RL hyperparams, standby settings, `secure_mode=False`, payload/chunk sizes, UDP discovery, `enable_local_execution=True`) and `NodeConfig` (19 fields: `node_id=f"node-{os.getpid()}"`, `orchestrator_url`, `standby_url`, `join_token`, `secure_mode`, `worker_concurrency=4`, intervals, `tags`, `model_cache_dir`, payload/chunk sizes, discovery, `is_local`, `lan_ip`/`lan_port`, `console_host`/`console_port`).
  - **Connections:** Imports `core.enums.SchedulerMode`, `pydantic`. Consumed by `orchestrator/{main,runtime,server}`, `node/{main,agent,console_server}`, `cli`, tests, benchmarks. **Issues:** Hardcoded `"default-mesh-secret"`, unguarded `int()`/`float()`/`SchedulerMode()` env casts, zero numeric bounds, PID-based `node_id` collision risk.

- **`taskmesh/core/enums.py` (75 lines)**
  - **Why:** Shared string-backed enums for task/node states, scheduler modes, offload policies, and WS message types.
  - **What:** `TaskStatus` (8 values + `is_terminal()`), `NodeStatus` (5 values), `SchedulerMode` (4 values), `OffloadPolicy` (3 values: `LOCAL_ONLY`, `WIRELESS_ALLOWED`, `REMOTE_ALLOWED`), `MessageType` (23 values from `REGISTER_NODE` to `ERROR`).
  - **Connections:** Stdlib `enum.Enum`. Imported almost everywhere in `taskmesh/`.

- **`taskmesh/core/errors.py` (53 lines)**
  - **Why:** Typed domain exception hierarchy.
  - **What:** `TaskMeshError` base + `TaskNotFoundError`, `NodeNotFoundError`, `IneligibleNodeError`, `DuplicateTaskError`, `LeaseExpiredError`, `InvalidStateTransitionError`, `AuthenticationError`, `ProtocolVersionError`.
  - **Connections:** No imports. Raised by `runtime.py`, `scheduler/*`, `server.py`.

- **`taskmesh/core/models.py` (224 lines)**
  - **Why:** Pydantic v2 schemas for tasks, leases, checkpoints, results, binary metadata, and worker nodes.
  - **What:** `utc_now()`, `BinaryPayloadMeta`, `RetryPolicy`, `TaskLease` (with `is_expired()`), `CheckpointData`, `TaskResult`, `TaskCreate`, `Task` (with `next_attempt(node_id, lease_duration_seconds)`), `NodeCapabilities`, `NodeTelemetry`, `NodeProfile` (with `@property effective_score -> max(0.01, base_score * performance_multiplier)`).
  - **Connections:** Imports `core.enums`, `pydantic`. Used across the entire backend. **Issues:** Unused `field_validator` import; 48-bit truncated UUIDs; `next_attempt()` ignores terminal status; missing bounds on `repeat_every_seconds`, `required_memory_mb`, percentages, `Task.timeout_seconds`.

### `taskmesh/protocol/`

- **`taskmesh/protocol/__init__.py` (47 lines)**
  - **Why:** Barrel re-export for protocol envelope and payload models.
  - **What:** Exports `PROTOCOL_VERSION`, `ProtocolMessage`, and 18 payload classes (omits `BasePayload`, `utc_now`).
  - **Connections:** Imports `protocol.{messages,version}`.

- **`taskmesh/protocol/version.py` (3 lines)**
  - **Why:** Single constant for wire protocol versioning.
  - **What:** `PROTOCOL_VERSION = "v1"`.
  - **Connections:** Imported by `protocol/messages.py`.

- **`taskmesh/protocol/messages.py` (160 lines)**
  - **Why:** Typed JSON envelope and payload schemas for Orchestrator <-> Worker WebSocket messages.
  - **What:** Duplicates `utc_now()`. Defines `BasePayload`, 18 payload models (`RegisterNodePayload` through `ErrorPayload`), and `ProtocolMessage` (`protocol_version`, `message_id`, `message_type`, `node_id`, `timestamp`, `sequence_number`, `signature`, untyped `payload: Dict[str, Any]`).
  - **Connections:** Imports `core.{enums,models}`, `protocol.version`. Used by `orchestrator/{runtime,server}`, `node/agent`, `security/hmac_auth`. **Issues:** Unused `List`/`TaskStatus` imports; missing payload classes for `NODE_RESUME`, `PING`, `PONG`, `DISCOVERY_BEACON`, `BINARY_PAYLOAD_CHUNK`; `TaskAssignmentPayload` omits `binary_meta`, `offload_policy`, `supports_checkpoint`, `required_capabilities`; sends raw `join_token` in `RegisterNodePayload`.

### `taskmesh/transport/`

- **`taskmesh/transport/__init__.py` (17 lines)**
  - **Why:** Barrel re-export for binary chunking helpers.
  - **What:** Exports 5 functions from `binary_protocol.py`. Omits everything from `payload_store.py`.
  - **Connections:** Imports `transport.binary_protocol`.

- **`taskmesh/transport/binary_protocol.py` (69 lines)**
  - **Why:** Packs/unpacks the 48-byte `TMCH` binary chunk frame and verifies SHA-256 checksums.
  - **What:** Constants `HEADER_MAGIC = b"TMCH"`, `HEADER_FORMAT = ">4s36sII"`, `HEADER_SIZE = 48`. Functions: `compute_payload_sha256`, `verify_payload_checksum` (constant-time `hmac.compare_digest`), `create_binary_chunk_frame`, `parse_binary_chunk_frame`, `split_into_chunks`.
  - **Connections:** Stdlib `hashlib`, `hmac`, `struct`. Used by `payload_store.py`, `runtime.py`, `agent.py`, tests. **Issues:** UTF-8 slice `[:36]` can split multi-byte characters; `.replace("sha256:", "")` strips all occurrences not just prefix; no `chunk_index < total_chunks` validation; no per-chunk MAC.

- **`taskmesh/transport/payload_store.py` (227 lines)**
  - **Why:** Persists/caches binary inputs and output artifacts, and reassembles incoming binary chunks.
  - **What:** Exceptions `PayloadSizeLimitExceededError`, `PayloadChecksumMismatchError`. `BinaryPayloadStore` saves blobs in RAM and `.taskmesh/artifacts/*.bin` (**duplicating inputs 2× and outputs 3×!**) and reloads all `*.bin` files on init. `ChunkAssembler` tracks expected metadata, buffers chunks, reassembles, and validates SHA-256.
  - **Connections:** Imports `core.models.BinaryPayloadMeta`, `transport.binary_protocol`. Used by `orchestrator/{runtime,server}`, `node/agent`. **Issues:** Unbounded RAM/disk leak; `remove_payload()` never deletes disk files or secondary keys; synchronous disk I/O inside `async def` outside lock; `_load_disk_artifacts()` ignores size limit and never restores `_meta`; filename sanitizer allows key collisions; `ChunkAssembler` has zero locking, breaks on duplicate chunk index, can `KeyError` on out-of-range index, and has no TTL eviction (DoS).

---

## 3.3 Backend Security, Persistence & Reliability (`taskmesh/`)

### `taskmesh/security/`

- **`taskmesh/security/__init__.py` (39 lines)**
  - **Why:** Barrel re-export for security package.
  - **What:** Exports 14 symbols from `auth`, `audit`, `hmac_auth` (omits `serialize_for_signature`).

- **`taskmesh/security/audit.py` (160 lines)**
  - **Why:** Durable SQLite + in-memory ring-buffer audit trail for logins, RBAC denials, task/node/config mutations.
  - **What:** `AuditEvent` model and `AuditLogger(db_path="taskmesh.db", max_memory_records=1000)` with `log()`, `_sanitize()`, `query()`. Creates `audit_logs` table + 3 indexes. Redacts dict keys containing `password`, `token`, `secret`, `join_token`, `hash`, `salt`, `signature`.
  - **Connections:** Imports `core.models.utc_now`, `sqlite3`. Used by `orchestrator/{runtime,server}`. **Issues:** `with sqlite3.connect(...)` leaks file descriptors; `:memory:` creates blank DB per call; no WAL mode; `_sanitize()` skips dicts nested inside lists/tuples and misses `api_key`/`authorization`/`cookie`; memory fallback in `query()` ignores all filters; silently swallows persistence errors while returning `AuditEvent`.

- **`taskmesh/security/auth.py` (555 lines)**
  - **Why:** User accounts, PBKDF2 password hashing, SQLite-backed session tokens, and RBAC permission checking.
  - **What:** `UserRole` (4 roles), `PERMISSIONS_MAP` (`SUPER_ADMIN` 23 perms [missing `system.view`, masked by bypass], `ORCHESTRATOR_OPERATOR` 20 perms, `WORKER_OPERATOR` 6 perms, `VIEWER` 10 perms), `User`/`UserCreate`/`UserUpdate`/`TokenPayload`, `hash_password`/`verify_password` (PBKDF2-HMAC-SHA256, 100k iter), `AuthManager` creating `users` + `user_sessions` tables, bootstrapping `admin` (reads `TASKMESH_ADMIN_PASSWORD` or writes random secret to `.admin_bootstrap_secret`), optionally creating demo `operator`/`viewer` accounts if `TASKMESH_DEMO_ACCOUNTS=true`.
  - **Connections:** Imports `core.models.utc_now`, `sqlite3`. Used by `orchestrator/{runtime,server}`. **Issues:** `TASKMESH_TOKEN_SECRET` / `self.token_secret` is **dead code** (tokens are unsigned random hex!); `update_user()` fails to revoke sessions when `role`/`node_scope` changes; RAM `_active_sessions` bypasses DB revocation from other processes and leaks expired tokens; secret file fallback uses plain `open()` without `0o600`; hardcoded demo passwords `operator123`/`viewer123`; no password policy; user-enumeration timing difference.

- **`taskmesh/security/hmac_auth.py` (94 lines)**
  - **Why:** HMAC-SHA256 message signing, timestamp freshness (`max_skew_seconds=60.0`), and replay protection for WS `ProtocolMessage`.
  - **What:** `serialize_for_signature()` joins fields with unescaped `"|"`, `compute_hmac_signature()`, `verify_hmac_signature()`, `SecurityManager` (`sign`, `validate_incoming`).
  - **Connections:** Imports `protocol.messages.ProtocolMessage`. Used by `orchestrator/runtime.py`, `node/agent.py`. **Issues:** Unescaped `"|"` delimiter ambiguity; `None` and `0` sequence numbers collide; unbounded `_seen_message_ids` memory leak; node restart resets seq to `0` and gets locked out; accepts timestamps 60s in the future; `secure_mode=False` default bypasses everything.

### `taskmesh/persistence/`

- **`taskmesh/persistence/__init__.py` (13 lines)**
  - **Why:** Barrel re-export for task repository classes.
  - **What:** Exports `TaskRepository`, `MemoryTaskRepository`, `SQLiteTaskRepository`.

- **`taskmesh/persistence/repositories.py` (198 lines)**
  - **Why:** Swappable persistence layer for `Task` records.
  - **What:** `TaskRepository` Protocol, `MemoryTaskRepository` (deep-copy dict under `asyncio.Lock`), `SQLiteTaskRepository` (creates `tasks` table with JSON blob `data_json` + 2 indexes).
  - **Connections:** Imports `core.{enums,models}`, `sqlite3`. Used by `orchestrator/{runtime,server}`, tests. **Issues:** Unused `timezone`/`Any`/`TaskLease`; `find_expired_leases()` hard-caps `limit=1000` (silently misses expired leases!); `with sqlite3.connect(...)` leaks descriptors; no WAL mode or `busy_timeout`; synchronous SQLite inside `async def` holding lock; inconsistent list ordering vs `MemoryTaskRepository`.

### `taskmesh/idempotency/`, `taskmesh/checkpoint/`, `taskmesh/dlq/`, `taskmesh/retry/`

- **`taskmesh/idempotency/__init__.py` (5 lines)** — Re-exports `IdempotencyStore`.
- **`taskmesh/idempotency/store.py` (32 lines)**
  - **Why:** Maps client `idempotency_key` -> `task_id` to prevent duplicate task creation.
  - **What:** In-memory dict guarded by `asyncio.Lock` (`get`, `set_if_absent`, `remove`, `clear`).
  - **Connections:** Used by `orchestrator/runtime.py`. **Issues:** Lost on restart; unbounded memory leak (no TTL); claims thread-safe but only coroutine-safe.

- **`taskmesh/checkpoint/__init__.py` (5 lines)** — Re-exports `CheckpointManager`.
- **`taskmesh/checkpoint/manager.py` (33 lines)**
  - **Why:** Stores latest `CheckpointData` per task for recovery after worker failure.
  - **What:** In-memory dict guarded by `asyncio.Lock` (`save_checkpoint`, `get_latest_checkpoint`, `attach_checkpoint`, `clear_checkpoint`).
  - **Connections:** Used by `orchestrator/runtime.py`. **Issues:** Lost on restart; blindly overwrites newer checkpoints with older ones; no deep copy; unbounded memory.

- **`taskmesh/dlq/__init__.py` (5 lines)** — Re-exports `DLQItem`, `DLQManager`.
- **`taskmesh/dlq/manager.py` (63 lines)**
  - **Why:** Holds tasks that exhausted retry attempts so operators can inspect, recover, or purge them.
  - **What:** `DLQItem` model + `DLQManager` (`add`, `list_items`, `get_item`, `recover`, `purge`) in memory under `asyncio.Lock`.
  - **Connections:** Used by `orchestrator/{runtime,server}`. **Issues:** Lost on restart; `recover()` leaves stale `progress`/`result`/`current_attempt_id`/`latest_checkpoint`; `add()` doesn't clear `active_lease` or bump `updated_at`; unused `timezone`.

- **`taskmesh/retry/__init__.py` (5 lines)** — Re-exports `RetryDecision`, `compute_backoff`, `evaluate_retry`.
- **`taskmesh/retry/runner.py` (52 lines)**
  - **Why:** Decides whether a failed task retries or enters DLQ, and calculates backoff delay.
  - **What:** `RetryDecision`, `compute_backoff(policy, attempt)`, `evaluate_retry(task, error_message)`.
  - **Connections:** Imports `core.models.{RetryPolicy,Task}`. Used by `orchestrator/runtime.py`. **Issues:** Unused `Tuple`; docstring claims **full jitter** `[0, delay]` but code implements **equal jitter** `[0.5*delay, delay]`; `2**(attempt-1)` runs before clamping (can `OverflowError`); `max_attempts` actually grants `max_attempts + 1` total executions.

---

## 3.4 Backend Orchestrator, Scheduling & Intelligence (`taskmesh/`)

### `taskmesh/orchestrator/`

- **`taskmesh/orchestrator/__init__.py` (6 lines)** — Re-exports `OrchestratorRuntime`.
- **`taskmesh/orchestrator/events.py` (147 lines)**
  - **Why:** Real-time WebSocket fan-out hub and ring buffers for dashboard events and system logs.
  - **What:** `DashboardEvent`, `SystemLogEntry`, `DashboardEventHub` (`_sockets`, `_event_history` maxlen 500, `_log_history` maxlen 1000, `register`/`unregister`/`broadcast`/`log`/`get_recent_events`/`get_recent_logs`).
  - **Connections:** Used by `orchestrator/{runtime,server}`. **Issues:** **`log()` has zero callers anywhere in `taskmesh/`** (`/v1/system/logs` is always empty!); `_last_heartbeat_broadcast` is unused dead code; `broadcast()` holds `_lock` while awaiting each socket serially (one slow client stalls everyone); no RBAC/scope filtering on broadcasted outputs.

- **`taskmesh/orchestrator/main.py` (82 lines)**
  - **Why:** Unified launcher CLI routing `server`/`orchestrator`, `node`/`agent`, `cluster`, and running `uvicorn`.
  - **What:** Parses 12 flags (`--host`, `--port`, `--mode`, `--token`, `--db`, `--standby`, `--primary-url`, `--snapshot-interval`, `--secure`, `--heartbeat-interval`, `--node-timeout`, `--lease-seconds`), builds `OrchestratorConfig`, calls `create_app()`, launches `uvicorn.run()`.
  - **Connections:** Delegates to `node.main`, `cluster.dev_cluster`, `orchestrator.server.create_app`. **Issues:** Unused `os`, `SQLiteTaskRepository`; `if args.port:` skips port `0`; hardcodes `use_colors=False`.

- **`taskmesh/orchestrator/runtime.py` (1,220 lines)**
  - **Why:** The heart/brain of TaskMesh's control plane. Wires together persistence, registry, queue, scheduler, wireless estimator, security, auth, audit, events, payload store, and background loops.
  - **What:** Task submission/cancel/retry, primary dispatch loop (`_dispatch_loop`), WS message handler (`handle_node_message`), completion/failure/retry/DLQ/recurring-task handlers, node ops (drain/resume/maintenance/remove), failover snapshot/apply/promote, standby replication loop, health monitor, lease checker, delayed tasks loop, scheduler diagnostics, detailed health, runtime config updates.
  - **Connections:** Uses almost every package in `taskmesh/`. Driven by `orchestrator/server.py`.
  - **Major bugs:**
    1. **Showstopper `model_copy()` bug:** Mutates `node.total_completed`, `node.total_failed`, and `node.performance_multiplier` on detached copies returned by `registry.get_node()`, throwing away all updates!
    2. **Unbounded leaks:** `_decisions` grows forever; `_running_attempts` is write-only.
    3. **Broken `update_system_config()`:** Updates `self.config` only; never propagates `ewma_alpha`/`mwu_eta`/`rl_epsilon` to live learners.
    4. **Bogus network telemetry:** `HEARTBEAT` treats one-way clock skew (`now - msg.timestamp`) as RTT; `_dispatch_loop` times local WS buffer writes as wireless upload Mbps; `TELEMETRY` overwrites EWMA instead of smoothing.
    5. **Cancelled task resurrection:** `_delayed_tasks_loop` and retry `delayed_requeue()` overwrite `CANCELLED` back to `PENDING`.
    6. **Restart data loss:** `start()` and `promote_to_primary()` only recover `RUNNING`+`PENDING` (limit 500 each), dropping `RETRYING` and `SCHEDULED`.
    7. **Recurring tasks drop fields** (`required_memory_mb`, `required_capabilities`, `offload_policy`, `metadata`, `binary_meta`).
    8. **TOCTOU idempotency race** in `submit_task()`.
    9. **Unsigned** `drain_node`/`resume_node` WS messages without error handling.
    10. **Socket spoofing / resurrection** in `handle_node_message` calling `set_socket`.
    11. **Missing stale-attempt checks** on `TASK_REJECTED`, `TASK_PROGRESS`, `TASK_CHECKPOINT`.
    12. **Lockless** `apply_snapshot`, `switch_scheduler_mode`, and `get_scheduler_diagnostics`.
    13. **`promote_to_primary()` doesn't cancel** the old `_standby_replication_loop`.
    14. `_dispatch_loop` only queries `ONLINE` nodes (ignoring `DEGRADED`, contradicting `filter_eligible_nodes`).

- **`taskmesh/orchestrator/server.py` (1,073 lines)**
  - **Why:** FastAPI HTTP REST API, WebSocket gateway, RBAC enforcement, CORS config, and React SPA hosting.
  - **What:** 55 endpoints (detailed in Chapter 4): Auth, Users, Audit/System Logs, Tasks & Binary Upload/Artifacts, Nodes & Master Controls, Scheduler, Worker proxy endpoints (`/v1/worker/{node_id}/*`), DLQ, Standby HA, `/v1/ws/nodes`, `/v1/ws/dashboard`, static SPA mount.
  - **Connections:** Wraps `OrchestratorRuntime`, reads `TASKMESH_CORS_ORIGINS`, serves `taskmesh/orchestrator/static/`.
  - **Major bugs:** Unreachable duplicate code lines `667–674` in `DELETE /v1/nodes/{node_id}`; WS `/v1/ws/nodes` reconnect race unconditionally marks a reconnected `node_id` offline; static `join_token` grants `SUPER_ADMIN` with plain `==`; `?token=` query auth leaks tokens; unvalidated artifact uploads allow arbitrary `X-Artifact-ID` overwrite; `REGISTER_ACK` unsigned even in `secure_mode`; `GET /v1/auth/permissions` unauthenticated; missing `node_scope` check on `/v1/nodes/{node_id}*`; `/v1/worker/{id}/overview` hardcodes `queued_tasks: 0` & `agent_version: "0.2.0"`.

### `taskmesh/scheduler/`

- **`taskmesh/scheduler/__init__.py` (20 lines)** — Re-exports `Scheduler`, `SchedulerDecision`, `filter_eligible_nodes`, all 4 schedulers.
- **`taskmesh/scheduler/decision.py` (32 lines)**
  - **Why:** Audit/explainability record attached to every scheduling decision.
  - **What:** `SchedulerDecision` Pydantic model (scores, bids, DRR deficits, RL state/action, wireless estimates, offload decision/reason).
  - **Connections:** Returned by all schedulers, stored in `runtime._decisions`.

- **`taskmesh/scheduler/base.py` (66 lines)**
  - **Why:** Scheduler protocol interface + shared hard-constraint eligibility filter.
  - **What:** `filter_eligible_nodes()` filters by status (`ONLINE`/`DEGRADED`), `LOCAL_ONLY`, `supported_handlers`, GPU, static `ram_available_mb`, `required_capabilities` tags, and model readiness/supported models.
  - **Connections:** Imported by `baseline.py` and `adaptive.py`. **Issues:** Comment falsely says only `ONLINE`; checks static registration RAM instead of live telemetry.

- **`taskmesh/scheduler/baseline.py` (118 lines)**
  - **Why:** Three baseline scheduling policies for comparison and fallback.
  - **What:** `RoundRobinScheduler` (cyclic index), `LeastLoadedScheduler` (`active*20 + cpu + ram`, fallback `50.0`!), `HighestBidScheduler` (calls `calculate_node_bid` with uniform `0.2` weights).
  - **Connections:** Wired into `OrchestratorRuntime._init_scheduler()`. **Issues:** `50.0` fallback lets no-telemetry nodes beat idle nodes at `cpu=30%, ram=30%`; shared RR index skews on varying subsets.

- **`taskmesh/scheduler/adaptive.py` (248 lines)**
  - **Why:** Default "intelligent" multi-stage scheduler with 6 ablation toggles (`enable_ewma`, `enable_drr`, `enable_bidding`, `enable_mwu`, `enable_rl`, `enable_wireless_cost`).
  - **What:** Pipeline: `filter_eligible_nodes` -> DRR gate -> MWU-weighted bid ranking -> Q-learning slot pick (`0..2`) -> wireless local-vs-remote override -> DRR deduct. `record_task_outcome()` updates EWMA multiplier, MWU weights, and Q-table.
  - **Connections:** Uses `base`, `decision`, `scoring`, `fairness`, `bidding`, `learning`, `wireless`. **Issues:** Wireless override grabs `local_candidate` from `eligible` (bypassing DRR!) and rewards the remote RL action for the local node's outcome (corrupted credit assignment); biased MWU loss (`load` = 2× `cpu`; non-GPU tasks penalize `gpu` by `0.2`); `expected_time = 0.2 * timeout_seconds` is arbitrary; `SchedulerDecision` mixes `fair_candidates` and `eligible` scopes; EWMA mutation discarded by `runtime.py`'s `model_copy()` bug; unused `compute_base_score`.

### `taskmesh/learning/`

- **`taskmesh/learning/__init__.py` (6 lines)** — Re-exports `MWUWeightLearner`, `QLearningScheduler`.
- **`taskmesh/learning/mwu.py` (42 lines)**
  - **Why:** Multiplicative Weight Update (Hedge) dynamically adjusting bidding weights across `cpu`, `gpu`, `load`, `latency`, `reliability`.
  - **What:** Init uniform `0.2`; updates `w * exp(-eta * clamp(loss, 0, 1))`, normalizes, rounds to 4 decimals.
  - **Connections:** Used by `AdaptiveScheduler`. **Issues:** Unused `List`; rounding drift; **no weight floor** (a weight rounding to `0.0` dies permanently).

- **`taskmesh/learning/qlearning.py` (126 lines)**
  - **Why:** Picks among the top 3 ranked candidate slots (`NUM_ACTIONS = 3`) using a 27-state table `(score_bucket, load_bucket, prio_bucket)` and epsilon-greedy exploration.
  - **What:** `discretize_state`, `select_action`, `update`, `calculate_reward` (`-1.5` failure, `+1.0` success, `+0.5` fast bonus).
  - **Connections:** Used by `AdaptiveScheduler`. **Issues:** **Not multi-step Q-learning** — `AdaptiveScheduler` always passes `next_state=None`, so `gamma`/`discount_factor` is unused (it's a stateless contextual bandit!). Only inspects `top_candidate` (slot 0). Subtle `epsilon_min` bug when `epsilon == 0.01`.

### `taskmesh/fairness/`, `taskmesh/bidding/`, `taskmesh/scoring/`, `taskmesh/wireless/`

- **`taskmesh/fairness/__init__.py` (5 lines)** — Re-exports `DRRFairnessManager`, `calculate_fairness_cv`.
- **`taskmesh/fairness/drr.py` (92 lines)**
  - **Why:** Deficit Round Robin fairness gate with score-proportional quantum + coefficient of variation (`CV`) metric.
  - **What:** `replenish_round`, `get_eligible_with_deficit`, `deduct_cost`, `calculate_fairness_cv`.
  - **Connections:** Used by `AdaptiveScheduler`, `OrchestratorRuntime`, benchmarks. **Issues:** `update_quantum_and_deficits()` and `select_fair_node()` are **dead code** (zero callers); `_deficits` never pruned on node removal; `calculate_fairness_cv` always returns `0.0` at runtime due to `model_copy()`.

- **`taskmesh/bidding/__init__.py` (5 lines)** — Re-exports `calculate_node_bid`.
- **`taskmesh/bidding/contract_net.py` (67 lines)**
  - **Why:** Computes a weighted node score ("bid") for a task.
  - **What:** Combines `cpu_factor`, `gpu_factor`, `load_factor`, `latency_factor`, `reliability_factor` with weights, then multiplies by `node.effective_score`.
  - **Connections:** Used by `AdaptiveScheduler`, `HighestBidScheduler`, `runtime.py` diagnostics. **Issues:** **Misleading name** (NOT Contract-Net — no CFP/distributed bidding, purely centralized math); **misleading docstring** (claims `[0.0, 1.0]` but multiplies by uncapped `effective_score` up to `10.0+`!); `reliability_factor` stuck at `0.95` due to `model_copy()` bug.

- **`taskmesh/scoring/__init__.py` (5 lines)** — Re-exports `compute_base_score`, `EWMAUpdater`.
- **`taskmesh/scoring/base_score.py` (48 lines)**
  - **Why:** Static hardware score (`base_score`) and adaptive runtime multiplier (`EWMAUpdater`).
  - **What:** `0.4*cpu + 0.3*ram + 0.3*gpu` (min `0.1`, no upper cap). `EWMAUpdater(alpha=0.2)` smooths `expected/actual` clamped `[0.2, 5.0]` into multiplier `[0.1, 10.0]`.
  - **Connections:** `NodeRegistry.register()`, `AdaptiveScheduler`. **Issues:** `EWMAUpdater` results discarded by `runtime.py`.

- **`taskmesh/wireless/__init__.py` (5 lines)** — Re-exports `NetworkEstimator`.
- **`taskmesh/wireless/estimator.py` (230 lines)**
  - **Why:** Tracks per-node EWMA RTT/upload/download speeds and estimates local vs. remote execution latency.
  - **What:** `NodeNetworkMetrics` (remote defaults `20ms / 40 Mbps / 60 Mbps`; local `0.5ms / 1000 Mbps`). `estimate_remote_execution_time` (`upload + rtt + queue*25ms + infer + download(1KB)`) vs `estimate_local_execution_time` (hardcoded AI infer `28ms` GPU / `135ms` CPU / `50ms` generic).
  - **Connections:** Shared between `OrchestratorRuntime` and `AdaptiveScheduler`. **Issues:** `compare_local_vs_remote()` and `record_transfer_failure()` are **dead code**; `self._lock` created and **never used**; calling `update_rtt()` first permanently seeds local nodes with remote defaults; ignores `ram`/`tags`/`model_readiness` in local check.

---

## 3.5 Backend Cluster, Discovery, Queue & CLI (`taskmesh/`)

- **`taskmesh/queue/__init__.py` (5 lines)** — Re-exports `PriorityQueue`.
- **`taskmesh/queue/priority.py` (74 lines)**
  - **Why:** Async priority queue with FIFO tie-breaking for pending tasks.
  - **What:** `heapq` storing `(-priority, counter, task)` under `asyncio.Lock` + `asyncio.Event`.
  - **Connections:** Used by `OrchestratorRuntime`. **Issues:** `dequeue(timeout)` resets timeout on every spurious wakeup; no cancellation/dedup removal; docstring wrongly claims thread-safety.

- **`taskmesh/cluster/__init__.py` (5 lines)** — Re-exports `NodeRegistry`.
- **`taskmesh/cluster/registry.py` (114 lines)**
  - **Why:** In-memory store of `NodeProfile` objects and active WebSocket handles.
  - **What:** `register`, `unregister`, `get_node`, `get_socket`, `list_nodes`, `set_socket`, `update_heartbeat`, `update_telemetry`, `mark_offline`, `set_draining`, `set_resumed`, `set_maintenance`, `remove_node`.
  - **Connections:** Used by `OrchestratorRuntime` and `server.py`. **Issues:** **Root cause of the showstopper bug:** `get_node()`/`list_nodes()` return shallow `model_copy()`, silently discarding mutations in `runtime.py`! `register()` keeps stale `base_score` on hardware change; `set_socket()` overwrites without closing old WS; `mark_offline()` ignores socket identity (reconnect race).

- **`taskmesh/cluster/dev_cluster.py` (74 lines)**
  - **Why:** Convenience launcher (`taskmesh-cluster`) spawning 1 orchestrator + N local worker OS processes.
  - **What:** CLI `--nodes` (default `3`), `--port` (default `8000`). Spawns `node-alpha` (tagged `gpu,cuda` even without a GPU!), `node-beta`, `node-gamma`, etc. with `--workers 4`.
  - **Connections:** Spawns `taskmesh.orchestrator.main` and `taskmesh.node.main`. **Issues:** Hardcodes `ws://127.0.0.1:{port}` without passing `--host 127.0.0.1` to orchestrator (binds `0.0.0.0`); blind `sleep(2.0)` startup; doesn't detect crashed children; unused `os`, `signal`.

- **`taskmesh/discovery/__init__.py` (15 lines)** — Re-exports discovery classes & `get_lan_ip`.
- **`taskmesh/discovery/broadcast.py` (219 lines)**
  - **Why:** Zero-config LAN node discovery via UDP broadcast (port `37020`). **Not wired into Orchestrator** — only used by `NodeAgent` and `taskmeshctl`.
  - **What:** `get_lan_ip()` (connects UDP to `8.8.8.8:80`), `DiscoveredNode`, `NodeDiscoveryAdvertiser` (replies to `TASKMESH_DISCOVER`), `DiscoveryClient` (broadcasts probe, collects `TASKMESH_ANNOUNCE`).
  - **Connections:** Used by `node/agent.py` and `cli/main.py`. **Issues:** Freezes `announcement_bytes` once at startup (stale RAM/status/timestamp); returns `127.0.0.1` on airgapped LANs; single malformed UDP packet aborts `DiscoveryClient`; unauthenticated UDP allows spoofing; hardcodes `models_loaded` fallback `["yolov8n"]`.

- **`taskmesh/cli/__init__.py` (5 lines)** — Re-exports `main`.
- **`taskmesh/cli/main.py` (291 lines)**
  - **Why:** `taskmeshctl` CLI tool for humans/scripts to operate TaskMesh.
  - **What:** Subcommands `task`, `node`, `discover`, `cluster`, `scheduler`, `dlq` (full table in Chapter 4). Uses `httpx.Client(timeout=10.0)` and `DiscoveryClient`.
  - **Connections:** Calls Orchestrator REST API & UDP port `37020`. **Issues:** **CRITICAL BUG:** `--token` flag is parsed and **completely ignored** (never passed to handlers)! All HTTP errors exit with code `0`; `ast.literal_eval` fallback for `--payload`; hardcodes `Content-Type: image/jpeg` in `submit-image`; 10s timeout too short for large uploads; redundant `import os`; unused `Dict`; `node connect` prints `taskmesh` instead of `taskmeshctl`.

---

## 3.6 Backend Node Agent, Console & Handlers (`taskmesh/`)

### `taskmesh/node/`

- **`taskmesh/node/__init__.py` (6 lines)** — Exports `NodeAgent`, `WorkerPool`.
- **`taskmesh/node/agent.py` (520 lines)**
  - **Why:** Worker daemon running on each compute machine; connects to Orchestrator, executes assigned tasks, serves embedded console, advertises over UDP, uploads annotated artifacts.
  - **What:** Connects WS (cycles primary/standby URLs), signs/validates messages via `SecurityManager`, registers 7 handlers, checks `yolov8n` cache, runs `_heartbeat_loop`, `_telemetry_loop`, `_listen_loop`, assembles `TMCH` chunks, executes via `WorkerPool`, keeps `_task_history` (100), `_logs_buffer` (200), `_artifacts` (unbounded), generates ephemeral `console_token`, POSTs annotated JPEG back to `/v1/tasks/{id}/artifacts/annotated-image`.
  - **Connections:** Uses `WorkerPool`, `hardware.py`, `model_provisioner.py`, `console_server.py`, `discovery/broadcast.py`, `transport/*`, `security/hmac_auth.py`, `handlers/*`.
  - **Major bugs:** **Missing `import datetime`** (`NameError` on `PONG` swallowed silently -> `rtt_ms_ewma` stuck at `0.0`!); **never checks `_paused_assignments` or `NodeStatus.MAINTENANCE`** when accepting tasks; `_warmup_model()` dead code; `_artifacts` unbounded 3× duplication leak; logger handler leak on `stop()`; uploads always target `orchestrator_url` (breaks on standby failover) over plain HTTP; binary chunks & `REGISTER_ACK` skip HMAC check; `CANCELLED` miscounted as failed; `upload_mbps_ewma`/`download_mbps_ewma` never updated; `_binary_payloads`/`_artifacts` collide on retries; missing `Any` annotation import.

- **`taskmesh/node/console_server.py` (430 lines)**
  - **Why:** Embedded FastAPI server serving the standalone Worker Agent Console UI and `/api/worker/*` HTTP API inside each worker process.
  - **What:** 17 HTTP endpoints (listed in Chapter 4), CORS middleware (`TASKMESH_WORKER_CORS_ORIGINS`), Host/Origin validation, global 30/min mutation rate limiter, `X-Worker-Token` auth on POSTs, static SPA mount (`taskmesh/node/static/`). **Zero WebSocket endpoints** despite docstring & unused WS imports!
  - **Connections:** Mutates `NodeAgent` directly. Serves `frontend/apps/worker` build. **Major bugs:** `/api/worker/logs` returns **oldest** logs (`logs[:limit]`); concurrency resize swaps `_semaphore` mid-flight without updating `pool.concurrency` or `_thread_pool`; `/overview` calls `collect_telemetry()` disrupting `psutil` sampling window; `/drain` doesn't clear `_maintenance_mode`; **hardcoded test bypasses** (`testserver`, `test`, `http://test`, `testclient`) left in production code; IPv6 host split bug; unauthenticated GETs; loopback `console_token` leak readable from CORS-allowed origins `5174`/`8081`; falls back to serving **Orchestrator UI** if `node/static` missing!

- **`taskmesh/node/hardware.py` (102 lines)**
  - **Why:** Captures static host specs (`profile_hardware`) and live metrics (`collect_telemetry`).
  - **What:** Reads CPU cores/freq/%, RAM via `psutil`, optional CUDA GPU 0 via `torch`.
  - **Connections:** Called by `node/agent.py` and `node/console_server.py`. **Issues:** **Hardcodes `gpu_p = 10.0`** whenever CUDA exists; **hardcodes `network_latency_ms = 2.5`** when `rtt_ms_ewma <= 0` (always triggered due to `agent.py` bug!); lies `models_loaded = ["yolov8n"]` by default; ignores `config.worker_concurrency` for `worker_capacity`.

- **`taskmesh/node/main.py` (108 lines)**
  - **Why:** `taskmesh-node` CLI entrypoint starting `NodeAgent`.
  - **What:** Parses 15 CLI flags (see Chapter 4), normalizes `/v1/ws/nodes` suffix, installs signal handlers, runs `agent.start()`.
  - **Connections:** Instantiates `NodeConfig` + `NodeAgent`. **Issues:** Unused `os`, `sys`; `if args.workers:` ignores `0`; unsafe `loop.create_task()` inside `signal.signal()`; unclean shutdown on `KeyboardInterrupt`; `store_true` flags can't invert env vars.

- **`taskmesh/node/model_provisioner.py` (232 lines)**
  - **Why:** Caches, verifies, downloads, and loads YOLO `.pt` weights locally on each worker. Also runnable via `python -m taskmesh.node.model_provisioner`.
  - **What:** `PINNED_MODELS` (`yolov8n` with SHA-256, `yolov8s` **without SHA-256!**), `ModelProvisioner` (`cache_dir` default `~/.taskmesh/models` or `TASKMESH_MODEL_CACHE_DIR`), `get_model_provisioner()` singleton.
  - **Connections:** Used by `node/agent.py` and `handlers/ai_inference.py`. **Issues:** **CRITICAL path traversal -> arbitrary `.pt` pickle RCE** (`model_name` unsanitized!); unknown models download from GitHub with no allowlist or checksum; copies CWD `.pt` before verifying hash; **`--force` CLI flag is parsed and ignored!**; temp filename collides within same second; zero thread locking; singleton swap bug; downloads `v8.4.0` while claiming `8.4.33`.

- **`taskmesh/node/worker_pool.py` (175 lines)**
  - **Why:** Async execution pool enforcing concurrency, timeouts, cancellation, and thread-pool offloading for sync handlers.
  - **What:** `asyncio.Semaphore`, `ThreadPoolExecutor(max_workers=concurrency)`, `register_handler`, `execute_assignment`, `cancel_task`, `shutdown`.
  - **Connections:** Owned by `NodeAgent`, invokes `handlers/*`. **Issues:** Unused `datetime`/`timezone`; **sync threads can't be killed** on timeout/cancel (slot freed early -> oversubscription!); `_running_tasks` keyed by `task_id` not `attempt_id`; `active_count` counts waiting tasks; **ignores `**kwargs` when injecting `node_id`** (breaks `ai_inference.py`!); emits `inference_time_ms` for every task type.

### `taskmesh/handlers/`

- **`taskmesh/handlers/__init__.py` (11 lines)** — Exports only 4 of 7 handlers (omits `echo_handler`, `matrix_multiply_handler`, `benchmark_handler`).
- **`taskmesh/handlers/ai_inference.py` (437 lines)**
  - **Why:** Real computer vision workload: YOLOv8n object detection + CIELAB K-means dominant colors + per-object color naming + annotated JPEG rendering.
  - **What:** `PERCEPTUAL_COLOR_MAP` (58 entries), `find_nearest_color_name`, `extract_dominant_colors`, `estimate_object_color`, `generate_annotated_image`, `image_inference_handler`. Supports both real image bytes and a synthetic tensor mode.
  - **Connections:** Calls `model_provisioner`, `cv2`, `numpy`, `ultralytics`. Invoked by `WorkerPool`. **Major bugs:** **Fabricates fake `"car"` bounding boxes (`0.942`/`0.885` conf)** using Canny edges (or hardcoded box) whenever YOLO fails!; `UnboundLocalError` on `provisioner` if init throws; `node_id` kwarg always `None` (due to `WorkerPool`); **path traversal** on `model` and `node_id`; OOM DoS on unclamped synthetic tensor dims; duplicate RGB `"Orange"`/`"Dark Orange"`; label clipping & negative palette bar height on small images; unseeded K-means; leaks raw bytes in `_annotated_image_bytes`; redundant output keys.

- **`taskmesh/handlers/builtin.py` (84 lines)**
  - **Why:** Six lightweight/CPU benchmark handlers for testing and demos.
  - **What:** Async `log_handler`, `sleep_handler`, `echo_handler`; sync `cpu_test_handler` (`sqrt*sin` loop), `matrix_multiply_handler` (pure-Python `O(n^3)`, capped `256`), `benchmark_handler` (`log*cos` loop).
  - **Connections:** Registered by `NodeAgent.__init__`. **Issues:** No upper bounds on `duration`/`iterations`/`steps` (DoS with uncancellable threads); redundant duplicate keys in `cpu_test_handler`; ignores progress/checkpoint callbacks.

---

## 3.7 Active Frontend Monorepo (`frontend/apps/` & `frontend/shared/`)

### Frontend Root Config Files

| File Path | Lines | Why It Exists | What It Does | Connections / Issues |
|---|---:|---|---|---|
| `frontend/package.json` | 30 | Workspace deps & scripts. | Scripts: `dev` / `dev:orchestrator`, `dev:worker`, `build` (builds both apps), `lint` (`oxlint`), `preview`. Deps: `react` 19.3.1, `react-dom` 19.3.1, `lucide-react`. DevDeps: `vite` 8.3.5, `@vitejs/plugin-react`, `typescript` ~7.0.2, `oxlint`. | **No Tailwind/PostCSS installed**, no `typecheck` script, `preview` lacks `--config`. |
| `frontend/tsconfig.json` | 7 | Root TS references. | Points to `tsconfig.app.json` and `tsconfig.node.json`. | Neither covers `apps/` or `shared/`. |
| `frontend/tsconfig.app.json` | 31 | App TS config. | `include: ["src"]`, `@/* -> ./src/*`, `noUnusedLocals: false`. | **Only checks dead legacy `src/`** — active apps are completely unchecked! |
| `frontend/tsconfig.node.json` | 23 | Node TS config. | Covers root `vite.config.ts` only. | Doesn't cover `apps/*/vite.config.ts`. |
| `frontend/.oxlintrc.json` | 8 | Linter config. | Plugins `react`, `typescript`, `oxc`; `rules-of-hooks: error`. | Minimal ruleset. |
| `frontend/README.md` | 32 | Vite template readme. | Unmodified starter boilerplate. | Zero TaskMesh info. |
| `frontend/apps/orchestrator/vite.config.ts` | 29 | Orchestrator Vite config. | `root: __dirname`, dev `0.0.0.0:5173`, proxies `/v1` (WS) -> `127.0.0.1:8000`, builds to `../../../taskmesh/orchestrator/static` (`emptyOutDir: false`). | Exposes dev server to LAN; no `/api/worker` proxy; no `publicDir` (favicon 404); retains stale hashed assets. |
| `frontend/apps/orchestrator/index.html` | 18 | Orchestrator HTML shell. | Loads Google Fonts, `/favicon.svg`, `/src/main.tsx`. | `/favicon.svg` missing in app root. |
| `frontend/apps/worker/vite.config.ts` | 28 | Worker Vite config. | `root: __dirname`, dev `0.0.0.0:5174`, proxies `/api/worker` -> `127.0.0.1:8081`, builds to `../../../taskmesh/node/static` (`emptyOutDir: false`). | Same `0.0.0.0`, missing `publicDir`, `emptyOutDir: false`, no `/v1` proxy. |
| `frontend/apps/worker/index.html` | 18 | Worker HTML shell. | Loads Google Fonts, `/favicon.svg`, `/src/main.tsx`. | `/favicon.svg` missing in app root. |

### Active Orchestrator App (`frontend/apps/orchestrator/src/`) — 23 Files

| File Path | Lines | Why It Exists | What It Does | Connections / Issues |
|---|---:|---|---|---|
| `apps/orchestrator/src/main.tsx` | 16 | Entry point. | Mounts `<ErrorBoundary><AuthProvider><App /></AuthProvider></ErrorBoundary>`. | Imports `shared/styles/theme.css`. Clean. |
| `apps/orchestrator/src/App.tsx` | 409 | Main shell & 14-page state router. | Polls health, nodes, tasks(100), decisions(50), DLQ every 3s; opens `useDashboardSocket`; renders `Sidebar`, `Header`, active page, `SubmitTaskModal`, `LoginModal`. | **Auto-logins `admin`/`admin123`** (line 51) bypassing `AuthContext` -> breaks Sign Out! Hardcodes `isAuthenticated: true` to WS; passes undeclared `onSelectNode` to `ClusterNodes`; duplicate child polling. |
| `apps/orchestrator/src/api/client.ts` | 264 | REST API client. | Bearer token fetch wrapper from `localStorage['taskmesh_token']` covering all `/v1/*` endpoints. | All paths match `server.py`. Missing `encodeURIComponent` on path params; duplicate `getClusterHealth`/`getHealth`; **missing `setNodeMaintenance`** (causes crash in `ClusterNodes`!). |
| `apps/orchestrator/src/auth/AuthContext.tsx` | 134 | React auth & RBAC context. | Stores `user`, `permissions`, `login`, `logout`, `can`, `hasPermission`, `canManageNode`. | **CRITICAL:** Lines 30 & 58 auto-login `admin`/`admin123` on missing/expired token! Grants `['*']` fallback, masking colon-vs-dot RBAC bug across the entire UI. |
| `apps/orchestrator/src/websocket/useDashboardSocket.ts` | 186 | Live WS hook. | Connects `/v1/ws/dashboard?token=...`, 15s ping, exponential reconnect (cap 10s), stops on close `1008`, `subscribe()` map. | Leaks token in WS URL query string. Mounted twice when `LogsEvents` is open! |
| `apps/orchestrator/src/components/Header.tsx` | 104 | Top header bar. | Brand, cluster status, Submit Task button, icons, avatar, Sign In/Out. | Accepts `wsStatus` and never shows it; **dead Bell & Settings icons**; broken `can('tasks:submit')` (colon vs dot). |
| `apps/orchestrator/src/components/Sidebar.tsx` | 149 | Left nav rail. | 14 page entries with live count badges. Hardcodes `v0.2.0`. | Uses `<div>`s instead of `<button>`s; `badge-danger` class ignored. |
| `apps/orchestrator/src/components/LoginModal.tsx` | 132 | Login dialog. | Calls `useAuth().login()`; defaults username `'admin'`, empty password. | Clean (no hardcoded password in this file). |
| `apps/orchestrator/src/components/Overview.tsx` | 360 | Default landing dashboard. | Hero (`IsometricClusterMesh`), KPI cards, resource chart, capacity rings, node table, `BottomFeaturePanels`, wave. | **No permission checks** on Submit/Pause; reads `health.dispatch_paused` (**not returned by backend!** -> button stuck on `"Pause Dispatch"`); `avgCpu`/`avgRam` include offline nodes; uses `alert()`. |
| `apps/orchestrator/src/components/ClusterNodes.tsx` | 647 | Node table & drilldown modal. | Search/filter/sort, Drain/Resume/Maint actions, hardware/score breakdown modal. | **RUNTIME CRASH:** line 132 calls non-existent `api.setNodeMaintenance()`; reads missing `node.score_breakdown`; filters latest 50 tasks instead of calling `api.getNodeTasks()`; hardcodes worker link port `:8081`; missing CSS classes. |
| `apps/orchestrator/src/components/LiveTaskAllocation.tsx` | 238 | Visual dispatch topology. | Shows Orchestrator -> Node task assignments; opens `TaskDetailsDrawer`. | Hardcodes `PORT 8000 • ADAPTIVE`; unused `selectedDecision` & `onSelectNode`; slices 10 completions globally. |
| `apps/orchestrator/src/components/TaskQueue.tsx` | 304 | Active/all task queue table. | Polls every 3s; search/status/type filters; Retry/Cancel modals; drawer. | `actionError` set and **never rendered**; spinner flickers every 3s; wrong colon perms `tasks:retry`/`tasks:cancel`; drawer buttons ungated; missing CSS classes. |
| `apps/orchestrator/src/components/TaskHistory.tsx` | 313 | Terminal task archive. | Polls 250 tasks every 5s, filters client-side for terminal states, KPIs, link to `WorkloadResults`. | Client-side cap hides older tasks; `100%` success rate on 0 tasks; wrong `tasks:retry` perm; `alert()`. |
| `apps/orchestrator/src/components/WorkloadResults.tsx` | 749 | CV inference gallery & inspector. | Side-by-side original/annotated/split viewer, detections table, CIELAB palette, pipeline timings, JSON. | **Fake fallbacks:** `'1 Car'` when 0 detections, `'3000 × 3000 px'`, `'node-local-1'`, `'yolov8n'` for non-YOLO! Re-fetches blobs every 5s poll; keeps stale image on switch failure; tries unproxied `/api/worker/...`; bbox header conflicts with `TaskDetailsDrawer`. |
| `apps/orchestrator/src/components/SchedulingEngine.tsx` | 592 | Scheduler control & simulator. | Mode switcher, 6 toggle cards, wireless latency calculator, decisions table. | **Broken Tailwind layout** (modal isn't overlay); hardcoded static formula labels; fetches `diagnostics` and never renders it; wrong perms `scheduler:change_mode`/`scheduler:configure`; div-by-zero if `simLocalInferenceMs == 0`; `alert()`. |
| `apps/orchestrator/src/components/NetworkInference.tsx` | 354 | Network telemetry & protocol docs. | 3 tabs: live node RTT/Mbps, static TMCH 48-byte diagram, static AI info. | **Broken Tailwind layout**; tabs 2 & 3 are hardcoded static text with fake `~35ms (GPU) vs ~420ms (CPU)` claim. |
| `apps/orchestrator/src/components/LogsEvents.tsx` | 278 | Live log/event stream. | Fetches `/v1/system/logs` + WS events, filter, pause, export JSON. | **Broken Tailwind layout**; opens **duplicate WS**; backend `/v1/system/logs` is always `[]`; WS events bypass filters; export ignores filters; auto-scroll goes to top. |
| `apps/orchestrator/src/components/DeadLetterQueue.tsx` | 306 | DLQ inspector & recovery. | Polls `/v1/dlq` every 4s, inspect modal, Recover button. | **Broken Tailwind layout**; hardcoded `"3 Attempts"` / `"60s"`; wrong perm `dlq:recover`; `alert()`. |
| `apps/orchestrator/src/components/RecoveryHA.tsx` | 195 | Standby HA monitor & promote. | Polls standby status/snapshot every 4s, Promote button. | **Broken Tailwind layout**; **lies `"ACTIVE PRIMARY"` when status fetch fails**; hardcoded `"Active In-Memory Sync"`; wrong perm `standby:promote`. |
| `apps/orchestrator/src/components/UsersPermissions.tsx` | 429 | User CRUD & RBAC matrix. | Calls `/v1/users` & `/v1/auth/permissions`, create/edit/delete modals. | **Broken Tailwind layout**; swallows 403 as empty list; wrong perm `users:manage`; `alert()`. |
| `apps/orchestrator/src/components/SystemConfig.tsx` | 250 | Runtime config editor. | Edits 6 float config keys via `PATCH /v1/system/config`. | **Broken Tailwind layout**; sends hardcoded fallback defaults if fetch fails; wrong perm `config:manage`; backend never propagates learner hyperparams anyway! |
| `apps/orchestrator/src/components/SecurityAudit.tsx` | 284 | Audit log explorer. | Filters `/v1/audit/logs` by result/actor/action, detail modal, export JSON. | **Broken Tailwind layout**; modal not fixed overlay. |
| `apps/orchestrator/src/components/SubmitTaskModal.tsx` | 799 | Task submission dialog. | Handles JSON tasks + binary image upload (`FormData`), fetches supported handlers. | **Ignores `timeoutSeconds`** after validating it! Ignores `requiredMemoryMb` & raw JSON editor on `image_inference`; **object URL memory leak** on image replace/unmount. |

### Active Worker Agent App (`frontend/apps/worker/src/`) — 12 Files

| File Path | Lines | Why It Exists | What It Does | Connections / Issues |
|---|---:|---|---|---|
| `apps/worker/src/main.tsx` | 13 | Entry point. | Mounts `<ErrorBoundary><App /></ErrorBoundary>`. | Imports `shared/styles/theme.css`. Clean. |
| `apps/worker/src/App.tsx` | 156 | Worker shell & 7-page router. | Polls `getIdentity()` + `getOverview()` every 3s; offline fallback screen. | Re-fetches static `getIdentity()` every 3s; unused `Server` import. |
| `apps/worker/src/api/workerClient.ts` | 126 | Worker HTTP API client. | Talks only to `/api/worker/*`, captures `console_token`, sends `X-Worker-Token`. | Imports **4 non-existent types** from `@shared/types` (`WorkerHardware`, `WorkerTasksResponse`, `WorkerPoolStatus`, `WorkerNetworkStatus`); missing `encodeURIComponent` on `taskId`. |
| `apps/worker/src/components/WorkerHeader.tsx` | 67 | Top header bar. | Brand, status badge, node ID, Bell & Settings icons. | **Hardcodes `ONLINE` badge** ignoring real status! **Dead Bell & Settings icons**; fallback `'node-local-1'`. |
| `apps/worker/src/components/WorkerSidebar.tsx` | 115 | Left nav rail. | 7 `<button>` views + active/slot badges. Hardcodes `v0.2.0`. | Uses missing `.badge-blue`. |
| `apps/worker/src/components/WorkerOverview.tsx` | 286 | Worker landing view. | Hero (`IsometricHardwareIllustration`), 4 KPIs, GPU card, transport telemetry, wave. | **Hardcodes `ONLINE` pill** & fallback hostname **`'Ella'`**; unused `onRefresh`/`onNavigateToSettings`/`handleRefresh`. |
| `apps/worker/src/components/WorkerHardware.tsx` | 152 | Hardware vs scheduler caps. | One-shot `getHardware()` with manual Refresh. | Missing TS type; defaults handlers `['benchmark', 'echo']` & tags `['cpu_general', 'edge_worker']`. |
| `apps/worker/src/components/WorkerTasks.tsx` | 184 | Local task list. | Polls `getTasks()` every 3s; active/completed/failed tabs; drawer. | Shows **`Running...`** even on completed/failed tabs if duration undefined! Missing TS type & CSS. |
| `apps/worker/src/components/WorkerPool.tsx` | 148 | Concurrency slots grid. | Polls `getPool()` + `getTasks()` every 3s; maps tasks to slots by array index. | Crashes on `slot.task.id.slice(...)` if backend returns `task_id`; missing TS type. |
| `apps/worker/src/components/WorkerNetwork.tsx` | 163 | Local link & TMCH stats. | Polls `getNetwork()` every 3s. | Claims `"HMAC-SHA256 Token Auth + TLS/WSS"` even on plain `ws://`! Missing TS type & CSS. |
| `apps/worker/src/components/WorkerLogs.tsx` | 166 | Worker log viewer. | Polls `getLogs(150, level)` every 4s; filter & JSON export. | Backend returns **oldest** logs; `autoScroll` unused; export ignores filters; search ignores task ID. |
| `apps/worker/src/components/WorkerSettings.tsx` | 264 | Local worker controls. | Drain, Resume, Maintenance, Pause Assignments, Concurrency (1–64). | No `try/catch` inside `confirmModal.action()`; pause button has no state indicator; `alert()`; **Pause/Maintenance ignored by `agent.py`!** |

### Shared UI Package (`frontend/shared/`) — 11 Files

| File Path | Lines | Why It Exists | What It Does | Connections / Issues |
|---|---:|---|---|---|
| `shared/types/index.ts` | 244 | Shared TS interfaces. | Exports 20 domain types/unions. | **Missing** 4 `Worker*` types, `NodeProfile.score_breakdown`, `Task.retry_policy`, `ClusterHealth.dispatch_paused`. |
| `shared/styles/theme.css` | 849 | Dark obsidian/neon-red design system. | CSS variables, layout, sidebar, cards, badges, buttons, 8 flex utilities. | Missing `--accent-green`, `--accent-purple`, `--bg-card`, `.data-table*`, `.stat-*`, `.grid-5`, `.btn-danger/icon/active`, `.code-font`, `.page-*`, `.animate-spin`, many badge/status variants, and **all Tailwind classes**. |
| `shared/components/BottomFeaturePanels.tsx` | 413 | 3 Overview bottom cards. | Inference card, Task Flow stepper, System Health semi-arc gauge. | **Fake health formula** caps at `98.7%`; `isYoloReady` = any online node; duplicate SVG gradient IDs. |
| `shared/components/ClusterCapacity.tsx` | 172 | 3-ring SVG donut gauge. | CPU/RAM/Slots utilization. | Clean. |
| `shared/components/ClusterResourceUtilization.tsx` | 220 | CPU/RAM SVG area chart. | Shifts live poll values onto a 7-point SVG path. | **Fabricated history**: seeds 7 fake points spaced 5m apart, then shifts on every 3s poll! |
| `shared/components/ConfirmationModal.tsx` | 127 | Shared confirm dialog. | Supports both `isDangerous`/`isDanger` & `confirmText`/`confirmLabel` aliases. | Uses missing `.btn-danger`/`.btn-icon`. |
| `shared/components/CyberneticMeshWave.tsx` | 78 | Decorative bottom wave SVG. | Ambient glow graphic. | Hardcoded SVG `<linearGradient>` IDs duplicated 4× on Overview. |
| `shared/components/ErrorBoundary.tsx` | 105 | React crash catcher. | Shows stack + reload button. | Uses missing `--text-color`, `.code-font`. |
| `shared/components/IsometricClusterMesh.tsx` | 164 | Decorative server tower SVG. | Orchestrator Overview hero art. | Pure decoration. |
| `shared/components/IsometricHardwareIllustration.tsx` | 120 | Decorative laptop SVG. | Worker Overview hero art. | Pure decoration. |
| `shared/components/TaskDetailsDrawer.tsx` | 1,168 | Deep task inspection modal. | Tabs: Overview, Structured Output, Timeline, Raw JSON; side-by-side image compare, color palette, detections, timings. | **Hardcoded fallbacks:** `'810 × 1080'` (conflicts with `WorkloadResults`!), `'• Sum: 100.0%'`. Re-fetches blobs every parent poll; doesn't clear previous images; fires both `/v1/` and `/api/worker/` (always one 404); ungated Retry/Abort; claims `"artifact generated"` even on failure; missing CSS classes/vars. |

---

## 3.8 Static Build Output & Legacy Vanilla JS UI (`taskmesh/*/static/`)

| File Path | Lines / Count | Status | Details |
|---|---|---|---|
| `taskmesh/orchestrator/static/index.html` | 19 lines | **Active** | Served by `orchestrator/server.py` at `/`. Loads `/assets/index-iQGQ-Hl1.js` and `/assets/index-6wrbROP-.css`. **Does NOT load `app.js` or `style.css`!** |
| `taskmesh/orchestrator/static/assets/*` | 26 files (20 JS, 6 CSS) | **24 Orphaned** | Because `emptyOutDir: false`, old Vite hashes pile up. Only 1 JS + 1 CSS are actually used. |
| `taskmesh/orchestrator/static/js/app.js` | 391 lines | **DEAD Legacy** | Pre-React vanilla JS dashboard. Zero code references. Has XSS via raw `innerHTML`, wrong field `caps.memory_total_bytes` (real: `ram_total_mb`), zero auth headers, timestamp `*1000` bug. |
| `taskmesh/orchestrator/static/css/style.css` | 564 lines | **DEAD Legacy** | Dark-navy CSS for the dead `app.js` dashboard. Zero code references. |
| `taskmesh/node/static/index.html` | 19 lines | **Active** | Served by `node/console_server.py` at `/`. Loads `/assets/index-Dx1hPHDe.js` and `/assets/index-6wrbROP-.css`. |
| `taskmesh/node/static/assets/*` | 13 files (9 JS, 4 CSS) | **11 Orphaned** | Only 1 JS + 1 CSS referenced; 8 JS + 3 CSS are stale build leftovers. |
| `taskmesh/*/static/favicon.svg`, `icons.svg` | static SVGs | Active / Unused | Static icons copied manually. |

---

## 3.9 Legacy Abandoned Frontend (`frontend/src/` & Root Vite Files)

**100% unused by active `npm run dev` / `npm run build`**, yet still targeted by `tsconfig.app.json` (`"include": ["src"]`), `frontend/vite.config.ts`, and `frontend/index.html`. Represents the old combined single-SPA architecture before splitting into `apps/orchestrator` + `apps/worker`.

- **Legacy root files:** `frontend/vite.config.ts` (31 lines — wrongly proxies `/api/worker` to `:8000`!), `frontend/index.html` (14 lines), `frontend/src/main.tsx` (10), `frontend/src/App.tsx` (300 — combined app with switcher), `frontend/src/App.css` (184 — Vite starter `.counter`), `frontend/src/index.css` (643 — old navy theme), `frontend/src/assets/{hero.png,react.svg,vite.svg}`.
- **Legacy plumbing:** `src/api/client.ts` (290), `src/auth/AuthContext.tsx` (108 — *ironically cleaner than active: no auto-login!*), `src/types/index.ts` (232), `src/websocket/useDashboardSocket.ts` (140 — unauthenticated WS).
- **Legacy common (5):** `ConfirmationModal.tsx` (99), `Header.tsx` (138), `LoginModal.tsx` (138 — prefills `'admin123'`!), `Sidebar.tsx` (137), `WorkerSidebar.tsx` (108).
- **Exact/near duplicates of active Tailwind pages (8):** `DeadLetterQueue.tsx` (306), `LogsEvents.tsx` (278), `NetworkInference.tsx` (354), `RecoveryHA.tsx` (195), `SchedulingEngine.tsx` (592), `SecurityAudit.tsx` (284), `SystemConfig.tsx` (250), `UsersPermissions.tsx` (429) — differ only in 4–8 import lines!
- **Superseded orchestrator pages (7):** `ClusterNodes.tsx` (572 — *actually used the real `api.setMaintenance` & `api.getNodeTasks`!*), `SubmitTaskModal.tsx` (192), `TaskQueue.tsx` (388), `GlobalOverview.tsx` (425), `LiveTaskMonitor.tsx` (515), `SystemHealth.tsx` (246 — only UI ever calling `/v1/system/health/detailed`), `WorkersView.tsx` (307).
- **Superseded worker pages (7):** `WorkerHardwarePage.tsx` (215), `WorkerLogsPage.tsx` (203), `WorkerNetworkPage.tsx` (179), `WorkerOverviewPage.tsx` (256), `WorkerPoolPage.tsx` (173), `WorkerSettingsPage.tsx` (239), `WorkerTaskExecutionPage.tsx` (268) — these were the only UI calling `/v1/worker/{node_id}/*`.

---

## 3.10 Benchmarks (`benchmarks/`)

| File Path | Lines / Size | Why It Exists | What It Does & Brutal Reality | Connections |
|---|---:|---|---|---|
| `benchmarks/benchmark_distributed.py` | 270 lines | Multi-process distributed benchmark. | Spawns 1 orchestrator + 4 nodes on localhost, runs 40 tasks × 3 trials × 4 policies. **BROKEN post-hardening** (no `Authorization` header -> 401!). Fake heterogeneity (all 4 processes share same PC hardware). Hardcodes `failures: 0`, `reassignments: 0`, fallback `0.05 ms` latency. | Spawns `orchestrator.main`/`node.main`; writes `benchmarks/distributed_results.json`. |
| `benchmarks/benchmark_schedulers.py` | 193 lines | In-memory scheduler microbenchmark. | Runs 200 `cpu_test` tasks (docstring falsely claims "mixed requirements") over 4 simulated nodes (fake RTX 4090). Only `AdaptiveScheduler` gets feedback. | Imports `scheduler.*`; writes `benchmarks/results.json`. |
| `benchmarks/benchmark_wireless.py` | 277 lines | Simulated wireless cost & scheduler eval. | Tests `NetworkEstimator` crossover (`50KB`–`5MB`) and 4 schedulers. **Silent Pydantic bugs:** passes `rtt_ewma_ms` (real: `rtt_ms_ewma`) and `size_bytes` (real: `payload_size_bytes`) — silently ignored! Pure math, zero real Wi-Fi. | Imports `NetworkEstimator`; writes `wireless_benchmark_results.json`. |
| `benchmarks/experiment_runner.py` | 1,093 lines | Full campaign harness (env, micro, network sim, distributed). | Runs 7 scenarios × 10 policies/ablations + simulated transport + localhost distributed suite. **BROKEN distributed phase** (no auth header), silent `size_bytes` bug, fake heterogeneity, **port collision bug** (`t_idx*30` vs `+60`), hardcoded `failures: 0` & `0.05 ms` fallback, dead scenario `H_wireless_cost`. | Writes `benchmarks/experiment_runs/run_<ts>/`. |
| `benchmarks/reconcile_learning_ablations.py` | 142 lines | Ablation testing RL & MWU value. | Compares 5 `AdaptiveScheduler` variants (200 tasks × 5 reps). **Ironically proves** turning OFF both RL and MWU is **+44% faster** (`30,759 t/s` vs `21,310 t/s`) with identical allocation (`122/47/22/9`)! | Imports `experiment_runner`; writes `reconciliation_results.json`. |
| `benchmarks/*.json` & `experiment_runs/` | 18 JSON files | Saved benchmark outputs. | `results.json`, `distributed_results.json` (all `0.05 ms` fallback, `adaptive` = exact `10/10/10/10` matching `round_robin`), `wireless_benchmark_results.json` (crossover between `200KB` and `500KB`), `reconciliation_results.json`, and 4 `run_20261017_*` folders (2 aborted, 2 complete where `highest_bid` beat `adaptive`!). | Generated by benchmark scripts above. |

---

## 3.11 Utility Scripts (`scripts/`)

| File Path | Lines | Why It Exists | What It Does & Brutal Reality |
|---|---:|---|---|
| `scripts/capture_multi_worker_screenshots.py` | 96 lines | One-off Playwright screenshot capture. | **Dead:** hardcodes `C:\Users\ASUS\.gemini\antigravity\brain\29993f87-...`, old task IDs (`task_eb10ba09fd36`, `task_de9b7d8fdde0`), `admin`/`admin123`, MS Edge. |
| `scripts/capture_production_verification.py` | 190 lines | One-off Playwright UI check. | **Dead:** hardcodes same user brain dir, `admin`/`admin123`, MS Edge, submits live 5M CPU task. Unused `json`, `sys`. |
| `scripts/capture_remaining_screenshots.py` | 83 lines | Partial retry duplicate of above. | **Pure leftover:** captures only steps 6–9 into same hardcoded dir. |
| `scripts/generate_dossier_pdf.py` | 916 lines | Renders static HTML/SVG whitepaper PDF. | Writes `docs/TASKMESH_CODE_TO_MATH_DOSSIER.pdf` via MS Edge + external KaTeX CDN (breaks offline). Static prose (not generated from code), stale test count (`79/79`), stale commit `a941217`, broken SVG `url(#arrow)`, copies to hardcoded `C:\Users\ASUS\...` dir. |
| `scripts/manual_wifi_test.py` | 221 lines | Manual 2-machine Wi-Fi image offload test. | **BROKEN post-hardening:** no `Authorization` header (401!); checks `resp.status_code != 200` (fails on `201 Created`!); hits `/v1/health`; hangs on `input()` if no nodes. |

---

## 3.12 Test Suite (`tests/`) — 24 Files, 89 Test Functions

> **Global findings:** Zero `pytest.skip`/`xfail` markers, no `conftest.py` (fixtures copy-pasted), and `tests/README.md` (20 lines) only documents 8 of 24 files.

| # | File Path | Lines | Tests | What It Tests | Notable Issues / Fragility |
|---:|---|---:|---:|---|---|
| 1 | `tests/README.md` | 20 | — | Test guide. | Severely outdated (lists 8/24 files). |
| 2 | `tests/test_adaptive_pipeline.py` | 135 | 5 | Base score, EWMA, DRR, MWU, Q-learning, ablation flags | Loose assertions; doesn't verify DRR/bidding/MWU toggle effects. |
| 3 | `tests/test_ai_inference.py` | 84 | 3 | Synthetic tensor handler, WorkerPool AI, GPU gate | Synthetic only; duplicates newer YOLO test. |
| 4 | `tests/test_api_endpoints.py` | 66 | 1 | Happy-path REST task & scheduler lifecycle | Single monolithic test; zero 401/404/error tests. |
| 5 | `tests/test_cli.py` | 157 | 3 | `taskmeshctl` handler functions | Monkeypatches `get_client`; never tests `argparse` (missed the `--token` bug!). |
| 6 | `tests/test_core_models.py` | 40 | 2 | `TaskCreate`/`Task` defaults, lease expiry | Minimal; unused imports. |
| 7 | `tests/test_distributed_flow.py` | 145 | 1 | In-memory dispatch, complete, heartbeat timeout | Timing-sensitive `asyncio.sleep` (flake risk). |
| 8 | `tests/test_eligibility.py` | 98 | 3 | Eligibility filter, CheckpointManager, baseline ties | Clean unit tests. |
| 9 | `tests/test_ewma_adaptation.py` | 83 | 1 | EWMA fast/slow divergence in `AdaptiveScheduler` | Focused unit test (never catches `runtime.py`'s `model_copy()` bug!). |
| 10 | `tests/test_failover.py` | 76 | 1 | In-memory snapshot/apply/promote | Asserts private `_background_tasks` counts `== 1` / `== 4` (brittle). |
| 11 | `tests/test_failover_e2e_process.py` | 198 | 1 | OS-process Primary + Standby + Node failover | Hardcodes ports `8330/8331`; never asserts Task 1 or Task 2 completed! |
| 12 | `tests/test_five_million_cpu_task.py` | 142 | 2 | Live 5M CPU task + DB lookup | **CI BLOCKER:** hits live `:8000/:8081/:8082`, `admin`/`admin123`, `taskmesh.db`, magic checksum `-650.5349`. No skip guard! |
| 13 | `tests/test_frontend_backend_api.py` | 208 | 5 | Auth, RBAC, dispatch pause, scheduler, maintenance | Sets `TASKMESH_ADMIN_PASSWORD=admin123`; no-op `_lock: pass`; uses `MemoryTaskRepository`. |
| 14 | `tests/test_leases_and_idempotency.py` | 136 | 3 | Stale attempt rejection, idempotency, draining | Clean tests. |
| 15 | `tests/test_multi_process_distributed.py` | 134 | 1 | 1 Orchestrator + 3 Nodes executing 6 tasks | Hardcodes port `8310` & `"default-mesh-secret"`. |
| 16 | `tests/test_node_failure_recovery_process.py` | 146 | 1 | Kills doomed worker mid-task, checks reassignment | Hardcodes port `8320`; silent exit if task never started on doomed node. |
| 17 | `tests/test_persistence_restart.py` | 107 | 1 | SQLite recovery across restart | Manually flips status to COMPLETED instead of executing. |
| 18 | `tests/test_priority_queue.py` | 41 | 2 | Priority order & FIFO tie-break | Clean. |
| 19 | `tests/test_real_yolo_color_analysis.py` | 275 | 8 | Colors, `ModelProvisioner`, real YOLOv8n on `bus.jpg`, binary API | **Brittle:** pins `ultralytics == "8.4.33"` & `[810, 1080]`; logs in as `admin`/`admin123` without setting env password! Downloads weights. |
| 20 | `tests/test_retry_and_dlq.py` | 65 | 3 | Backoff (no jitter), retry exhaustion, DLQ | Doesn't test `jitter=True` or `max_delay_seconds` clamping. |
| 21 | `tests/test_rl_and_mwu_advanced.py` | 91 | 4 | Q-learning states/bounds, MWU evolution, eps decay | Clean unit tests. |
| 22 | `tests/test_security.py` | 131 | 7 | HMAC valid/invalid/tamper/replay/skew/insecure | Clean focused tests. |
| 23 | `tests/test_security_hardening.py` | 439 | 10 | 401/403 RBAC, node scope, console CSRF/Host/token, WS auth, bootstrap secret | Strong coverage; mutates `os.environ` directly instead of `monkeypatch`. |
| 24 | `tests/test_wireless_inference.py` | 626 | 18 | TMCH, SHA-256, chunking, policies, estimator, UDP discovery | Weak `test_transfer_timeout` (never tests binary wait; only checks `result is not None`). |
| 25 | `tests/test_worker_pool.py` | 93 | 3 | Async execution, timeout, cancel | Short `sleep(0.05)` timing. |

---

## 3.13 Documentation Archive (`docs/`) — 52 Files

The `docs/` folder is a **massive sprawl of AI-generated documentation** (many files > 15–90 KB, several overlapping or contradicting the actual code). No runtime code reads `docs/`.

- **Core technical docs (21 files directly in `docs/`):** `README.md`, `api.md`, `architecture.md`, `auth.md` (226 B stub), `cancellation.md`, `cli.md`, `configuration.md`, `dead-letter-queue.md`, `development.md`, `evaluation.md`, `idempotency.md`, `observability.md`, `operations.md`, `protocol.md`, `retries.md`, `runtime.md`, `scheduling.md`, `security.md`, `storage.md` (208 B stub), `wireless-inference.md`, `workers.md`.
- **Generated deep-dives / reports / audits (12 files directly in `docs/`):** `codebase.md`, `CODEBASE_SUMMARY.md`, `FINAL_DEMO_READINESS.md`, `FRONTEND_INTEGRATION_AND_PRESENTATION_FIX_REPORT.md`, `SERVER_ARCHITECTURE_AUDIT.md` (36 KB), `TASKMESH_ALGORITHMS_DEEP_DIVE.md` (56 KB), `TASKMESH_CODE_TO_MATH_DOSSIER.pdf` (400 KB, generated by `scripts/generate_dossier_pdf.py`), `TASKMESH_COMPLETE_PROJECT_EXPLANATION.md` (90 KB), `TASKMESH_DISTRIBUTED_ARCHITECTURE_VERIFICATION.md` (37 KB), `TASKMESH_PRODUCTION_READINESS_REPORT.md` (29 KB), `TASKMESH_REAL_AI_WORKLOAD_ARCHITECTURE.md`, `TASKMESH_YOLO_COLOR_ANALYSIS_VERIFICATION.md`.
- **Knowledge pack (`docs/project-knowledge/`, 19 files):** `00_EXECUTIVE_OVERVIEW.md` through `15_INTERVIEW_AND_PRESENTATION_GUIDE.md`, plus `DISTRIBUTED_DATA_AND_INFERENCE_SHARING.md`, `GLOSSARY.md`, `MASTER_DOCUMENTATION.md`.
- **Warning:** Do **not** blindly trust `docs/` over the source code — treat this `PROJECT_BOOKLET.md` as the source of truth because multiple docs claim features (like live EWMA learning, multi-step Q-learning, Contract-Net, signed JWT/tokens, 79/79 tests, 30s skew, working runtime config tuning, system logs) that are broken, different, or unimplemented in code.

---

# Chapter 4: Data Models, Database & APIs

## Database Schema & Live Contents (`taskmesh.db`)

All durable data lives in a single SQLite file (`taskmesh.db`, currently `806,912` bytes on disk). **There are NO foreign keys** between tables, and no migration framework (tables are created via `CREATE TABLE IF NOT EXISTS` in Python code on startup).

```mermaid
erDiagram
    TASKS {
        TEXT id PK "task_<12 hex>"
        TEXT task_type "NOT NULL"
        INTEGER priority "NOT NULL"
        TEXT status "NOT NULL (TaskStatus)"
        TEXT assigned_node_id "nullable, indexed"
        TEXT created_at "ISO-8601 UTC"
        TEXT updated_at "ISO-8601 UTC"
        TEXT data_json "Full Task Pydantic JSON blob"
    }
    USERS {
        TEXT id PK "user id"
        TEXT username UK "UNIQUE NOT NULL, indexed"
        TEXT password_hash "PBKDF2-HMAC-SHA256 hex"
        TEXT salt "16-byte random hex"
        TEXT role "UserRole enum value"
        TEXT node_scope "nullable node_id restriction"
        INTEGER is_active "DEFAULT 1"
        TEXT created_at "ISO-8601 UTC"
        TEXT last_login "nullable ISO-8601"
    }
    USER_SESSIONS {
        TEXT token_hash PK "SHA-256 of raw bearer token"
        TEXT username "NOT NULL (no FK!), indexed"
        TEXT role "Snapshot of role at login"
        TEXT node_scope "Snapshot at login"
        TEXT permissions "JSON array of dot perms"
        TEXT created_at "ISO-8601 UTC"
        REAL expires_at "Unix epoch seconds, indexed"
        INTEGER is_revoked "DEFAULT 0"
    }
    AUDIT_LOGS {
        TEXT id PK "audit_<12 hex>"
        TEXT timestamp "ISO-8601 UTC, indexed"
        TEXT actor "username or system, indexed"
        TEXT role "actor role"
        TEXT action "e.g. auth.login, indexed"
        TEXT target "entity id or path"
        TEXT result "success / failure / denied"
        TEXT details_json "Sanitized JSON dict"
    }

    USERS ||--o{ USER_SESSIONS : "logical only (no FK)"
    USERS ||--o{ AUDIT_LOGS : "logical actor (no FK)"
    TASKS ||--o{ AUDIT_LOGS : "logical target (no FK)"
```

| Table | Indexes | Live Row Count in `taskmesh.db` | Owner File |
|---|---|---:|---|
| `tasks` | `idx_tasks_status(status)`, `idx_tasks_node(assigned_node_id)` | **14** | `taskmesh/persistence/repositories.py` |
| `users` | `idx_users_username(username)` *(redundant with UNIQUE)* | **2** | `taskmesh/security/auth.py` |
| `user_sessions` | `idx_sessions_user(username)`, `idx_sessions_expires(expires_at)` | **279** *(startup prunes expired/revoked)* | `taskmesh/security/auth.py` |
| `audit_logs` | `idx_audit_time(timestamp)`, `idx_audit_actor(actor)`, `idx_audit_action(action)` | **148** | `taskmesh/security/audit.py` |

*(Plus disk artifact storage outside SQLite: `.taskmesh/artifacts/*.bin` — currently **81 files / 44.07 MB**.)*

## In-Memory State Stores (Volatile on Restart)

| Store | Location | Lost on Restart? | Unbounded Leak? |
|---|---|---|---|
| `NodeRegistry` (`_nodes`, `_sockets`) | `cluster/registry.py` | Yes (nodes re-register) | No |
| `PriorityQueue` (`_heap`) | `queue/priority.py` | Yes (rebuilt from DB `PENDING`/`RUNNING` limit 500) | Cancelled tasks linger until popped |
| `IdempotencyStore` (`_entries`) | `idempotency/store.py` | **Yes** | **Yes** |
| `CheckpointManager` (`_checkpoints`) | `checkpoint/manager.py` | **Yes** | **Yes** |
| `DLQManager` (`_items`) | `dlq/manager.py` | **Yes** | **Yes** |
| `_delayed_tasks` (`SCHEDULED` / recurring) | `orchestrator/runtime.py` | **Yes** | No (popped when due) |
| `_decisions` (`SchedulerDecision` list) | `orchestrator/runtime.py` | **Yes** | **Yes** |
| `_running_attempts` | `orchestrator/runtime.py` | **Yes** | **Yes (write-only!)** |
| `NetworkEstimator._metrics` | `wireless/estimator.py` | **Yes** | Per unique node_id |
| `mwu.weights`, `q_table`, `drr._deficits` | `learning/*`, `fairness/drr.py` | **Yes** | `drr._deficits` never pruned |
| `SecurityManager._seen_message_ids` | `security/hmac_auth.py` | Yes | **Yes** |
| `DashboardEventHub` (`_event_history` 500, `_log_history` 1000) | `orchestrator/events.py` | Yes | Bounded `deque` |
| `BinaryPayloadStore._store` | `transport/payload_store.py` | Reloads from disk | **Yes (2x–3x dup in RAM + disk)** |
| `NodeAgent._artifacts` | `node/agent.py` | Yes | **Yes (3x dup per image)** |
| `NodeAgent._task_history` (100), `_logs_buffer` (200) | `node/agent.py` | Yes | Bounded `deque` |

## Core Enums & Pydantic Models

- **`TaskStatus`**: `pending`, `scheduled`, `running`, `completed`, `failed`, `retrying`, `cancelled`, `dlq` (`is_terminal()` = `completed|failed|cancelled|dlq`).
- **`NodeStatus`**: `online`, `degraded`, `draining`, `maintenance`, `offline`.
- **`SchedulerMode`**: `round_robin`, `least_loaded`, `highest_bid`, `adaptive`.
- **`OffloadPolicy`**: `local_only`, `wireless_allowed`, `remote_allowed`.
- **`UserRole`**: `super_admin`, `orchestrator_operator`, `worker_operator`, `viewer`.
- **`MessageType`** (23): `register_node`, `register_ack`, `heartbeat`, `telemetry`, `task_offer`, `task_bid`, `task_assignment`, `task_accepted`, `task_rejected`, `task_started`, `task_progress`, `task_checkpoint`, `task_completed`, `task_failed`, `task_cancel`, `task_cancelled`, `node_drain`, `node_resume`, `ping`, `pong`, `discovery_beacon`, `binary_payload_chunk`, `error`.
- **`Task`**: `id` (`task_<12 hex>`), `idempotency_key`, `task_type`, `payload`, `priority`, `status`, `created_at`, `updated_at`, `scheduled_at`, `repeat_every_seconds`, `timeout_seconds`, `assigned_node_id`, `current_attempt`, `current_attempt_id` (`{id}-A{n}`), `active_lease` (`TaskLease`), `requires_gpu`, `required_memory_mb`, `required_capabilities`, `preferred_capabilities`, `offload_policy`, `binary_meta` (`BinaryPayloadMeta`), `retry_policy` (`RetryPolicy`), `retry_count`, `error_message`, `progress` (`0..1`), `latest_checkpoint` (`CheckpointData`), `result` (`TaskResult`), `metadata`.
- **`NodeProfile`**: `id`, `status`, `capabilities` (`NodeCapabilities`: CPU/RAM/GPU/OS/arch/handlers/tags/models_loaded/supported_models/model_readiness/is_local), `telemetry` (`NodeTelemetry`: cpu%/ram%/gpu%/active_tasks/rtt_ms_ewma/upload_mbps_ewma/download_mbps_ewma), `first_seen`, `last_heartbeat`, `last_telemetry`, `base_score`, `performance_multiplier`, `drr_deficit`, `total_assigned`, `total_completed`, `total_failed`, `metadata`, `@property effective_score`.

## Wire Protocols (JSON Envelope, `TMCH` Binary Frame, UDP Discovery)

### 1. JSON WebSocket Envelope (`ProtocolMessage`, version `"v1"`)
```json
{
  "protocol_version": "v1",
  "message_id": "<uuid4>",
  "message_type": "task_assignment",
  "node_id": "node-alpha",
  "timestamp": "2026-12-22T13:30:00+00:00",
  "sequence_number": 42,
  "signature": "<hmac-sha256 hex or null>",
  "payload": { "...": "untyped dict" }
}
```
Signed string (`hmac_auth.py`): `protocol_version|message_id|message_type|node_id|timestamp|seq_or_0|sorted_compact_json_payload` (pipe delimiter is unescaped!).

### 2. Custom `TMCH` Binary Chunk Frame (`binary_protocol.py`)
Fixed **48-byte big-endian header** (`struct.pack(">4s36sII", ...)`), followed by raw payload chunk (default `65,536` bytes):
- Bytes `0..3`: Magic `b"TMCH"` (4 bytes)
- Bytes `4..39`: `task_id` UTF-8, right-padded with spaces/nulls (36 bytes — slices mid-UTF8 if >36 bytes!)
- Bytes `40..43`: `chunk_index` uint32
- Bytes `44..47`: `total_chunks` uint32
- Bytes `48..N`: Raw chunk bytes (no per-chunk checksum or HMAC!)

### 3. UDP Broadcast Discovery (port `37020`)
- Client broadcasts `{"type": "TASKMESH_DISCOVER", ...}` to `("<broadcast>", 37020)`.
- Worker replies directly to sender with `{"type": "TASKMESH_ANNOUNCE", "node_id": ..., "hostname": ..., "ip_address": ..., "port": ..., "capabilities": ..., "models_loaded": ..., "current_status": ..., "timestamp": ...}` (cached once at startup — stale!).

---

## Orchestrator REST & WebSocket API Reference (55 Endpoints)

Auth accepts `Authorization: Bearer <token>` **OR** `?token=<token>` query param. Sending `join_token` grants synthetic `SUPER_ADMIN`. All defined in `taskmesh/orchestrator/server.py`.

| # | Method | Path | Auth / Permission | Input | Output / Notes |
|---:|---|---|---|---|---|
| 1 | `POST` | `/v1/auth/login` | None | `{username, password}` | `{user, token, permissions}` (`["*"]` for super_admin) |
| 2 | `POST` | `/v1/auth/logout` | Optional Bearer header | Header only (ignores `?token=`) | `{status: "logged_out"}` |
| 3 | `GET` | `/v1/auth/me` | Any valid token / join_token | — | `{user, permissions}` |
| 4 | `GET` | `/v1/auth/permissions` | **None** | — | Full `PERMISSIONS_MAP` |
| 5 | `GET` | `/v1/users` | `users.view` | — | `List[User]` |
| 6 | `POST` | `/v1/users` | `users.manage` | `UserCreate` | `User` (`201`) |
| 7 | `PATCH` | `/v1/users/{username}` | `users.manage` | `UserUpdate` | `User` *(bug: no session revoke on role/scope change)* |
| 8 | `DELETE` | `/v1/users/{username}` | `users.manage` | Blocks `"admin"` | `{status: "deleted", username}` |
| 9 | `GET` | `/v1/audit/logs` | `audit.view` | `actor`, `action`, `result`, `limit` (1–500) | `List[AuditEvent]` |
| 10 | `GET` | `/v1/system/logs` | `logs.view` | `level`, `source`, `search`, `limit` (1–1000) | `List[SystemLogEntry]` *(always `[]`!)* |
| 11 | `GET` | `/v1/tasks/supported-handlers` | `tasks.view` | — | `{supported_handlers, online_nodes_count}` |
| 12 | `POST` | `/v1/tasks` | `tasks.submit` | `TaskCreate` JSON | `Task` (`201`) |
| 13 | `POST` | `/v1/tasks/binary` | `tasks.submit` | Multipart (`file`/`image` + fields) or raw bytes; query `task_type`, `model`, `priority`, `offload_policy`, `requires_gpu` | `Task` (`201`, <=25MB, cv2 decode 16–8192px) |
| 14 | `POST` | `/v1/tasks/{task_id}/artifacts/annotated-image` | `X-Node-Token` == `join_token` OR `tasks.submit` | Raw body + optional `X-Artifact-ID` | `{status, artifact_id, size_bytes}` *(no size/format check, overwrite bug!)* |
| 15 | `GET` | `/v1/tasks/{task_id}/input-image` | `tasks.view` | — | Raw image bytes |
| 16 | `GET` | `/v1/tasks/{task_id}/annotated-image` | `tasks.view` | — | Raw bytes (hardcoded `image/jpeg`) |
| 17 | `GET` | `/v1/artifacts/{artifact_id}` | `tasks.view` | — | Raw bytes (hardcoded `image/jpeg`) |
| 18 | `GET` | `/v1/tasks/{task_id}/payload` | `tasks.view` | — | Raw input bytes (dup of `/input-image`) |
| 19 | `GET` | `/v1/tasks` | `tasks.view` | `status`, `limit` (1–1000) | `List[Task]` |
| 20 | `GET` | `/v1/tasks/{task_id}` | `tasks.view` | — | `Task` |
| 21 | `POST` | `/v1/tasks/{task_id}/cancel` | `tasks.cancel` | Query `reason` | `Task` |
| 22 | `POST` | `/v1/tasks/{task_id}/retry` | `tasks.retry` | — | `Task` |
| 23 | `GET` | `/v1/nodes` | `nodes.view` | `status` | `List[NodeProfile]` |
| 24 | `GET` | `/v1/nodes/{node_id}` | `nodes.view` | — | `NodeProfile` |
| 25 | `POST` | `/v1/nodes/{node_id}/drain` | `nodes.manage` | — | `{status: "draining", node_id}` |
| 26 | `GET` | `/health` | None | — | `{status: "ok"}` |
| 27 | `GET` | `/v1/cluster/health` | `cluster.view` | — | `ClusterHealthResponse` *(missing `dispatch_paused`!)* |
| 28 | `GET` | `/v1/scheduler/status` | `scheduler.view` | — | Mode, fairness CV, wireless metrics, MWU/RL info |
| 29 | `GET` | `/v1/scheduler/decisions` | `scheduler.view` | `limit` (1–200) | `List[SchedulerDecision]` |
| 30 | `GET` | `/v1/scheduler/diagnostics` | `scheduler.view` | — | Read-only snapshot + dummy task breakdown |
| 31 | `POST` | `/v1/scheduler/mode` | `scheduler.configure` | `{mode}` | `{status: "switched", new_mode}` |
| 32 | `POST` | `/v1/scheduler/toggles` | `scheduler.configure` | `{toggles: {...}}` | `{status: "updated", toggles}` |
| 33 | `GET` | `/v1/cluster/dispatch/status` | `cluster.view` | — | `{dispatch_paused: bool}` |
| 34 | `POST` | `/v1/cluster/dispatch/pause` | `cluster.manage` | — | `{status: "paused", dispatch_paused: true}` |
| 35 | `POST` | `/v1/cluster/dispatch/resume` | `cluster.manage` | — | `{status: "resumed", dispatch_paused: false}` |
| 36 | `POST` | `/v1/nodes/{node_id}/resume` | `nodes.manage` | — | `{status: "online", node_id}` |
| 37 | `POST` | `/v1/nodes/{node_id}/maintenance` | `nodes.manage` | `{maintenance: bool}` | `{status, node_id}` |
| 38 | `DELETE` | `/v1/nodes/{node_id}` | `nodes.manage` | Query `force=False` | `{status: "removed", node_id}` *(dead dup lines 667–674)* |
| 39 | `GET` | `/v1/nodes/{node_id}/tasks` | `tasks.view` | `limit` (1–200) | `List[Task]` |
| 40 | `GET` | `/v1/system/config` | `system.view` | — | Safe subset of `OrchestratorConfig` |
| 41 | `PATCH` | `/v1/system/config` | `system.configure` | `{updates: {...}}` | `{key: float}` *(doesn't propagate learner params!)* |
| 42 | `GET` | `/v1/system/health/detailed` | `health.view` | — | Detailed health dict *(no active UI calls it)* |
| 43 | `GET` | `/v1/worker/{node_id}/overview` | `worker.view` + node scope | — | Legacy worker overview *(hardcoded `queued_tasks: 0`)* |
| 44 | `GET` | `/v1/worker/{node_id}/hardware` | `worker.view` + node scope | — | Legacy worker hardware |
| 45 | `GET` | `/v1/worker/{node_id}/tasks` | `worker.view` + node scope | — | Legacy worker tasks |
| 46 | `GET` | `/v1/worker/{node_id}/pool` | `worker.view` + node scope | — | Legacy worker pool |
| 47 | `GET` | `/v1/worker/{node_id}/network` | `worker.view` + node scope | — | Legacy worker network |
| 48 | `GET` | `/v1/dlq` | `dlq.view` | — | `List[DLQItem]` |
| 49 | `POST` | `/v1/dlq/{task_id}/recover` | `dlq.manage` | — | `Task` |
| 50 | `GET` | `/v1/standby/snapshot` | `recovery.view` | — | Full cluster snapshot JSON |
| 51 | `GET` | `/v1/standby/status` | `recovery.view` | — | `{standby_mode, primary_url, snapshot_interval_seconds}` |
| 52 | `POST` | `/v1/standby/promote` | `recovery.manage` | — | `{status: "promoted", role: "primary"}` |
| 53 | `WS` | `/v1/ws/nodes` | `REGISTER_NODE` token + optional HMAC | JSON `ProtocolMessage` + binary `TMCH` | `REGISTER_ACK` (unsigned) + task/control stream |
| 54 | `WS` | `/v1/ws/dashboard` | `cluster.view` (`?token=`, Bearer, or subprotocol) | `"ping"` -> `"pong"` | `initial_sync` + live `DashboardEventHub` stream |
| 55 | `GET` | `/` *(plus `/static`, `/assets`)* | None | — | `taskmesh/orchestrator/static/index.html` |

---

## Worker Agent Console API Reference (17 Endpoints)

All defined in `taskmesh/node/console_server.py`. Zero WebSocket endpoints exist. Mutations have a global 30/min rate limit, Host/Origin middleware (with hardcoded `testserver`/`http://test` bypasses!), and require `X-Worker-Token` / `Bearer`.

| # | Method | Path | Auth | Notes |
|---:|---|---|---|---|
| 1 | `GET` | `/api/worker/overview` | **None** | Calls `collect_telemetry()` live (disrupts `psutil` window!) |
| 2 | `GET` | `/api/worker/hardware` | **None** | Probed hardware vs registered capabilities |
| 3 | `GET` | `/api/worker/tasks` | **None** | Active + last 25 completed + last 25 failed |
| 4 | `GET` | `/api/worker/tasks/{task_id}` | **None** | Linear scan of `_task_history` |
| 5 | `GET` | `/api/worker/pool` | **None** | Concurrency, slots, handlers, `paused_assignments` |
| 6 | `GET` | `/api/worker/network` | **None** | URLs, WS state, RTT/BW EWMA (claims `WSS` even on `ws://`) |
| 7 | `GET` | `/api/worker/logs` | **None** | Query `limit=100`, `severity` — **BUG: returns OLDEST logs (`logs[:limit]`)!** |
| 8 | `POST` | `/api/worker/drain` | `X-Worker-Token` | Sets `DRAINING` *(doesn't clear `_maintenance_mode` or notify orchestrator)* |
| 9 | `POST` | `/api/worker/resume` | `X-Worker-Token` | Sets `ONLINE`, clears maintenance & pause |
| 10 | `POST` | `/api/worker/maintenance` | `X-Worker-Token` | `{maintenance: bool}` — *ignored by `agent.py`!* |
| 11 | `POST` | `/api/worker/concurrency` | `X-Worker-Token` | `{concurrency: 1..64}` — *swaps semaphore mid-flight; doesn't resize thread pool!* |
| 12 | `POST` | `/api/worker/pause_assignments` | `X-Worker-Token` | Blind toggle — *ignored by `agent.py`!* |
| 13 | `GET` | `/api/worker/identity` | **None** | **Leaks `console_token` to loopback (`127.0.0.1`, `::1`, `testclient`)!** |
| 14 | `GET` | `/api/worker/tasks/{task_id}/input-image` | **None** | Raw bytes (hardcoded `image/jpeg`) |
| 15 | `GET` | `/api/worker/tasks/{task_id}/annotated-image` | **None** | Raw bytes (hardcoded `image/jpeg`) |
| 16 | `GET` | `/api/worker/artifacts/{artifact_id}` | **None** | Raw bytes (hardcoded `image/jpeg`) |
| 17 | `GET` | `/` *(plus `/static`, `/assets`)* | **None** | Serves `taskmesh/node/static/index.html` *(falls back to Orchestrator UI if missing!)* |

---

## CLI Commands Reference

### 1. `taskmesh` / `taskmesh-server` (`taskmesh/orchestrator/main.py`)
Also routes `taskmesh node ...` -> `node/main.py` and `taskmesh cluster ...` -> `cluster/dev_cluster.py`.
Flags: `--host`, `--port`, `--mode {adaptive,round_robin,least_loaded,highest_bid}`, `--token`, `--db`, `--standby`, `--primary-url`, `--snapshot-interval`, `--secure`, `--heartbeat-interval`, `--node-timeout`, `--lease-seconds`.

### 2. `taskmesh-node` (`taskmesh/node/main.py`)
Flags: `--node-id`, `--url` / `--orchestrator`, `--token`, `--workers`, `--tags`, `--standby-url`, `--secure`, `--local`, `--lan-ip`, `--no-discovery`, `--heartbeat-interval`, `--telemetry-interval`, `--console-port`, `--console-host`, `--model-cache-dir`.

### 3. `taskmesh-cluster` (`taskmesh/cluster/dev_cluster.py`)
Flags: `--nodes` (default `3`), `--port` (default `8000`).

### 4. `taskmeshctl` (`taskmesh/cli/main.py`)
Global: `--url` (default `http://127.0.0.1:8000`), `--token` (**BUG: parsed and ignored!** — set `TASKMESH_TOKEN` or `TASKMESH_JOIN_TOKEN` env var instead).
- `task submit --type <T> [--payload '{}'] [--priority 0] [--policy wireless_allowed] [--gpu]`
- `task submit-image --image <PATH> [--model yolov8n] [--priority 5] [--local-only] [--policy wireless_allowed] [--gpu]`
- `task get <task_id>` | `task list` | `task cancel <task_id>` | `task retry <task_id>`
- `node list` | `node inspect <node_id>` | `node drain <node_id>` | `node discover [--timeout 2.0]` | `node connect <target>` *(prints helper text)*
- `discover [--timeout 2.0]`
- `cluster health`
- `scheduler status` | `scheduler decisions`
- `dlq list` | `dlq recover <task_id>`

### 5. Model Provisioner (`python -m taskmesh.node.model_provisioner`)
Flags: `--model` (default `yolov8n`), `--cache-dir`, `--force` (**BUG: parsed and ignored!**).

---

# Chapter 5: Configuration, Secrets & Operations

## Complete Environment Variable Reference

| Variable | Default | Where Read | Purpose & What Breaks If Missing / Malformed |
|---|---|---|---|
| `TASKMESH_HOST` | `"0.0.0.0"` | `core/config.py` | Orchestrator bind address (`0.0.0.0` exposes to LAN!). |
| `TASKMESH_PORT` | `8000` | `core/config.py` | Orchestrator port. Non-int crashes startup (`ValueError`). |
| `TASKMESH_JOIN_TOKEN` | `"default-mesh-secret"` | `core/config.py`, `cli/main.py` | Shared secret for node registration, standby sync, artifact upload, AND **full `SUPER_ADMIN` API access**. If missing, uses weak public default! |
| `TASKMESH_TOKEN` | `""` | `cli/main.py` | Bearer token for `taskmeshctl` (falls back to `TASKMESH_JOIN_TOKEN`, then `"default-mesh-secret"`). |
| `TASKMESH_DATA_DIR` | `"./data"` | `core/config.py` | Data directory field (mostly unused; artifacts hardcode `.taskmesh/artifacts`). |
| `TASKMESH_DB_URL` | `"sqlite:///./taskmesh.db"` | `core/config.py` | SQLite DB path string (stripped of `sqlite:///`). |
| `TASKMESH_HEARTBEAT_INTERVAL` | `3.0` | `core/config.py` | Heartbeat/health-check loop period (s). Non-float crashes startup. |
| `TASKMESH_NODE_TIMEOUT` | `9.0` | `core/config.py` | Seconds before silent node is marked `OFFLINE`. |
| `TASKMESH_LEASE_SECONDS` | `30.0` | `core/config.py` | Task attempt lease expiry duration (s). |
| `TASKMESH_SCHEDULER_POLL` | `0.5` | `core/config.py` | Dispatch loop dequeue wait timeout (s). |
| `TASKMESH_SCHEDULER_MODE` | `"adaptive"` | `core/config.py` | Initial scheduler mode. Invalid enum crashes startup (`ValueError`). |
| `TASKMESH_EWMA_ALPHA` | `0.2` | `core/config.py` | EWMA smoothing factor (note: `PATCH /v1/system/config` doesn't propagate it!). |
| `TASKMESH_MWU_ETA` | `0.1` | `core/config.py` | MWU learning rate (not propagated dynamically). |
| `TASKMESH_RL_LR` | `0.1` | `core/config.py` | Q-learning / bandit learning rate. |
| `TASKMESH_RL_GAMMA` | `0.9` | `core/config.py` | Discount factor (**unused** because `next_state=None`). |
| `TASKMESH_RL_EPSILON` | `0.15` | `core/config.py` | Initial exploration rate (not propagated dynamically). |
| `TASKMESH_STANDBY_MODE` | `"false"` | `core/config.py` | Run orchestrator as passive standby. |
| `TASKMESH_PRIMARY_URL` | `None` | `core/config.py` | Primary URL polled by standby. |
| `TASKMESH_SNAPSHOT_INTERVAL` | `5.0` | `core/config.py` | Standby snapshot poll interval (s). |
| `TASKMESH_SECURE_MODE` | `"false"` | `core/config.py` | Enables HMAC signing & replay checks on WS JSON messages. Off by default! |
| `TASKMESH_MAX_PAYLOAD_SIZE` | `52428800` (50 MiB) | `core/config.py` | Max binary payload size in store/assembler (note `/v1/tasks/binary` caps at 25 MB). |
| `TASKMESH_CHUNK_SIZE` | `65536` (64 KiB) | `core/config.py` | `TMCH` binary chunk size. |
| `TASKMESH_ENABLE_DISCOVERY` | `"true"` | `core/config.py` | Enables UDP discovery advertiser on node. |
| `TASKMESH_DISCOVERY_PORT` | `37020` | `core/config.py` | UDP discovery port. |
| `TASKMESH_ENABLE_LOCAL_EXEC` | `"true"` | `core/config.py` | Orchestrator flag (not actively enforced in runtime). |
| `TASKMESH_NODE_ID` | `f"node-{os.getpid()}"` | `core/config.py` | Worker ID (PID collides across containers/hosts!). |
| `TASKMESH_ORCHESTRATOR_URL` | `"ws://127.0.0.1:8000/v1/ws/nodes"` | `core/config.py` | Primary WS URL for node agent. |
| `TASKMESH_STANDBY_URL` | `None` | `core/config.py` | Optional failover WS URL for node agent. |
| `TASKMESH_WORKERS` | `4` | `core/config.py` | Concurrency slots & `ThreadPoolExecutor` size. |
| `TASKMESH_TELEMETRY_INTERVAL` | `5.0` | `core/config.py` | Telemetry push interval (s). |
| `TASKMESH_TAGS` | `"cpu,general"` | `core/config.py` | Comma-separated capability tags. |
| `TASKMESH_MODEL_CACHE_DIR` | `None` (`~/.taskmesh/models`) | `core/config.py`, `model_provisioner.py` | Local YOLO `.pt` cache folder. |
| `TASKMESH_IS_LOCAL` | `"false"` | `core/config.py` | Marks node as co-located with orchestrator (`LOCAL_ONLY` eligible). |
| `TASKMESH_LAN_IP` | `None` | `core/config.py` | Advertised LAN IP override. |
| `TASKMESH_LAN_PORT` | `0` (`None`) | `core/config.py` | Advertised LAN port. Empty string `""` crashes `int()`! |
| `TASKMESH_CONSOLE_HOST` | `"127.0.0.1"` | `core/config.py` | Worker Console bind host (`0.0.0.0` disables Host header check!). |
| `TASKMESH_CONSOLE_PORT` | `0` (`None`) | `core/config.py` | Worker Console port (`None` disables console). Empty string crashes `int()`! |
| `TASKMESH_CORS_ORIGINS` | `localhost/127.0.0.1:5173,5174,{port}` | `orchestrator/server.py` | Comma-separated allowed CORS origins for Orchestrator. |
| `TASKMESH_WORKER_CORS_ORIGINS` | `localhost/127.0.0.1:5174,8081,{port}` | `node/console_server.py` | Comma-separated allowed CORS origins for Worker Console. |
| `TASKMESH_TOKEN_SECRET` | `secrets.token_hex(32)` | `security/auth.py` | **DEAD CODE** — read into `self.token_secret` and never used! |
| `TASKMESH_ADMIN_PASSWORD` | random (saved to `.admin_bootstrap_secret`) | `security/auth.py` | Initial `admin` password (only used when DB has no `admin` user yet). |
| `TASKMESH_DEMO_ACCOUNTS` | `"false"` | `security/auth.py` | If `"true"` on fresh DB, seeds `operator` and `viewer` accounts. |
| `TASKMESH_OPERATOR_PASSWORD` | `"operator123"` | `security/auth.py` | Password for seeded demo `operator`. |
| `TASKMESH_VIEWER_PASSWORD` | `"viewer123"` | `security/auth.py` | Password for seeded demo `viewer`. |

## How to Run Locally, Test, Build & Deploy

### 1. Install Dependencies
```powershell
# Backend (editable install with AI + test extras)
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[ai,test]"

# Frontend (both Orchestrator and Worker SPAs)
cd frontend
npm install
cd ..
```

### 2. Run Locally (Production-Built UIs)
```powershell
# Set secrets first (avoid default-mesh-secret and random hidden admin password!)
$env:TASKMESH_JOIN_TOKEN = "change-me-strong-secret"
$env:TASKMESH_ADMIN_PASSWORD = "change-me-admin-pw"

# Terminal 1: Start Orchestrator (serves built UI on http://127.0.0.1:8000/)
taskmesh-server --host 127.0.0.1 --port 8000 --mode adaptive --secure

# Terminal 2: Start Worker Alpha with embedded Worker Console on http://127.0.0.1:8081/
taskmesh-node --node-id node-alpha --url ws://127.0.0.1:8000/v1/ws/nodes `
  --workers 4 --console-port 8081 --local --secure --token $env:TASKMESH_JOIN_TOKEN

# Terminal 3 (optional): Start Worker Beta on a second machine or port 8082
taskmesh-node --node-id node-beta --url ws://<ORCH_LAN_IP>:8000/v1/ws/nodes `
  --workers 4 --console-port 8082 --secure --token $env:TASKMESH_JOIN_TOKEN
```
*(Shortcut: `taskmesh-cluster --nodes 3 --port 8000` spawns 1 orchestrator + 3 local nodes, though without `--secure`, `--token`, or `--console-port`.)*

### 3. Build & Run Frontend Dev Servers
```powershell
cd frontend
npm run build            # Builds BOTH apps into taskmesh/orchestrator/static & taskmesh/node/static
npm run dev:orchestrator # Vite dev server :5173 (proxies /v1 -> :8000)
npm run dev:worker       # Vite dev server :5174 (proxies /api/worker -> :8081)
npm run lint             # Runs oxlint
```
*(Remember: `emptyOutDir: false` leaves old hashed assets behind in `taskmesh/*/static/assets/`, and `tsc` currently only checks dead `frontend/src/`.)*

### 4. Run Tests
```powershell
# Safe offline/unit + process integration tests (excludes live-server & pinned-YOLO tests):
pytest --ignore=tests/test_five_million_cpu_task.py --ignore=tests/test_real_yolo_color_analysis.py

# Full test suite (test_five_million_cpu_task.py REQUIRES live :8000/:8081/:8082 with admin/admin123!):
pytest
```

### 5. Use `taskmeshctl` CLI
```powershell
# NOTE: Always use env var — the --token CLI flag is currently ignored!
$env:TASKMESH_TOKEN = $env:TASKMESH_JOIN_TOKEN
taskmeshctl cluster health
taskmeshctl node list
taskmeshctl discover --timeout 2.0
taskmeshctl task submit --type cpu_test --payload '{"iterations": 50000}' --priority 5
taskmeshctl task submit-image --image input_image.jpg --model yolov8n --priority 10
```

### 6. Deployment Reality Check
**There is NO `Dockerfile`, `docker-compose.yml`, CI/CD workflow, systemd unit, or TLS/HTTPS setup in this repo.** Before deploying anywhere beyond a trusted LAN, you would need a reverse proxy terminating HTTPS/WSS, removal of hardcoded credentials and auto-login, proper secret management, persistent storage for DLQ/checkpoints/idempotency/artifacts, and cleanup of the `static/` assets and CORS origins.

---

# Chapter 6: The "Vibecode Audit" (What to Watch Out For)

## Dead Code, Duplicates & Leftovers

- **Entire unrelated project in root:** `build.py` (1,608 lines), `prompt_spec.txt`, `Adaptive_Distributed_AI_Inference_Seminar.pptx`, `.pdf`, and all 30 PNGs in `slides_png/`.
- **Abandoned duplicate frontend (`frontend/src/`):** All 33 TS/TSX files + `App.css`, `index.css`, `assets/*`, root `vite.config.ts`, and root `index.html`. Still erroneously checked by `tsconfig.app.json`.
- **Dead legacy vanilla JS dashboard:** `taskmesh/orchestrator/static/js/app.js` (391 lines) and `static/css/style.css` (564 lines).
- **35 orphaned Vite build artifacts:** 24 unused files in `taskmesh/orchestrator/static/assets/` + 11 unused files in `taskmesh/node/static/assets/` (caused by `emptyOutDir: false`).
- **One-off demo & screenshot scripts:** `run_beta_task.py`, `submit_beta_binary.py`, `run_visual_check.py`, `scripts/capture_multi_worker_screenshots.py`, `scripts/capture_production_verification.py`, `scripts/capture_remaining_screenshots.py` (redundant dup!), `beta_task_result.json`, `beta_real_task_result.json`.
- **Dead Python code inside `taskmesh/`:**
  - `AuthManager.token_secret` / `TASKMESH_TOKEN_SECRET` (read, never used)
  - `DashboardEventHub.log()` and `_last_heartbeat_broadcast` (zero callers; `/v1/system/logs` always `[]`)
  - `OrchestratorRuntime._running_attempts` (write-only memory leak)
  - `DELETE /v1/nodes/{node_id}` lines `667–674` (unreachable duplicate code)
  - `DRRFairnessManager.update_quantum_and_deficits()` & `select_fair_node()` (zero callers)
  - `NetworkEstimator.compare_local_vs_remote()`, `record_transfer_failure()`, and `self._lock` (zero callers/uses)
  - `NodeAgent._warmup_model()` (zero callers) and dead `except` around `_upload_annotated_artifact()`
  - `console_server.py` WebSocket imports & docstring (zero WS routes)
  - `model_provisioner.py` `--force` CLI flag (parsed, ignored)
  - `cli/main.py` `--token` CLI flag (parsed, ignored)
  - `benchmarks/experiment_runner.py` scenario `H_wireless_cost` (never run)
  - `GET /v1/system/health/detailed` & `/v1/worker/{node_id}/*` (only called by dead legacy `frontend/src/`)
- **Unused UI elements & dead buttons:** `Header.tsx` Bell & Settings icons, `WorkerHeader.tsx` Bell & Settings icons, `SchedulingEngine.tsx` fetched `diagnostics`, `Overview.tsx` `onOpenLogin`/`can` permissions.

---

## Fragile, Buggy, Dishonest & Security-Critical Areas

### 🚨 Critical Security Risks
1. **Path traversal → arbitrary `.pt` pickle RCE:** `ai_inference.py` forwards unsanitized `model` and `node_id` from task payloads straight into `model_provisioner.py` (`os.path.join` + `YOLO()` -> `torch.load` pickle execution). `yolov8s` and arbitrary model names have no SHA-256 verification.
2. **Hardcoded `admin` / `admin123` auto-login:** Both `AuthContext.tsx` and `App.tsx` silently log in with hardcoded admin credentials on mount, on expired token, and immediately after Sign Out.
3. **Static `join_token` == `SUPER_ADMIN` with non-constant-time `==`:** Default is `"default-mesh-secret"`. Tokens also accepted via `?token=` query string (logged in proxies/browser history).
4. **Unsigned tokens + stale RBAC on demotion:** `AuthManager.update_user()` doesn't revoke sessions when `role` or `node_scope` changes, and RAM `_active_sessions` bypasses cross-process revocation.
5. **Worker Console holes:** All GET endpoints unauthenticated; hardcoded `testserver` / `test` / `http://test` / `testclient` bypasses left in production; loopback `console_token` leak readable from CORS-allowed origins `5174`/`8081`; IPv6 Host parsing bug; binding `0.0.0.0` disables Host checks.
6. **Artifact upload overwrite:** `POST /v1/tasks/{id}/artifacts/annotated-image` has no size/type validation and accepts arbitrary `X-Artifact-ID` overwriting any stored artifact.
7. **Unbounded DoS vectors:** `cpu_test`/`sleep`/`benchmark` have no upper bounds on uncancellable threads; synthetic `ai_inference` allocates unclamped tensor sizes; `ChunkAssembler` lacks locking/TTL/index validation; `_seen_message_ids`, `_decisions`, `_artifacts`, `IdempotencyStore`, `CheckpointManager`, `DLQManager` leak memory indefinitely.

### 💥 Showstopper Correctness Bugs
1. **`NodeRegistry.get_node()` returns `model_copy()`** → every update to `total_completed`, `total_failed`, and EWMA `performance_multiplier` in `runtime.py` is silently thrown away!
2. **Missing `import datetime` in `agent.py:345`** → `NameError` swallowed by `except Exception: pass` → `rtt_ms_ewma` permanently `0.0`!
3. **`ClusterNodes.tsx:132` crashes** calling non-existent `api.setNodeMaintenance()`.
4. **Frontend RBAC colon-vs-dot mismatch** (`tasks:submit` vs `tasks.submit`) breaks ALL non-admin roles.
5. **WS `/v1/ws/nodes` reconnect race** unconditionally marks a reconnected node `OFFLINE` and re-queues its live tasks.
6. **`console_server.py` bugs:** `/api/worker/logs` returns oldest logs (`logs[:limit]`); `agent.py` ignores `_paused_assignments` & `MAINTENANCE`; concurrency resize swaps semaphore mid-flight without resizing thread pool.
7. **`SubmitTaskModal.tsx` ignores `timeoutSeconds`** after validating it; **`Overview.tsx` reads missing `dispatch_paused`**; **`taskmeshctl --token` is ignored**.
8. **`PATCH /v1/system/config` never propagates** `ewma_alpha`/`mwu_eta`/`rl_epsilon` to live learners.
9. **Cancelled tasks get resurrected** by `_delayed_tasks_loop` and retry `delayed_requeue()`.
10. **Restart loses** `RETRYING`, `SCHEDULED`, DLQ, checkpoints, and idempotency keys.

### 🎭 Fabricated Data & Misleading Claims
1. **`ai_inference.py:353–385`** fabricates fake **`"car"`** detections (`0.942`/`0.885` conf) when YOLO fails!
2. **`hardware.py:82`** hardcodes **`gpu_p = 10.0`**; **`hardware.py:95`** fakes **`2.5 ms`** latency; **`hardware.py:58`** lies **`models_loaded=["yolov8n"]`**.
3. **`WorkloadResults.tsx`** fakes **`'1 Car'`** (when 0 detections) and **`'3000 × 3000 px'`**; **`TaskDetailsDrawer.tsx`** fakes **`'810 × 1080'`** and **`'Sum: 100.0%'`**.
4. **`WorkerHeader`/`WorkerOverview`** hardcode **`ONLINE`** badge and fallback hostname **`'Ella'`**.
5. **`BottomFeaturePanels.tsx`** uses an invented health score capping at `98.7%`; **`ClusterResourceUtilization.tsx`** fabricates 7 historical points; **`RecoveryHA.tsx`** falsely shows `"ACTIVE PRIMARY"` when status fetch fails.
6. **Algorithm & benchmark hype:** `QLearningScheduler` is a stateless bandit (`next_state=None`, `gamma` unused); `contract_net.py` is centralized and exceeds `[0,1]`; upload Mbps times local WS buffer writes; heartbeat "RTT" measures clock skew; `reconciliation_results.json` proved disabling RL & MWU is **44% faster** with identical allocation!

### 🎨 Broken UI Styling & Build Hygiene
- **8 of 14 Orchestrator pages** use Tailwind classes with **no Tailwind installed**, breaking layouts and turning modals into inline blocks.
- **`tsconfig.app.json` only checks dead `frontend/src/`**, hiding 4 missing `@shared/types` interfaces and prop/field mismatches across the active apps.
- **`emptyOutDir: false`** piles up stale assets; missing `public/` in `apps/*` causes `/favicon.svg` 404s; missing CSS variables (`--accent-green`, `--accent-purple`, `--bg-card`) and classes (`.data-table*`, `.stat-*`, `.btn-danger`, etc.) across `shared/styles/theme.css`.

---

## Recommended First Fixes (Top 5)

1. **Fix the silent data-corruption & crash bugs (1–2 hours, huge payoff):**
   - Add an atomic `registry.record_task_outcome(node_id, success, new_multiplier)` mutating `self._nodes[node_id]` under lock (eliminates the `model_copy()` bug across EWMA, fairness CV, and bidding reliability).
   - Add `from datetime import datetime, timezone` in `taskmesh/node/agent.py` (fixes RTT measurement immediately) and delete the fake `"car"` Canny fallback in `ai_inference.py` and fake `gpu_p = 10.0` in `hardware.py`.
   - Fix `ClusterNodes.tsx` (`api.setMaintenance(node.id, true)`), `console_server.py` (`logs[-limit:]` + remove `testserver`/`testclient` bypasses), `agent.py` (check `_paused_assignments` and `MAINTENANCE`), and `cli/main.py` (pass `args.token` into `get_client()`).

2. **Close the critical security holes before exposing to any network:**
   - Remove the hardcoded `admin`/`admin123` auto-login from `AuthContext.tsx` and `App.tsx`, and unify all frontend `can(...)` strings to dot notation matching `PERMISSIONS_MAP`.
   - Restrict `ModelProvisioner` `model_name` to an explicit allowlist (with mandatory SHA-256 for every model, including `yolov8s`) and sanitize `node_id` paths to kill the `.pt` pickle RCE.
   - Replace static `join_token == SUPER_ADMIN` with a distinct node-only credential, compare with `hmac.compare_digest`, stop accepting `?token=` in query strings, revoke sessions on `role`/`node_scope` updates, and either sign tokens using `TASKMESH_TOKEN_SECRET` or remove the dead variable.

3. **Fix the Frontend Build, Styling & Typecheck:**
   - Delete dead `frontend/src/`, root `vite.config.ts`/`index.html`, `static/js/app.js`, `static/css/style.css`, and turn on `emptyOutDir: true` (wipes all 35 orphaned assets).
   - Update `tsconfig.app.json` to include `apps/` and `shared/`, add `@shared/*` path mapping, add the 4 missing `Worker*` types in `shared/types/index.ts`, and wire `npm run typecheck`.
   - Either install & configure Tailwind CSS properly or convert the 8 Tailwind-dependent orchestrator pages to `shared/styles/theme.css` (and add the missing CSS classes/variables).

4. **Harden Orchestrator Reliability & Lifecycle:**
   - Pass socket identity into `mark_offline(node_id, expected_ws=ws)` to eliminate the WS reconnect race.
   - Persist `DLQ`, `idempotency_keys`, `checkpoints`, and `SCHEDULED`/`RETRYING` tasks in SQLite (with WAL mode, `busy_timeout`, and proper `contextlib.closing()`).
   - Guard `delayed_requeue()` and `_delayed_tasks_loop()` against resurrecting `CANCELLED` tasks; propagate `PATCH /v1/system/config` values to live scheduler components; wire `events.log()` or remove `/v1/system/logs`; cap `_decisions`, `_seen_message_ids`, `_artifacts`, and remove duplicate `BinaryPayloadStore` keys.

5. **Clean Up Repo Noise, Honest Benchmarks & Tests:**
   - Move or delete `build.py`, `prompt_spec.txt`, `.pptx`, `.pdf`, `slides_png/`, `beta_*_result.json`, and the 3 hardcoded `scripts/capture_*.py` files.
   - Fix `benchmark_distributed.py`, `experiment_runner.py`, and `manual_wifi_test.py` (add Bearer auth, fix `rtt_ms_ewma`/`payload_size_bytes` field names, fix port collision, remove `0.05 ms` fake fallbacks), and either fix or honestly document that `QLearningScheduler` is a stateless bandit and `AdaptiveScheduler` without RL/MWU is faster.
   - Add a `pytest` marker or skip guard to `tests/test_five_million_cpu_task.py` and `monkeypatch.setenv` to `tests/test_real_yolo_color_analysis.py` so `pytest` passes cleanly out of the box.
