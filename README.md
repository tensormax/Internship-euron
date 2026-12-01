# AgentX — Multi-Agent Collaboration Framework

Specialised legal AI agents collaborating through dynamic, context-aware
workflows. Built with **Python 3.12, FastAPI, LangGraph, LangChain, and
OpenRouter** (OpenAI-compatible API).

> Educational demo only — outputs are not legal advice.

## Layout

```
app/
  main.py                 FastAPI app, lifespan startup wiring, /health
  config.py               Pydantic settings loaded from .env
  api/                    Routes (/tasks, /agents, /logs, /conversations) + schemas
  agents/                 LegalAgent base, 3 concrete agents, AgentManager
  memory/                 MemoryStore interface + pluggable backends
  llm/client.py           OpenRouter client with retry/backoff + fallback
  orchestrator/           LangGraph state, content-aware router, workflow graph
  services/task_runner.py Async submit/poll/log service
  services/history_service.py PostgreSQL chat-history persistence
  db/models.py            SQLAlchemy conversation/message tables
  core/                   Structured logging, exceptions, auth/rate limiting
scripts/                  seed_agents.py, demo.py, test_memory.py
web/                      Zero-build browser demo (HTML/CSS/JS)
tests/                    Agent, orchestrator and API tests (LLM mocked)
docker/                   Dockerfile + compose with optional Redis/Postgres
docs/                     Eight-stage build specification
```

## Quick start

```bash
uv sync                    # or: pip install -r requirements.txt
cp .env.example .env       # add OPENROUTER_API_KEY to use a real model
uvicorn app.main:app --reload
```

An empty `OPENROUTER_API_KEY` and `OPENROUTER_FALLBACK_API_KEY` run in
**offline fallback mode**: agents return deterministic placeholder analysis
instead of calling the network. This keeps the demo and the test suite usable
without credentials.

To protect against exhausted credits, add a second OpenRouter key to `.env` as
`OPENROUTER_FALLBACK_API_KEY=...`. The app always tries `OPENROUTER_API_KEY`
first and switches to the fallback automatically on authentication, credit,
rate-limit, or transient network failures. Restart the server (or recreate the
Docker container) after changing `.env`.

## LangSmith tracing (optional)

Tracing is **opt-in** because a trace records the legal prompt, uploaded document
text, and model output. Add these values to `.env` (the LangSmith key goes under
**`LANGSMITH_API_KEY`**, not an OpenRouter variable):

```dotenv
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=<your-langsmith-api-key>

# Recommended: create the agent once in LangSmith, then set BOTH values.
LANGSMITH_AGENT_ID=<your-agent-id>
LANGSMITH_AGENT_ENVIRONMENT=local   # local|development|staging|production
# LANGSMITH_ENDPOINT=https://eu.api.smith.langchain.com  # non-US accounts only
```

Restart the API/Docker container, then run one workflow. `/health` reports
`"tracing_status": "enabled"`. In LangSmith, open your agent, choose the matching
environment, and you will see an `AgentX workflow` root trace with nested
`AgentX LLM` spans containing each OpenRouter chat completion. These spans are
produced by `wrap_openai` and the `@traceable` workflow root, so direct OpenAI
SDK calls are captured too.

If you do not use agent addressing, leave `LANGSMITH_AGENT_ID` and
`LANGSMITH_AGENT_ENVIRONMENT` empty and traces go to the default project.
Do not set `LANGSMITH_PROJECT`, `LANGCHAIN_PROJECT`, or `LANGCHAIN_SESSION` while
using agent addressing — they create conflicting destinations. Offline tests
force `LANGSMITH_TRACING=false`, so the suite never sends traces.

Interactive API docs: <http://localhost:8000/docs>

## API

