# AgentX — Multi-Agent Collaboration Framework

Specialized legal AI agents collaborating through dynamic, context-aware workflows.
**Stack:** Python, FastAPI, LangGraph, Langchain, OpenRouter (OpenAI-compatible API).

## Directory structure

```
agentx/
├── app/
│   ├── main.py                     # FastAPI entrypoint
│   ├── config.py                   # Settings from .env
│   ├── api/
│   │   ├── routes/
│   │   │   ├── tasks.py            # POST /tasks, GET /tasks/{id}
│   │   │   ├── agents.py           # GET/POST /agents
│   │   │   └── logs.py             # GET /logs/{task_id}
│   │   └── schemas.py              # Pydantic models
│   ├── orchestrator/
│   │   ├── graph.py                # LangGraph StateGraph / run_workflow
│   │   ├── state.py                # AgentState
│   │   └── router.py               # select_next_agent
│   ├── agents/
│   │   ├── base.py                 # LegalAgent base class
│   │   ├── contract_review.py
│   │   ├── case_analysis.py
│   │   ├── risk_analysis.py
│   │   └── registry.py             # AgentManager
│   ├── memory/
│   │   ├── store.py                # MemoryStore interface
│   │   └── backends/
│   │       ├── in_memory.py
│   │       ├── redis_store.py
│   │       ├── postgres_store.py
│   │       └── faiss_store.py      # optional vector memory
│   ├── llm/
│   │   └── client.py               # OpenRouter client + retry/backoff
│   ├── services/
│   │   └── task_runner.py          # async task execution & log querying
│   ├── core/
│   │   ├── logging.py
│   │   ├── exceptions.py
│   │   └── security.py
│   └── models/
│       └── db_models.py
├── tests/
│   ├── test_api/
│   ├── test_agents/
│   ├── test_orchestrator/
│   └── conftest.py
├── scripts/
│   └── seed_agents.py
├── docker/
│   ├── Dockerfile
│   └── docker-compose.yml
├── docs/
├── .env.example
├── pyproject.toml
└── README.md
```

## Build stages

| # | Stage | Result |
|---|-------|--------|
| 1 | [Core skeleton & config](01-core-skeleton.md) | Running FastAPI app with stub `/tasks` |
| 2 | [Memory store](02-memory-store.md) | `MemoryStore` interface + in-memory backend |
| 3 | [Base agent](03-base-agent.md) | `LegalAgent` + `ContractReviewAgent` via OpenRouter |
| 4 | [Agent registry](04-agent-registry.md) | `AgentManager` with 3 agents registered |
| 5 | [Orchestrator](05-orchestrator.md) | LangGraph workflow routing one agent |
| 6 | [API integration](06-api-integration.md) | End-to-end via `TaskRunner` |
| 7 | [Multi-agent delegation](07-multi-agent-delegation.md) | Conditional agent hand-offs |
| 8 | [Logging, security & testing](08-logging-security-testing.md) | Hardened, tested, containerized |

## Quick start (after Stage 1)

```bash
cp .env.example .env     # add OPENROUTER_API_KEY
uvicorn app.main:app --reload
```
