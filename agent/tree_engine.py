"""
Tree Discovery Engine — orchestrates tree-based entity expansion.

Reuses existing EntityExtractionAgent for the actual LLM-based
entity extraction. Adds tree structure, queue scheduling, trace
recording, and saturation analysis on top.

Does NOT modify any existing module.
"""

from __future__ import annotations
import asyncio
from datetime import datetime
from typing import Optional

from agent.tree_models import SearchNode, SearchTrace, ThreadState
from agent.tree_store import TreeStore
from agent.discovery_queue import DiscoveryQueue
from agent.search_trace import TraceRecorder
from agent.thread_context import ThreadContext


class TreeDiscoveryEngine:
    """
    Orchestrates entity discovery as a tree expansion process.

    Flow:
      1. Seed: take explicit entities from EntityExtractionAgent → root SearchNodes
      2. Queue: push all roots into DiscoveryQueue
      3. Expand: pop node, use LLM to discover implicit entities → child SearchNodes
      4. Trace: record every discovery via TraceRecorder
      5. Saturation: after expansion, analyze SearchTrace
      6. Stop: check StopCondition (optional, researcher-defined)
    """

    def __init__(
        self,
        tree_store: TreeStore,
        entity_agent,          # EntityExtractionAgent instance (reused)
        policy_name: str = "",
        max_depth: int = 5,
        max_steps: int = 200,
        stop_condition=None,
    ) -> None:
        self.store = tree_store
        self.entity_agent = entity_agent  # existing agent — do NOT modify
        self.policy_name = policy_name
        self.max_depth = max_depth
        self.max_steps = max_steps
        self.stop_condition = stop_condition

        self.queue = DiscoveryQueue()
        self.recorder = TraceRecorder(tree_store)
        self.thread = ThreadContext(tree_store)

        self._expanded: set[str] = set()  # entity names already expanded

    # ---- public API -------------------------------------------------------

    async def discover(
        self,
        explicit_entities: dict[str, list[str]],
        implicit_seed: dict[str, list[str]] | None = None,
    ) -> dict:
        """
        Run full tree discovery.

        Args:
            explicit_entities: {"国家": [...], "企业": [...], "个人": [...]}
            implicit_seed: Optional initial implicit entities to also seed

        Returns:
            {
                "nodes": [...],
                "traces": [...],
                "saturation": {...},
                "occurrences": [...],
                "stats": {...}
            }
        """
        # Phase 1: Seed the tree with explicit entities as level-1 nodes
        self._seed_tree(explicit_entities)

        # Phase 2: Optionally seed with initial implicit entities as level-2
        if implicit_seed:
            self._seed_implicit(explicit_entities, implicit_seed)

        # Phase 3: BFS expansion using queue
        step = 0
        while not self.queue.is_empty() and step < self.max_steps:
            node = self.queue.pop()
            if node is None:
                break
            if node.entity_name in self._expanded:
                continue
            if node.depth >= self.max_depth:
                continue

            await self._expand_node(node)
            self._expanded.add(node.entity_name)
            step += 1



        # Phase 4: Save thread state
        self.thread.save()

        return {
            "nodes": self.store.get_nodes(),
            "traces": self.store.get_traces(),
            "occurrences": self.store.get_occurrences(),
            "stats": self._build_stats(),
        }

    # ---- internal ---------------------------------------------------------

    def _seed_tree(self, explicit: dict[str, list[str]]) -> None:
        """Create level-1 SearchNode for each explicit entity."""
        for category, names in explicit.items():
            for name in names:
                path = [self.policy_name, name]
                node = SearchNode(
                    entity_name=name,
                    entity_type=category,
                    parent_entity=self.policy_name,
                    root_policy=self.policy_name,
                    depth=1,
                    path=list(path),
                    source_evidence_ids=[],
                )
                self.store.add_node(node)
                self.queue.push(node)
                self._record_discovery(node, "entity_extraction")
                self.thread.add_discovered(name)

    def _seed_implicit(
        self, explicit: dict[str, list[str]], implicit: dict[str, list[str]]
    ) -> None:
        """Create level-2 SearchNodes for initial implicit entities."""
        for category, names in implicit.items():
            for name in names:
                # Find a parent among explicit entities of the same category
                parent_name = (
                    explicit.get(category, [None])[0] if explicit.get(category) else None
                )
                if parent_name is None:
                    parent_name = self.policy_name
                depth = 2

                path = [self.policy_name, parent_name, name]
                node = SearchNode(
                    entity_name=name,
                    entity_type=category,
                    parent_entity=parent_name,
                    root_policy=self.policy_name,
                    depth=depth,
                    path=list(path),
                    source_evidence_ids=[],
                )
                self.store.add_node(node)
                self.queue.push(node)
                self._record_discovery(node, "ecosystem_reasoning")
                self.thread.add_discovered(name)

    async def _expand_node(self, node: SearchNode) -> None:
        """
        Use EntityExtractionAgent's LLM to find new entities
        related to this node via ecosystem reasoning.
        """
        # Mark as current in thread
        self.thread.set_current(node.id, node.depth)
        self.thread.mark_visited(node.entity_name)

        # Use the existing entity agent to discover implicit entities
        # related to this specific entity
        children = await self._discover_children(node)

        for child_name, child_type, parent_name in children:
            if self.thread.has_visited(child_name):
                continue

            child_path = list(node.path) + [child_name]
            child_node = SearchNode(
                entity_name=child_name,
                entity_type=child_type,
                parent_entity=parent_name or node.entity_name,
                root_policy=self.policy_name,
                depth=node.depth + 1,
                path=child_path,
                source_evidence_ids=[],
            )
            self.store.add_node(child_node)
            self.queue.push(child_node)
            self._record_discovery(child_node, "ecosystem_reasoning")
            self.thread.add_discovered(child_name)

    async def _discover_children(
        self, node: SearchNode
    ) -> list[tuple[str, str, str]]:
        """
        Ask the LLM (via EntityExtractionAgent) what entities are
        implicitly related to this entity in its ecosystem.

        Returns: list of (entity_name, entity_type, parent_entity_name)
        """
        if not self.entity_agent.llm:
            return []

        prompt = f"""你是实体生态分析Agent。以下是一个已知的政策影响实体，请用生态系统推理找出与之相关的隐性实体。

已知实体: {node.entity_name}
实体类别: {node.entity_type}
所在政策: {self.policy_name}
当前深度: {node.depth}
发现路径: {' → '.join(node.path)}

## 推理方法
- 竞争/替代关系：同市场对手
- 上下游关系：供应商、客户
- 组织层级：内部角色（管理者、工人）
- 监管链：监管者、同级监管对象
- 波及效应：政策连锁影响方

## 规则
1. 输出 2-5 个具体的隐性实体名称。
2. 分三类：国家/企业/个人。
3. 不要重复已知路径上的实体。

已知路径实体: {', '.join(node.path)}

## 输出格式
```json
[
  {{"name":"实体名","type":"企业","parent":"{node.entity_name}"}}
]
```
返回纯 JSON。"""

        try:
            resp = self.entity_agent.llm.chat.completions.create(
                model="deepseek-chat",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.3,
                max_tokens=1500,
            )
            content = resp.choices[0].message.content or ""
            import re, json
            json_match = re.search(r"\[.*\]", content, re.DOTALL)
            if json_match:
                items = json.loads(json_match.group(0))
                return [
                    (
                        item.get("name", ""),
                        item.get("type", "企业"),
                        item.get("parent", node.entity_name),
                    )
                    for item in items
                    if item.get("name")
                ]
        except Exception:
            pass

        return []

    def _record_discovery(self, node: SearchNode, source: str) -> None:
        """Record a discovery as a SearchTrace."""
        self.recorder.record(
            entity=node.entity_name,
            entity_type=node.entity_type,
            parent_entity=node.parent_entity,
            depth=node.depth,
            path=node.path,
            discovered_from=source,
        )

    def _build_stats(self) -> dict:
        return {
            "total_nodes": len(self.store.get_nodes()),
            "total_traces": self.store.trace_count(),
            "unique_entities": len(self.store.unique_entities_in_traces()),
            "max_depth_reached": self.thread.current_depth,
            "queue_remaining": self.queue.size(),
            "expanded_count": len(self._expanded),
            "timestamp": datetime.now().isoformat(),
        }
