"""
Graph Exporter — exports ReconstructedGraph to multiple formats:
- NetworkX (for analysis: degree, centrality, etc.)
- JSON (for external consumption)
- Graphviz DOT (for publication-quality rendering)
"""

from __future__ import annotations
import json as _json
from typing import Optional, Any

from visualization.models import ReconstructedGraph, JsonGraphExport


class GraphExporter:
    """
    Multi-format graph export layer.

    Stateless: each method takes a ReconstructedGraph and returns
    the requested representation.
    """

    # ------------------------------------------------------------------
    # NetworkX Export
    # ------------------------------------------------------------------

    @staticmethod
    def to_networkx(graph: ReconstructedGraph) -> Any:
        """
        Convert ReconstructedGraph to a networkx.DiGraph.

        Returns a networkx.DiGraph with:
          - Node attributes: label, depth, is_root, is_leaf, occurrence_count
          - Edge attributes: relation, depth, trace_ids

        Usage:
            G = GraphExporter.to_networkx(graph)
            print(G.degree())
            print(nx.betweenness_centrality(G))
        """
        import networkx as nx

        G = nx.DiGraph()

        for node in graph.nodes:
            G.add_node(
                node.id,
                label=node.label,
                depth=node.depth,
                is_root=node.is_root,
                is_leaf=node.is_leaf,
                first_seen_step=node.first_seen_step,
                occurrence_count=node.occurrence_count,
            )

        for edge in graph.edges:
            G.add_edge(
                edge.source,
                edge.target,
                relation=edge.relation,
                depth=edge.depth,
                trace_ids=edge.trace_ids,
            )

        return G

    # ------------------------------------------------------------------
    # NetworkX Analysis Helpers (convenience)
    # ------------------------------------------------------------------

    @staticmethod
    def compute_metrics(graph: ReconstructedGraph) -> dict:
        """
        Compute standard graph metrics from the reconstructed graph.
        
        Returns:
            {
              "node_count": int,
              "edge_count": int,
              "max_depth": int,
              "is_dag": bool,
              "degree": {node_label: int},
              "out_degree": {node_label: int},
              "in_degree": {node_label: int},
              "betweenness_centrality": {node_label: float} | None,
              "leaf_nodes": [str],
              "root_nodes": [str],
            }
        """
        G = GraphExporter.to_networkx(graph)
        import networkx as nx

        metrics: dict[str, Any] = {
            "node_count": G.number_of_nodes(),
            "edge_count": G.number_of_edges(),
            "max_depth": graph.max_depth,
            "is_dag": graph.is_dag,
            "degree": {},
            "out_degree": {},
            "in_degree": {},
            "leaf_nodes": [],
            "root_nodes": [],
        }

        # Label-map for readable output
        label_map = {n.id: n.label for n in graph.nodes}

        for nid, deg in G.degree():
            metrics["degree"][label_map.get(nid, nid)] = deg

        for nid, deg in G.out_degree():
            metrics["out_degree"][label_map.get(nid, nid)] = deg

        for nid, deg in G.in_degree():
            metrics["in_degree"][label_map.get(nid, nid)] = deg

        # Betweenness centrality (only for DAGs with >1 node)
        if G.number_of_nodes() > 1:
            try:
                bc = nx.betweenness_centrality(G)
                metrics["betweenness_centrality"] = {
                    label_map.get(nid, nid): round(v, 4)
                    for nid, v in bc.items()
                }
            except Exception:
                metrics["betweenness_centrality"] = None
        else:
            metrics["betweenness_centrality"] = None

        for node in graph.nodes:
            if node.is_leaf:
                metrics["leaf_nodes"].append(node.label)
            if node.is_root:
                metrics["root_nodes"].append(node.label)

        return metrics

    # ------------------------------------------------------------------
    # JSON Export
    # ------------------------------------------------------------------

    @staticmethod
    def to_json(graph: ReconstructedGraph) -> JsonGraphExport:
        """
        Export graph as a clean JSON structure.

        Structure:
        {
          "nodes": [{"id": "...", "label": "...", "depth": 1, ...}],
          "edges": [{"source": "...", "target": "...", "relation": "...", ...}],
          "metadata": {"node_count": ..., "edge_count": ..., "max_depth": ..., "is_dag": ...}
        }
        """
        nodes = []
        for n in graph.nodes:
            nodes.append({
                "id": n.id,
                "label": n.label,
                "depth": n.depth,
                "is_root": n.is_root,
                "is_leaf": n.is_leaf,
                "first_seen_step": n.first_seen_step,
                "occurrence_count": n.occurrence_count,
                "path_count": len(n.paths),
            })

        edges = []
        for e in graph.edges:
            edges.append({
                "source": e.source,
                "target": e.target,
                "relation": e.relation,
                "depth": e.depth,
                "trace_ids": e.trace_ids,
            })

        metadata = {
            "node_count": len(nodes),
            "edge_count": len(edges),
            "max_depth": graph.max_depth,
            "is_dag": graph.is_dag,
            "root_id": graph.root_id,
            "total_traces": graph.total_traces,
        }

        return JsonGraphExport(nodes=nodes, edges=edges, metadata=metadata)

    @staticmethod
    def to_json_string(graph: ReconstructedGraph, indent: int = 2) -> str:
        """Export graph as a JSON string."""
        export = GraphExporter.to_json(graph)
        return _json.dumps(export.model_dump(), ensure_ascii=False, indent=indent)

    @staticmethod
    def to_json_file(graph: ReconstructedGraph, filepath: str) -> None:
        """Export graph to a JSON file."""
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(GraphExporter.to_json_string(graph))

    # ------------------------------------------------------------------
    # Graphviz DOT Export (for publication-quality rendering)
    # ------------------------------------------------------------------

    @staticmethod
    def to_dot(
        graph: ReconstructedGraph,
        title: str = "Search Trace Graph",
        rankdir: str = "TB",
        node_fontsize: int = 10,
        edge_fontsize: int = 8,
    ) -> str:
        """
        Generate a Graphviz DOT-format string from the reconstructed graph.

        Args:
            graph: The reconstructed graph.
            title: Graph title / label.
            rankdir: Layout direction: 'TB' (top→bottom), 'LR' (left→right).
            node_fontsize: Font size for node labels.
            edge_fontsize: Font size for edge labels.

        Returns:
            A valid DOT-format string.
        """
        lines = ["digraph G {"]
        lines.append(f'  label="{title}";')
        lines.append(f'  rankdir={rankdir};')
        lines.append(f'  labelloc=t;')
        lines.append(f'  fontsize=14;')
        lines.append(f'  node [shape=box, style=rounded, fontname="Helvetica", fontsize={node_fontsize}];')
        lines.append(f'  edge [fontname="Helvetica", fontsize={edge_fontsize}, color="#555555"];')
        lines.append("")

        # Color by depth
        depth_colors = [
            "#E3F2FD", "#BBDEFB", "#90CAF9", "#64B5F6",
            "#42A5F5", "#2196F3", "#1E88E5", "#1976D2",
            "#1565C0", "#0D47A1",
        ]

        for node in graph.nodes:
            color = depth_colors[min(node.depth, len(depth_colors) - 1)]
            root_style = ', penwidth=2, color="#FF5722"' if node.is_root else ""
            leaf_style = ', style="rounded,dashed"' if node.is_leaf else ""
            shape = "doubleoctagon" if node.is_root else "box"
            lines.append(
                f'  "{node.id}" [label="{node.label}\\n(d={node.depth}, ×{node.occurrence_count})"'
                f', shape={shape}, fillcolor="{color}", style=filled{root_style}{leaf_style}];'
            )

        lines.append("")
        for edge in graph.edges:
            trace_count = len(edge.trace_ids)
            label = f' [label="d{edge.depth}"]' if trace_count <= 1 else f' [label="d{edge.depth} (×{trace_count})"]'
            lines.append(f'  "{edge.source}" -> "{edge.target}"{label};')

        lines.append("}")
        return "\n".join(lines)

    @staticmethod
    def to_dot_file(graph: ReconstructedGraph, filepath: str, **kwargs) -> None:
        """Write DOT source to a file."""
        dot_source = GraphExporter.to_dot(graph, **kwargs)
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(dot_source)

    # ------------------------------------------------------------------
    # Graphviz Rendering (requires `dot` binary)
    # ------------------------------------------------------------------

    @staticmethod
    def render_image(
        graph: ReconstructedGraph,
        output_path: str,
        fmt: str = "png",
        **dot_kwargs,
    ) -> Optional[str]:
        """
        Render the graph as a static image using graphviz.

        Args:
            graph: The reconstructed graph.
            output_path: File path for the output image (e.g., 'graph.png').
            fmt: Output format: 'png', 'svg', 'pdf'.
            **dot_kwargs: Passed to to_dot().

        Returns:
            output_path on success, None on failure (e.g., dot binary not found).

        Requires:
            System `dot` binary (part of graphviz). Install: brew install graphviz
        """
        import subprocess
        import tempfile
        import os

        dot_source = GraphExporter.to_dot(graph, **dot_kwargs)

        # Write DOT to temp file
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".dot", delete=False, encoding="utf-8"
        ) as f:
            f.write(dot_source)
            dot_path = f.name

        try:
            result = subprocess.run(
                ["dot", f"-T{fmt}", dot_path, "-o", output_path],
                capture_output=True,
                text=True,
                timeout=30,
            )
            if result.returncode != 0:
                # dot not found or error
                if "No such file" in (result.stderr or ""):
                    print("[WARN] `dot` binary not found. Install: brew install graphviz")
                else:
                    print(f"[WARN] graphviz render error: {result.stderr}")
                return None
            return output_path
        except FileNotFoundError:
            print("[WARN] `dot` binary not found. Install: brew install graphviz")
            return None
        except Exception as e:
            print(f"[WARN] graphviz render failed: {e}")
            return None
        finally:
            try:
                os.unlink(dot_path)
            except OSError:
                pass
