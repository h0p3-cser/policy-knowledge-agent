"""
Integration layer — connects TreeDiscoveryEngine with existing AgentManager.

This file is ADDITIVE. It does NOT modify agent/manager.py.
Import and use in your own scripts, or call from main.py.
"""

from __future__ import annotations
import asyncio
import json
from pathlib import Path
from datetime import datetime
from typing import Optional

from agent.tree_store import TreeStore
from agent.tree_engine import TreeDiscoveryEngine
from agent.entity_extraction import EntityExtractionAgent
from agent.memory import MemoryStore


class TreeIntegration:
    """
    Bridges the existing system with the Tree Discovery Framework.

    Usage:
        memory = MemoryStore()
        llm_client = OpenAI(...)
        entity_agent = EntityExtractionAgent(memory, llm_client)

        integration = TreeIntegration(memory, entity_agent)
        result = asyncio.run(integration.run_tree_discovery(
            policy_name="新能源汽车产业政策"
        ))
    """

    def __init__(
        self,
        memory: MemoryStore,
        entity_agent: EntityExtractionAgent,
        policy_name: str = "",
    ) -> None:
        self.memory = memory
        self.entity_agent = entity_agent
        self.policy_name = policy_name
        self.tree_store = TreeStore()

    async def run_tree_discovery(
        self,
        policy_name: str = "",
        max_depth: int = 5,
        max_steps: int = 200,
        export: bool = True,
    ) -> dict:
        """
        Full pipeline:
          1. Run EntityExtractionAgent to get explicit + implicit entities
          2. Seed TreeDiscoveryEngine
          3. Run BFS expansion
          4. Compute saturation metrics
          5. Export results

        Returns the complete result dict.
        """
        if policy_name:
            self.policy_name = policy_name

        # Step 1: Get entities from existing agent
        entity_result = self.entity_agent.extract_all()
        explicit = entity_result.get("entities", {"国家": [], "企业": [], "个人": []})
        implicit = entity_result.get("implicit_entities", {"国家": [], "企业": [], "个人": []})

        # Step 2-4: Tree discovery
        engine = TreeDiscoveryEngine(
            tree_store=self.tree_store,
            entity_agent=self.entity_agent,
            policy_name=self.policy_name,
            max_depth=max_depth,
            max_steps=max_steps,
        )

        result = await engine.discover(explicit, implicit)

        # Step 5: Export
        if export:
            self._export(result)

        return result

    def _export(self, result: dict) -> None:
        """Export tree discovery results to exports/tree_discovery/."""
        export_dir = Path(__file__).resolve().parent.parent / "exports" / "tree_discovery"
        export_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")

        # Full export
        path = export_dir / f"tree_discovery_{ts}.json"
        with open(path, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        print(f"[Tree] Exported full result → {path}")

        # Occurrences-only export
        occ_path = export_dir / f"occurrences_{ts}.json"
        with open(occ_path, "w", encoding="utf-8") as f:
            json.dump(result.get("occurrences", []), f, ensure_ascii=False, indent=2)
        print(f"[Tree] Exported entity occurrences → {occ_path}")

        # Stats
        stats = result.get("stats", {})
        print(f"\n[Tree] Discovery complete:")
        print(f"  Nodes: {stats.get('total_nodes', 0)}")
        print(f"  Traces: {stats.get('total_traces', 0)}")
        print(f"  Unique entities: {stats.get('unique_entities', 0)}")
        print(f"  Max depth: {stats.get('max_depth_reached', 0)}")
