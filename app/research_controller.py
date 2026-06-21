from __future__ import annotations

import asyncio
from typing import AsyncIterator

from .agent import PlannerNode, SearchNode, EvaluatorNode, DraftingNode, CriticNode, ResearchAgent
from .events import EventEmitter
from .tool_router import ToolRouter
from .recovery import RecoveryManager
from .research_state import ResearchState
from .schemas import ChatRequest
from .evidence_ledger import EvidenceLedger
from .deepseek_client import DeepSeekClient


class ResearchController:
    def __init__(self, settings, store):
        self.settings = settings
        self.store = store

    async def run(self, request: ChatRequest) -> AsyncIterator[dict]:
        # 1. Initialize Singletons for the Run
        tool_router = ToolRouter(self.settings)
        recovery_manager = RecoveryManager()
        llm = DeepSeekClient(self.settings)
        ledger = EvidenceLedger()
        
        # 2. Initialize unified state and emitter
        state = ResearchState(query=request.message)
        emitter = EventEmitter()

        yield emitter.emit(
            "run_started",
            "Research run started",
            "Preparing a new local research run.",
            state_summary="I’m starting a new research run and preparing the workspace.",
            payload={"session_id": request.session_id, "kenya_legal_mode": request.kenya_legal_mode}
        )

        # 3. Node: Planning Phase
        async for ev in PlannerNode.execute_initial(request, state, llm, emitter, self.settings):
            yield ev

        # 4. The Orchestration Loop (Agent-driven)
        agent = ResearchAgent(self.settings)
        while True:
            # Node: Search Phase
            async for ev in SearchNode.execute(request, state, tool_router, emitter, self.settings):
                yield ev

            # Node: Evaluation & Extraction Phase
            async for ev in EvaluatorNode.execute(request, state, ledger, tool_router, emitter, recovery_manager, self.settings):
                yield ev

            # Critic assessment to decide next action
            assessment = CriticNode.assess(state, ledger)
            decision = agent.decide_action(state, ledger)
            if decision == "draft":
                break

            # Otherwise, continue with follow-up planning if budget allows
            unresolved = [g for g in state.gaps if g.status == "open" and g.priority in {"critical", "important"}]
            if state.search_round >= self.settings.max_search_rounds:
                for g in unresolved:
                    yield emitter.emit("gap_unresolved", "Gap unresolved", f"Could not fill: {g.description}", payload={"gap_id": g.gap_id, "description": g.description})
                break

            state.search_round += 1
            async for ev in PlannerNode.execute_followup(request, state, emitter):
                yield ev

        # 5. Node: Drafting & Verification Phase
        async for ev in DraftingNode.execute(request, state, ledger, llm, emitter, self.store, self.settings):
            yield ev