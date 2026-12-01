"""Stage 3: single-agent behaviour, memory recall and LLM fallback."""

from __future__ import annotations

from app.agents.case_analysis import CaseAnalysisAgent
from app.agents.contract_review import ContractReviewAgent
from app.agents.registry import AgentManager
from app.agents.risk_analysis import RiskAnalysisAgent
from app.core.exceptions import AgentNotFoundError
from app.llm.client import FALLBACK_PREFIX
from app.memory.backends.in_memory import InMemoryStore


def test_process_input_returns_well_formed_response(manager, mock_llm):
    agent = manager.get_agent("contract_review")
    response = agent.process_input(
        {"task_id": "t-1", "query": "Analyze contract X for risks"}
    )

    assert response.task_id == "t-1"
    assert response.status == "complete"
    assert response.errors == []
    assert response.output_data["agent"] == "contract_review"
    assert response.output_data["analysis"].startswith("Mocked legal analysis")
    assert response.output_data["needs_risk_analysis"] is True


def test_agent_recalls_prior_context_for_same_conversation(manager, mock_llm):
    agent: ContractReviewAgent = manager.get_agent("contract_review")
    context = {"task_id": "t-2", "conversation_id": "c-2", "query": "Review clause 4"}

    first = agent.process_input(context)
    second = agent.process_input(context)

    assert first.output_data["used_prior_context"] is False
    assert second.output_data["used_prior_context"] is True
    assert len(agent._load_memory("c-2")) == 2


def test_fallback_is_reported_not_crashing(manager, monkeypatch):
    agent: ContractReviewAgent = manager.get_agent("contract_review")
    monkeypatch.setattr(
        "app.agents.contract_review.call_llm", lambda *a, **k: FALLBACK_PREFIX + " retry later"
    )

    response = agent.process_input({"task_id": "t-3", "query": "Review this NDA"})

    assert response.status == "complete"
    assert response.output_data["analysis"].startswith(FALLBACK_PREFIX)
    assert len(response.errors) == 1


def test_llm_client_degrades_when_api_raises(monkeypatch):
    from app.config import Settings
    from app.llm import client as llm_client

    monkeypatch.setattr(
        llm_client,
        "get_settings",
        lambda: Settings(OPENROUTER_API_KEY="test-key", LOG_LEVEL="WARNING"),
    )

    def boom(*args, **kwargs):
        raise RuntimeError("connection refused")

    monkeypatch.setattr(llm_client, "_create_completion", boom)
    result = llm_client.call_llm("hello")
    assert result.startswith(FALLBACK_PREFIX)


def test_registry_lists_and_rejects_unknown_agent():
    store = InMemoryStore()
    manager = AgentManager()
    for agent_cls in (ContractReviewAgent, CaseAnalysisAgent, RiskAnalysisAgent):
        agent = agent_cls(agent_cls.__name__.lower().replace("agent", ""), store)
        manager.register_agent(agent.agent_id, agent)

    assert len(manager.list_agents()) == 3
    assert manager.has_agent("contractreview")
    try:
        manager.get_agent("nonexistent")
    except AgentNotFoundError as exc:
        assert "nonexistent" in str(exc)
    else:
        raise AssertionError("get_agent should raise for unknown ids")
