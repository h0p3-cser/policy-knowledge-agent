"""
Agent Manager — orchestrates the full pipeline:
Search → Extract Evidence → Build Timeline → Extract Policy → Discover Stakeholders → Output
"""

from __future__ import annotations
import time
import asyncio
from datetime import datetime
from typing import Optional

from agent.memory import MemoryStore
from agent.models import LogEntry, PolicyKnowledge, Document, SEARCH_SOURCES
from agent.retrieval import RetrievalAgent
from agent.evidence import EvidenceAgent
from agent.timeline import TimelineAgent
from agent.policy_extraction import PolicyExtractionAgent
from agent.stakeholder import StakeholderDiscovery
from agent.entity_extraction import EntityExtractionAgent


class AgentManager:
    """
    Orchestrates the complete policy knowledge discovery pipeline.

    Pipeline steps:
    1. Search authoritative websites
    2. Download and parse documents
    3. Extract evidence
    4. Write to long-term memory (append-only)
    5. Build timeline
    6. Extract policy structure (LLM-powered rich summaries)
    7. Discover stakeholders
    8. Output results
    """

    def __init__(
        self,
        memory: Optional[MemoryStore] = None,
        openai_client=None,
        policy_name: str = "",
    ) -> None:
        self.memory = memory or MemoryStore()
        self.llm = openai_client
        self.policy_name = policy_name

        self.retrieval = RetrievalAgent(self.memory, openai_client)
        self.evidence = EvidenceAgent(self.memory, openai_client)
        self.timeline = TimelineAgent(self.memory, openai_client)
        self.extraction = PolicyExtractionAgent(self.memory, openai_client)
        self.stakeholder = StakeholderDiscovery(self.memory, openai_client)

    # ---- full pipeline ----------------------------------------------------

    async def run_full_pipeline(self, policy_name: str = "") -> PolicyKnowledge:
        """Execute the complete pipeline and return the final PolicyKnowledge."""
        if policy_name:
            self.policy_name = policy_name

        self._log("pipeline", f"开始完整流程: {self.policy_name}")

        # Step 1-2: Search & download
        self._log("search", f"搜索 {len(SEARCH_SOURCES)} 个来源")
        await self.retrieval.search(self.policy_name)

        # Step 3-4: Extract evidence
        self._log("evidence", "从文档抽取证据...")
        total_ev = 0
        for doc_dict in self.memory.get_documents():
            doc = Document(**doc_dict)
            if doc.raw_text and len(doc.raw_text) > 100:
                if self.llm:
                    evs = self.evidence.extract_with_llm(doc)
                else:
                    evs = self.evidence.extract_from_document(doc)
                total_ev += len(evs)
        self._log("evidence_done", f"抽取 {total_ev} 条证据")

        # Step 5: Build timeline
        self._log("timeline", "构建时间线...")
        if self.llm:
            self.timeline.build_with_llm()
        else:
            self.timeline.build_from_evidence()

        # Step 6: Policy extraction (LLM-powered rich summaries)
        self._log("extraction", "LLM深度分析 — 构建结构化知识图谱...")
        pk = self.extraction.extract()
        if not pk.policy:
            pk.policy = self.policy_name

        # Step 7: Stakeholder discovery
        self._log("stakeholder", "发现利益相关者...")
        explicit, implicit = self.stakeholder.discover_with_llm()
        pk.explicit_stakeholders = [s.model_dump() for s in explicit]
        pk.implicit_stakeholders = [s.model_dump() for s in implicit]

        self.memory.save_policy_graph(pk)
        self._log("pipeline_done", f"完成 — {len(pk.goal)} 目标, {len(pk.measures)} 措施")
        return pk

    async def search(self, policy_name: str = "") -> list:
        """Search only — downloads documents but doesn't extract yet."""
        if policy_name:
            self.policy_name = policy_name
        self._log("search", f"搜索: {self.policy_name}")
        return await self.retrieval.search(self.policy_name)

    async def rebuild(self) -> PolicyKnowledge:
        """Rebuild knowledge graph from ALL stored documents — re-extract everything."""
        self._log("rebuild", "从全部文档重建证据和知识图谱")

        # Re-extract evidence from ALL documents (not just previously extracted ones)
        docs = self.memory.get_documents()
        total_ev = 0
        for doc_dict in docs:
            doc = Document(**doc_dict)
            if doc.raw_text and len(doc.raw_text) > 100:
                if self.llm:
                    evs = self.evidence.extract_with_llm(doc)
                else:
                    evs = self.evidence.extract_from_document(doc)
                total_ev += len(evs)
        self._log("rebuild_evidence", f"从 {len(docs)} 份文档抽取 {total_ev} 条证据")

        # Build timeline
        if self.llm:
            self.timeline.build_with_llm()
        else:
            self.timeline.build_from_evidence()

        # LLM-powered policy extraction (the key step for rich summaries)
        self._log("rebuild_extraction", "LLM深度分析 — 构建结构化政策知识...")
        pk = self.extraction.extract()
        if not pk.policy:
            pk.policy = self.policy_name

        # Stakeholder discovery
        explicit, implicit = self.stakeholder.discover_with_llm()
        pk.explicit_stakeholders = [s.model_dump() for s in explicit]
        pk.implicit_stakeholders = [s.model_dump() for s in implicit]

        # Entity extraction
        self._log("entities", "抽取受影响实体（国家/企业/个人）...")
        entity_agent = EntityExtractionAgent(self.memory, self.llm)
        entity_result = entity_agent.extract_all()
        # Save entity result alongside policy graph in memory
        self._save_entities(entity_result)
        self._log("entities_done", f"实体: 国家{len(entity_result.get('entities',{}).get('国家',[]))} / 企业{len(entity_result.get('entities',{}).get('企业',[]))} / 个人{len(entity_result.get('entities',{}).get('个人',[]))}")

        self.memory.save_policy_graph(pk)
        self._log("rebuild_done", f"重建完成 — overview: {len(pk.overview)} chars")
        return pk

    def _log(self, action: str, detail: str, elapsed: float | None = None) -> None:
        entry = LogEntry(
            action=action,
            detail=f"[{self.policy_name}] {detail}",
            elapsed_sec=elapsed,
        )
        self.memory.add_log(entry)

    def _save_entities(self, result: dict) -> None:
        """Save entity extraction result to memory entities file."""
        import json
        from pathlib import Path
        path = self.memory.base / "entities.json"
        with open(path, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)

    async def close(self) -> None:
        await self.retrieval.close()