```bash
# Submit a task (returns immediately with a task_id)
curl -X POST http://localhost:8000/tasks \
  -H 'Content-Type: application/json' \
  -d '{"input_data": {"query": "Analyze contract X for risks"}, "metadata": {}}'

# Submit a PDF (text is extracted in memory; plain-text tasks above still work)
curl -X POST http://localhost:8000/tasks/upload \
  -F 'file=@contract.pdf;type=application/pdf' \
  -F 'query=Review this agreement for risks'

# Add pasted legal text alongside the PDF (or omit the file and use /tasks)
curl -X POST http://localhost:8000/tasks/upload \
  -F 'file=@contract.pdf;type=application/pdf' \
  -F 'document_text=The supplier shall indemnify all losses.'

# Poll the result
curl http://localhost:8000/tasks/{task_id}

# Read the full agent hand-off trace
curl http://localhost:8000/logs/{task_id}

# Chat history (requires DATABASE_URL; see below)
curl -X POST http://localhost:8000/conversations \
  -H 'Content-Type: application/json' -d '{}'
curl http://localhost:8000/conversations
curl http://localhost:8000/conversations/{conversation_id}/messages

# Attach a task to a conversation so prompt + response are persisted
curl -X POST http://localhost:8000/tasks \
  -H 'Content-Type: application/json' \
  -d '{"conversation_id":"{conversation_id}","input_data":{"query":"Analyze contract X"}}'
curl -X POST http://localhost:8000/tasks/upload \
  -F 'file=@contract.pdf;type=application/pdf' \
  -F 'query=Review this agreement' \
  -F 'conversation_id={conversation_id}'

# Registry / health
curl http://localhost:8000/agents
curl http://localhost:8000/health
```

Example completed `output_data`:

```json
{
  "contract_review": {"agent": "contract_review", "analysis": "...", "needs_risk_analysis": true},
  "risk_analysis":   {"agent": "risk_analysis", "analysis": "...", "risk_level": "high"},
  "final_answer":    "One coherent answer combining both specialist reports ..."
}
```

## Frontend (Next.js / React)

A dedicated Next.js app lives in `frontend/`. The provided workspace UI is
attached there (`frontend/app/`, `frontend/components/`, `frontend/lib/`), with
static assets in `frontend/public/` (full details in `frontend/README.md`). Run
`npm.cmd run build` there to create `frontend/out/`; FastAPI serves that static
export at `/` when it exists. The legacy zero-build demo stays available at
`/ui/`. The Docker build produces the frontend automatically. No agent,
workflow, or memory logic was changed for this integration.

The workspace is intentionally single-view: a compact left sidebar with
AI Workspace and RECENT chat history, and one clean main panel for prompts,
PDF attachments, and agent responses. Quick-start cards only fill the prompt
box; they never call separate endpoints.

The workspace's **RECENT** sidebar is now backed by the chat-history API.
Clicking a recent item loads its messages into the main chat view and highlights
it; either `+` button starts a fresh thread. Submitting a prompt or PDF creates
a conversation when needed, adds it to the top of **RECENT**, and stores the
active conversation id in `localStorage` so it survives reloads.

Attaching a PDF stages it in a compact chip above the composer showing the
filename and extraction status/page count, with an `×` button to remove it
before sending. `Enter` submits the prompt (or staged PDF) and `Shift + Enter`
adds a newline; duplicate submissions are blocked while the non-streaming
workflow runs. Assistant responses are rendered as GitHub-flavoured Markdown
(headings, lists, bold/italic, code blocks and tables) inside a width-safe chat
container.

## Chat history (PostgreSQL)

Set `DATABASE_URL` to enable persistent conversations; an empty value disables
history and leaves the existing `/tasks` endpoints and offline tests unchanged.
On startup the app creates the `conversations` and `messages` tables, and
`/health` reports `history_status` (`enabled` or `disabled`). If Postgres is
unreachable, history endpoints return `503` rather than breaking task
submission.

The API exposes:

| Endpoint | Purpose |
|---|---|
| `POST /conversations` | Create a conversation (`title`, `matter_id` optional) |
| `GET /conversations?limit=20` | Recent conversations, newest `updated_at` first |
| `GET /conversations/{id}/messages` | All messages for a conversation |

`POST /tasks` and `POST /tasks/upload` accept a top-level `conversation_id`
(legacy `metadata.conversation_id` is also supported). The user prompt is saved
immediately and the aggregated agent response plus `agent_trace` is saved when
the workflow completes. The first user message generates a concise title from
the prompt using deterministic local logic — no extra LLM call.

