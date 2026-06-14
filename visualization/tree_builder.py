"""
Tree Builder — reconstructs Tree / DAG from SearchTrace data.

Does NOT depend on any predefined structure.
Everything is derived from trace entries.
"""

from __future__ import annotations
from collections import defaultdict
from typing import Optional

from visualization.models import (
    SearchTrace, GraphNode, GraphEdge, ReconstructedGraph,
)


class TreeBuilder:
    """
    Pure-function tree/DAG reconstruction engine.

    Usage:
        builder = TreeBuilder()
        graph = builder.build(traces: list[SearchTrace]) -> ReconstructedGraph
    """

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def build(self, traces: list[SearchTrace]) -> ReconstructedGraph:
        """
        Reconstruct a complete tree/DAG from SearchTrace records.

        Algorithm:
        1. Sort traces by step_index for chronological order
        2. Create nodes for every unique entity
        3. Create edges from parent_entity → entity
        4. Detect if multi-parent exists → mark as DAG
        5. Compute node metadata (depth, leaf, occurrences)
        """
        if not traces:
            return ReconstructedGraph()

        # Sort chronologically
        traces = sorted(traces, key=lambda t: t.step_index)

        # ---- Phase 1: Node collection ----
        entity_map: dict[str, GraphNode] = {}
        root_entity: Optional[str] = None

        for t in traces:
            entity = t.entity

            if entity not in entity_map:
                node = GraphNode(
                    id=self._make_node_id(entity),
                    label=entity,
                    depth=t.depth,
                    is_root=(t.parent_entity is None),
                    first_seen_step=t.step_index,
                    occurrence_count=1,
                    paths=[list(t.path)] if t.path else [],
                )
                entity_map[entity] = node
            else:
                # Already seen — increment occurrence, record additional path
                node = entity_map[entity]
                node.occurrence_count += 1
                if t.path and list(t.path) not in node.paths:
                    node.paths.append(list(t.path))
                # Keep the shallower depth
                if t.depth < node.depth:
                    node.depth = t.depth

            if t.parent_entity is None:
                root_entity = entity

        # ---- Phase 2: Edge collection ----
        edges: list[GraphEdge] = []
        parent_counts: dict[str, set[str]] = defaultdict(set)  # child → {parents}
        children_of: dict[str, set[str]] = defaultdict(set)  # parent → {children}

        for t in traces:
            if t.parent_entity and t.parent_entity in entity_map:
                child = t.entity
                parent = t.parent_entity
                parent_counts[child].add(parent)
                children_of[parent].add(child)

                edge = GraphEdge(
                    source=self._make_node_id(parent),
                    target=self._make_node_id(child),
                    relation="expands_to",
                    depth=t.depth,
                    trace_ids=[t.trace_id],
                )
                # Deduplicate edges
                if not any(e.source == edge.source and e.target == edge.target for e in edges):
                    edges.append(edge)
                else:
                    # Append trace_id to existing edge
                    for e in edges:
                        if e.source == edge.source and e.target == edge.target:
                            if t.trace_id not in e.trace_ids:
                                e.trace_ids.append(t.trace_id)

        # ---- Phase 3: Detect DAG ----
        is_dag = any(len(parents) > 1 for parents in parent_counts.values())

        # ---- Phase 4: Mark leaves ----
        all_nodes = list(entity_map.values())
        for node in all_nodes:
            node.is_leaf = node.label not in children_of or len(children_of[node.label]) == 0

        # ---- Phase 5: Compute max depth ----
        max_depth = max((n.depth for n in all_nodes), default=0)

        root_id = self._make_node_id(root_entity) if root_entity else ""

        return ReconstructedGraph(
            nodes=all_nodes,
            edges=edges,
            root_id=root_id,
            total_traces=len(traces),
            max_depth=max_depth,
            is_dag=is_dag,
        )

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _make_node_id(entity: str) -> str:
        """Create a stable node ID from entity name."""
        # Use hash for short, deterministic IDs
        import hashlib
        h = hashlib.md5(entity.encode("utf-8")).hexdigest()[:8]
        return f"N-{h}"

    @staticmethod
    def get_adjacency(graph: ReconstructedGraph) -> dict[str, list[str]]:
        """Build adjacency list: node_id → [child_node_ids]."""
        adj: dict[str, list[str]] = defaultdict(list)
        for edge in graph.edges:
            adj[edge.source].append(edge.target)
        return dict(adj)

    @staticmethod
    def get_children(graph: ReconstructedGraph, node_label: str) -> list[GraphNode]:
        """Get all direct children of a node by label."""
        node_id = TreeBuilder._make_node_id(node_label)
        child_ids = {
            e.target for e in graph.edges if e.source == node_id
        }
        return [n for n in graph.nodes if n.id in child_ids]

    @staticmethod
    def get_parents(graph: ReconstructedGraph, node_label: str) -> list[GraphNode]:
        """Get all direct parents of a node by label."""
        node_id = TreeBuilder._make_node_id(node_label)
        parent_ids = {
            e.source for e in graph.edges if e.target == node_id
        }
        return [n for n in graph.nodes if n.id in parent_ids]
