"""
Research Export Interface — unified entry point for exporting all analysis
results from SearchTrace data.

USAGE:
    from visualization.export_api import export_for_research

    traces: list[SearchTrace] = [...]
    result = export_for_research(traces)
    # result is a dict with graph, depth_analysis, convergence_metrics, ...
"""

from __future__ import annotations
import json as _json
from pathlib import Path
from datetime import datetime
from typing import Optional

from visualization.models import SearchTrace, ResearchExport
from visualization.tree_builder import TreeBuilder
from visualization.graph_exporter import GraphExporter
from visualization.depth_analyzer import DepthAnalyzer
from visualization.path_reconstructor import PathReconstructor
from visualization.renderer import GraphRenderer


def export_for_research(
    traces: list[SearchTrace],
    output_dir: str = "",
    render_images: bool = True,
) -> dict:
    """
    Unified research export interface.

    Creates a complete analysis bundle from SearchTrace data:
      1. Reconstructs the tree/DAG
      2. Exports JSON graph
      3. Computes depth statistics
      4. Computes convergence metrics (raw stats, no saturation judgment)
      5. Reconstructs path index
      6. Optionally renders static/interactive images

    Args:
        traces: List of SearchTrace records.
        output_dir: Directory for output files. If empty, returns data only.
        render_images: Whether to render graph images.

    Returns:
        A dict containing:
          - graph: JsonGraphExport (as dict)
          - graph_nx: networkx.DiGraph (for in-memory analysis)
          - depth_analysis: dict
          - convergence_metrics: dict
          - path_summary: dict
          - trace_count: int
          - exported_at: str (ISO timestamp)
          - files: dict of generated file paths (if output_dir provided)
    """
    if not traces:
        return {
            "graph": {"nodes": [], "edges": [], "metadata": {}},
            "depth_analysis": {},
            "convergence_metrics": {},
            "path_summary": {},
            "trace_count": 0,
            "exported_at": datetime.now().isoformat(),
            "files": {},
        }

    # ---- Phase 1: Build graph ----
    builder = TreeBuilder()
    graph = builder.build(traces)

    # ---- Phase 2: Extract graph JSON ----
    json_graph = GraphExporter.to_json(graph)

    # ---- Phase 3: NetworkX metrics ----
    nx_graph = GraphExporter.to_networkx(graph)
    nx_metrics = GraphExporter.compute_metrics(graph)

    # ---- Phase 4: Depth analysis ----
    depth_analyzer = DepthAnalyzer()
    depth_analysis = depth_analyzer.analyze(traces)
    depth_dict = DepthAnalyzer.to_dict(depth_analysis)

    # ---- Phase 5: Convergence metrics (raw stats only) ----
    convergence_metrics = _compute_convergence(traces, graph, depth_dict)

    # ---- Phase 6: Path reconstruction ----
    path_recon = PathReconstructor()
    path_summary = path_recon.path_summary(traces)

    # ---- Build result ----
    result: dict = {
        "graph": json_graph.model_dump(),
        "graph_nx": nx_graph,
        "depth_analysis": depth_dict,
        "convergence_metrics": convergence_metrics,
        "path_summary": path_summary,
        "trace_count": len(traces),
        "exported_at": datetime.now().isoformat(),
        "files": {},
    }

    # ---- Phase 7: Render & write files (if output_dir provided) ----
    if output_dir:
        out = Path(output_dir)
        out.mkdir(parents=True, exist_ok=True)

        # JSON graph
        json_path = out / "research_graph.json"
        GraphExporter.to_json_file(graph, str(json_path))
        result["files"]["graph_json"] = str(json_path)

        # Depth analysis JSON
        depth_path = out / "depth_analysis.json"
        with open(depth_path, "w", encoding="utf-8") as f:
            _json.dump(depth_dict, f, ensure_ascii=False, indent=2)
        result["files"]["depth_analysis"] = str(depth_path)

        # Convergence metrics JSON
        conv_path = out / "convergence_metrics.json"
        with open(conv_path, "w", encoding="utf-8") as f:
            _json.dump(convergence_metrics, f, ensure_ascii=False, indent=2)
        result["files"]["convergence_metrics"] = str(conv_path)

        # Path summary JSON
        path_path = out / "path_summary.json"
        with open(path_path, "w", encoding="utf-8") as f:
            _json.dump(path_summary, f, ensure_ascii=False, indent=2)
        result["files"]["path_summary"] = str(path_path)

        # DOT source
        dot_path = out / "research_graph.dot"
        GraphExporter.to_dot_file(graph, str(dot_path))
        result["files"]["dot"] = str(dot_path)

        # Rendered images
        if render_images:
            rendered = GraphRenderer.from_traces(
                traces, output_dir=str(out), base_name="research_graph"
            )
            for fmt, path in rendered.items():
                if path:
                    result["files"][fmt] = path

    return result


# ------------------------------------------------------------------
# Internal: convergence metric computation (RAW STATS ONLY)
# ------------------------------------------------------------------

def _compute_convergence(
    traces: list[SearchTrace],
    graph,
    depth_analysis,
) -> dict:
    """
    Compute raw convergence-related statistics.

    NO saturation judgment. ONLY raw metrics:
      - New entities per depth layer
      - Cumulative unique count
      - Entity reuse rate per layer
      - Branching factor (avg children per node)
      - Leaf-to-total ratio
    """
    # New entities per layer (cumulative)
    cumulative_unique = 0
    new_per_layer: dict = {}
    for d_str, stats in depth_analysis.get("depth_stats", {}).items():
        cumulative_unique = stats.get("new_entity_count", 0) + (
            new_per_layer.get(str(int(d_str) - 1), {}).get("cumulative_unique", 0)
            if int(d_str) > 0 else 0
        )
        new_per_layer[str(int(d_str))] = {
            "new_count": stats.get("new_entity_count", 0),
            "cumulative_unique": cumulative_unique,
        }

    # Branching factor (avg children per non-leaf node)
    adj = TreeBuilder.get_adjacency(graph)
    non_leaf_children = [len(children) for node_id, children in adj.items() if children]
    avg_branching = (
        sum(non_leaf_children) / len(non_leaf_children)
        if non_leaf_children else 0.0
    )

    # Leaf ratio
    leaf_count = sum(1 for n in graph.nodes if n.is_leaf)
    total_nodes = len(graph.nodes)
    leaf_ratio = leaf_count / max(total_nodes, 1)

    return {
        "new_entities_per_layer": new_per_layer,
        "avg_branching_factor": round(avg_branching, 4),
        "leaf_node_count": leaf_count,
        "total_node_count": total_nodes,
        "leaf_ratio": round(leaf_ratio, 4),
        "total_traces": len(traces),
        "max_depth": depth_analysis.get("max_depth", 0),
        "convergence_rate": depth_analysis.get("convergence_rate", 0),
    }