> Windows note: `psycopg`'s async driver needs a selector event loop. The
> Docker/WSL path works as-is; for local `uvicorn` on Windows, set
> `asyncio.WindowsSelectorEventLoopPolicy()` in your launcher before starting
> the server. Offline tests handle this automatically.

## PDF ingestion

`POST /tasks/upload` accepts a multipart `file` plus optional `query` and
`document_text` (pasted legal text). `app/ingestion/pdf.py` reads the bytes with
`io.BytesIO`, extracts text per page with pypdf, collapses whitespace, and the
endpoint appends any pasted text. The combined text is stored as the single
`document_text` value placed in the LangGraph state and each agent's prompt, so
routing and delegation use the document even when the question is short. The
`202` response includes `document` metadata (sources and character count) that
the UI uses to show extraction status. Plain-text `POST /tasks` also accepts
`input_data.document_text` for pasted-only submissions. Uploads also accept a
`conversation_id` form field, so the user turn and final response are saved in
Postgres chat history.

Clear 400 errors are returned for empty files, non-PDF data, password-protected
PDFs, unreadable files, oversized uploads (>10 MiB) and image-only/scanned PDFs
with no extractable text (those need OCR first). Plain-text `POST /tasks` is
unchanged.

With the server running, open the Next.js workspace at
**http://localhost:8000/** (and the legacy browser demo at
**http://localhost:8000/ui/**). Both accept a question and/or a PDF and show the
synthesised answer; the UI also displays saved conversations and agent
hand-offs. If `API_AUTH_TOKEN` is set, enter it in the legacy demo's "API key"
section.

You can also use the terminal demo helper:

```bash
uvicorn app.main:app --reload                       # terminal 1
python scripts/demo.py "Analyze contract X for risks"  # terminal 2
```

No server? Run the same workflow in-process:

```bash
python scripts/demo.py --local "Analyze contract X for risks"
```

If `API_AUTH_TOKEN` is set, pass it to the demo with `AGENTX_TOKEN=<token>`.

## How a task flows

1. `POST /tasks` → `TaskRunner.submit()` stores status `received`, saves the user turn to Postgres
when a `conversation_id` is supplied, and starts the
   workflow in a background task (no LLM work in the request handler).
2. `Orchestrator.run()` builds the LangGraph state and calls `select_next_agent`.
3. Each node calls a registry-resolved agent's `process_input()`, persists its
   output into `MemoryStore` under both the agent and a shared `workflow` key,
   and emits a structured log event.
4. The router delegates from `contract_review` to `risk_analysis` when risky
   clauses are detected; otherwise the graph terminates after one agent.
5. `final_answer` synthesises the specialist reports into one client-facing
   answer (with a useful fallback when the LLM is unavailable).
6. The final answer and `agent_trace` are saved to the same Postgres
   conversation, and `GET /tasks/{id}`/`GET /logs/{id}` poll status and the full
   trace.

## Configuration

All variables are documented in `.env.example`. Notable ones:

| Variable | Default | Purpose |
|---|---|---|
| `OPENROUTER_API_KEY` | empty | Primary OpenRouter credentials; empty = fallback mode |
| `OPENROUTER_FALLBACK_API_KEY` | empty | Secondary key used automatically if the primary fails |
| `OPENROUTER_BASE_URL` | `https://openrouter.ai/api/v1` | OpenAI-compatible endpoint |
| `OPENROUTER_MODEL` | `openai/gpt-4o-mini` | Any OpenRouter model id |
| `LANGSMITH_TRACING` | `false` | Opt-in flag for sending workflow/LLM traces |
| `LANGSMITH_API_KEY` | empty | LangSmith credential; never logged or returned |
| `LANGSMITH_AGENT_ID` | empty | Optional agent destination (requires environment too) |
| `LANGSMITH_AGENT_ENVIRONMENT` | empty | `local`, `development`, `staging`, or `production` |
| `LANGSMITH_ENDPOINT` | empty | Regional API URL for non-US LangSmith accounts |
| `LANGSMITH_WORKSPACE_ID` | empty | Optional workspace identifier |
| `MEMORY_BACKEND` | `in_memory` | `in_memory`, `redis` (implemented); `postgres`, `faiss` (stubs) |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis connection URL |
| `MEMORY_TTL_SECONDS` | `0` | Redis record TTL in seconds; `0` = never expire |
| `DATABASE_URL` | empty locally | Postgres chat-history connection; empty = history disabled |
| `API_AUTH_TOKEN` | empty | Empty = open dev mode; set to require bearer/API-key auth |
| `RATE_LIMIT_PER_MINUTE` | `120` | Per-client limit on `POST /tasks` |
| `LOG_LEVEL` | `INFO` | Root log level (task traces are captured regardless) |

