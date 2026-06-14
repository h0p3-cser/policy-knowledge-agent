"""
Depth Analyzer — computes per-layer statistics from SearchTrace data.

Produces raw statistics only. No saturation judgment.
"""

from __future__ import annotations
from collections import defaultdict

from visualization.models import (
    SearchTrace, ReconstructedGraph, DepthLayerStats, DepthAnalysis,
)


class DepthAnalyzer:
    """
    Pure-function depth-layer analysis engine.

    Computes:
      - Entity count per depth layer
      - New-vs-repeat entity ratio per layer
      - Entity lists per layer
      - Overall convergence rate
    """

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def analyze(self, traces: list[SearchTrace]) -> DepthAnalysis:
        """
        Compute per-depth statistics from SearchTrace records.

        Args:
            traces: List of SearchTrace entries.

        Returns:
            DepthAnalysis with per-layer stats and convergence rate.
        """
        if not traces:
            return DepthAnalysis()

        # Group traces by depth
        by_depth: dict[int, list[SearchTrace]] = defaultdict(list)
        for t in traces:
            by_depth[t.depth].append(t)

        max_depth = max(by_depth.keys())

        # Track which entities appeared at which depth (for new-vs-repeat)
        global_seen: set[str] = set()

        depth_stats: dict[int, DepthLayerStats] = {}
        total_entities_all_layers = 0

        for d in sorted(by_depth.keys()):
            layer_traces = by_depth[d]
            entities_at_layer = [t.entity for t in layer_traces]
            unique_at_layer = set(entities_at_layer)

            new_entities = unique_at_layer - global_seen
            repeat_entities = unique_at_layer & global_seen

            node_count = len(entities_at_layer)
            repeat_rate = len(repeat_entities) / max(len(unique_at_layer), 1)

            depth_stats[d] = DepthLayerStats(
                depth=d,
                node_count=node_count,
                new_entity_count=len(new_entities),
                repeat_rate=round(repeat_rate, 4),
                entities=sorted(unique_at_layer),
            )

            global_seen |= unique_at_layer
            total_entities_all_layers += node_count

        # Convergence rate: ratio of unique entities to total occurrences
        total_unique = len(global_seen)
        convergence_rate = total_unique / max(total_entities_all_layers, 1)

        return DepthAnalysis(
            depth_stats=depth_stats,
            total_unique_entities=total_unique,
            total_nodes=total_entities_all_layers,
            max_depth=max_depth,
            convergence_rate=round(convergence_rate, 4),
        )

    def analyze_from_graph(self, graph: ReconstructedGraph) -> DepthAnalysis:
        """
        Compute depth statistics from a ReconstructedGraph (post-reconstruction).

        This is useful when the graph has already been built and deduplicated.
        """
        if not graph.nodes:
            return DepthAnalysis()

        by_depth: dict[int, list] = defaultdict(list)
        for node in graph.nodes:
            by_depth[node.depth].append(node)

        max_depth = max(by_depth.keys())

        global_seen: set[str] = set()
        depth_stats: dict[int, DepthLayerStats] = {}

        for d in sorted(by_depth.keys()):
            layer_nodes = by_depth[d]
            labels = [n.label for n in layer_nodes]
            unique_labels = set(labels)

            new_entities = unique_labels - global_seen
            repeat_entities = unique_labels & global_seen

            repeat_rate = len(repeat_entities) / max(len(unique_labels), 1)

            depth_stats[d] = DepthLayerStats(
                depth=d,
                node_count=len(labels),
                new_entity_count=len(new_entities),
                repeat_rate=round(repeat_rate, 4),
                entities=sorted(unique_labels),
            )
            global_seen |= unique_labels

        total_unique = len(global_seen)
        total_nodes = len(graph.nodes)
        convergence_rate = total_unique / max(total_nodes, 1)

        return DepthAnalysis(
            depth_stats=depth_stats,
            total_unique_entities=total_unique,
            total_nodes=total_nodes,
            max_depth=max_depth,
            convergence_rate=round(convergence_rate, 4),
        )

    # ------------------------------------------------------------------
    # Convenience formatters
    # ------------------------------------------------------------------

    @staticmethod
    def to_dict(analysis: DepthAnalysis) -> dict:
        """
        Return a plain dict for JSON serialization.

        Format:
        {
          "depth_stats": {
            "1": {"node_count": 12, "new_count": 12, "repeat_rate": 0.0, ...},
            ...
          },
          "total_unique_entities": ...,
          ...
        }
        """
        result: dict = {
            "depth_stats": {},
            "total_unique_entities": analysis.total_unique_entities,
            "total_nodes": analysis.total_nodes,
            "max_depth": analysis.max_depth,
            "convergence_rate": analysis.convergence_rate,
        }

        for d, stats in analysis.depth_stats.items():
            result["depth_stats"][str(d)] = {
                "depth": stats.depth,
                "node_count": stats.node_count,
                "new_entity_count": stats.new_entity_count,
                "repeat_rate": stats.repeat_rate,
                "entities": stats.entities,
            }

        return result
