"""Inspect and extend the in-process agent registry."""

from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.api.schemas import AgentInfo, AgentRegistrationRequest
from app.agents.registry import AgentManager
from app.core.exceptions import AgentNotFoundError
from app.core.security import verify_auth
from app.memory.store import MemoryStore
from scripts.seed_agents import AGENT_TYPES

router = APIRouter(prefix="/agents", tags=["agents"], dependencies=[Depends(verify_auth)])


@router.get("", response_model=list[AgentInfo])
def list_agents(request: Request) -> list[AgentInfo]:
    manager: AgentManager = request.app.state.agent_manager
    return [
        AgentInfo(agent_id=agent_id, description=manager.get_agent(agent_id).description)
        for agent_id in manager.list_agents()
    ]


@router.post("", response_model=AgentInfo, status_code=status.HTTP_201_CREATED)
def register_agent(payload: AgentRegistrationRequest, request: Request) -> AgentInfo:
    agent_cls = AGENT_TYPES.get(payload.agent_type)
    if agent_cls is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown agent_type {payload.agent_type!r}; expected {sorted(AGENT_TYPES)}",
        )
    manager: AgentManager = request.app.state.agent_manager
    store: MemoryStore = request.app.state.memory_store
    if manager.has_agent(payload.agent_id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Agent {payload.agent_id!r} is already registered",
        )
    try:
        manager.register_agent(
            payload.agent_id,
            agent_cls(payload.agent_id, store, description=payload.description),
        )
    except AgentNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return AgentInfo(agent_id=payload.agent_id, description=payload.description)