## Tests

```bash
.venv\Scripts\python.exe -m pytest -q      # Windows
python -m pytest -q                        # macOS/Linux
```

Tests mock the LLM call, so they never spend API credits. They cover a single
agent's memory recall, the router's delegation decision, the full API
round-trip including concurrent submissions and retrieval of hand-off logs,
in-memory PDF extraction (including encrypted/empty-file failures), chat-history
title generation and disabled-history behaviour, and the Redis backend using a
fake client. With live services you can also enable integration tests via
`REDIS_INTEGRATION=1 python -m pytest -q` and
`POSTGRES_INTEGRATION=1 python -m pytest -q` (the LLM remains mocked).

## Docker

```bash
docker compose -f docker/docker-compose.yml up --build   # API + Postgres history
# add Redis-backed memory:
MEMORY_BACKEND=redis docker compose -f docker/docker-compose.yml --profile redis up --build
```

On Windows PowerShell, set the variable first:
```powershell
$env:MEMORY_BACKEND="redis"
docker compose -f docker/docker-compose.yml --profile redis up -d --build
```

The image installs from `docker/wheelhouse/` when Linux wheels are present, so
builds stay fast/offline; otherwise it falls back to the package index.
Compose reads `../.env` when present; otherwise the app runs in fallback mode.
Redis is a working memory backend; Postgres provides chat history (not the
memory-store interface). FAISS and the Postgres memory backend remain structural
stubs.

## Using Postgres chat history

Compose starts Postgres and points `DATABASE_URL` at the `postgres` service, so
the Next.js workspace can list and reload conversations. Data is kept in the
`docker_postgres_data` volume. Check the live status with:

```powershell
curl.exe http://localhost:8000/health
# {"status":"ok","memory_backend":"redis","memory_status":"ok","history_status":"enabled","tracing_status":"disabled"}
```

For local uvicorn runs, leave `DATABASE_URL` empty to keep history disabled, or
set it to a local Postgres DSN such as
`postgresql+psycopg://agentx:agentx@localhost:5432/agentx`.

## Using Redis memory

```powershell
$env:MEMORY_BACKEND="redis"
docker compose -f docker/docker-compose.yml --profile redis up -d --build
curl.exe http://localhost:8000/health   # {"memory_backend":"redis"}
```

Redis data is kept in the `docker_redis_data` volume, so memory survives
container restarts. Set `MEMORY_TTL_SECONDS` to a positive value to expire old
context automatically. Connection failures raise `MemoryStoreUnavailable` with
a clear message rather than crashing on import.

`/health` includes a live `memory_status` field for the Redis backend, so a
broken Redis connection is visible without shell access:

```powershell
curl.exe http://localhost:8000/health
# {"status":"ok","environment":"prod","memory_backend":"redis","memory_status":"ok","history_status":"enabled","tracing_status":"disabled"}
```

**Container networking note:** Redis runs in a *separate* container. From your
host, `redis-cli -h 127.0.0.1 -p 6379 ping` works because the port is published.
Inside the `agentx` container, `127.0.0.1` means the `agentx` container itself,
so use the Compose service name instead — and note that `redis-cli` is not
installed in the app image:

```powershell
docker compose -f docker/docker-compose.yml exec agentx python -c "from app.memory.store import create_memory_store; print('redis ping:', create_memory_store().ping())"
# redis ping: True
```

To use `redis-cli` itself, run it in the Redis container:
`docker compose -f docker/docker-compose.yml exec redis redis-cli ping`.

## Build stages

Implemented from the eight-stage specification in `docs/`:
config/skeleton → memory → base agent → registry → orchestrator → API →
delegation → logging/security/testing.
