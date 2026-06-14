"""
Graph Renderer — static and interactive visualization of ReconstructedGraph.

Supports:
  - Static image export (via graphviz `dot` binary)
  - Matplotlib fallback (no external binary needed)
  - Interactive HTML export (via pyvis)
"""

from __future__ import annotations
from typing import Optional

from visualization.models import ReconstructedGraph, SearchTrace
from visualization.tree_builder import TreeBuilder
from visualization.graph_exporter import GraphExporter


class GraphRenderer:
    """
    Multi-backend graph renderer.

    Each method is stateless and takes a ReconstructedGraph as input.
    """

    # ------------------------------------------------------------------
    # Graphviz static render (requires `dot` binary)
    # ------------------------------------------------------------------

    @staticmethod
    def render_static(
        graph: ReconstructedGraph,
        output_path: str = "search_trace_graph.png",
        fmt: str = "png",
        title: str = "Search Trace Graph",
        rankdir: str = "TB",
    ) -> Optional[str]:
        """
        Render a static image via graphviz dot.

        Args:
            graph: Reconstructed graph.
            output_path: Output file path.
            fmt: 'png', 'svg', 'pdf'.
            title: Graph title.
            rankdir: 'TB' (top→bottom) or 'LR' (left→right).

        Returns:
            output_path on success, None on failure.
        """
        return GraphExporter.render_image(
            graph,
            output_path=output_path,
            fmt=fmt,
            title=title,
            rankdir=rankdir,
        )

    # ------------------------------------------------------------------
    # Matplotlib fallback render (no external binary needed)
    # ------------------------------------------------------------------

    @staticmethod
    def render_matplotlib(
        graph: ReconstructedGraph,
        output_path: str = "search_trace_graph_mpl.png",
        figsize: tuple = (16, 10),
        dpi: int = 150,
    ) -> Optional[str]:
        """
        Render the graph using matplotlib + networkx layout.

        Always works — no external binary required.
        Uses a layered (hierarchical) layout for tree/DAG structure.

        Args:
            graph: Reconstructed graph.
            output_path: Output file path.
            figsize: Figure size in inches.
            dpi: Resolution.

        Returns:
            output_path on success, None on failure.
        """
        try:
            import matplotlib
            matplotlib.use("Agg")
            import matplotlib.pyplot as plt
            import networkx as nx

            G = GraphExporter.to_networkx(graph)

            if G.number_of_nodes() == 0:
                print("[WARN] Empty graph, nothing to render.")
                return None

            fig, ax = plt.subplots(figsize=figsize, dpi=dpi)

            # Use hierarchical layout for tree/DAG
            try:
                pos = nx.nx_agraph.graphviz_layout(G, prog="dot")
            except Exception:
                # Fallback: layered layout by depth
                pos = GraphRenderer._layered_layout(G, graph)

            # Node colors by depth
            depth_colors = [
                "#E3F2FD", "#BBDEFB", "#90CAF9", "#64B5F6",
                "#42A5F5", "#2196F3", "#1E88E5", "#1976D2",
            ]
            node_colors = []
            for nid in G.nodes():
                d = G.nodes[nid].get("depth", 0)
                node_colors.append(depth_colors[min(d, len(depth_colors) - 1)])

            # Draw
            nx.draw_networkx_nodes(
                G, pos, ax=ax,
                node_color=node_colors,
                node_size=1200,
                edgecolors="#333333",
                linewidths=1.5,
            )
            nx.draw_networkx_edges(
                G, pos, ax=ax,
                edge_color="#888888",
                arrows=True,
                arrowsize=15,
                width=1.2,
                arrowstyle="-|>",
            )

            # Labels
            labels = {nid: G.nodes[nid].get("label", nid) for nid in G.nodes()}
            nx.draw_networkx_labels(
                G, pos, ax=ax,
                labels=labels,
                font_size=8,
                font_family="sans-serif",
            )

            ax.set_title("Search Trace Graph", fontsize=14, fontweight="bold")
            ax.axis("off")
            plt.tight_layout()

            fig.savefig(output_path, dpi=dpi, bbox_inches="tight")
            plt.close(fig)
            return output_path

        except ImportError as e:
            print(f"[WARN] matplotlib not available: {e}")
            return None
        except Exception as e:
            print(f"[WARN] matplotlib render failed: {e}")
            return None

    @staticmethod
    def _layered_layout(G, graph: ReconstructedGraph) -> dict:
        """Compute a layered (top-to-bottom) layout based on depth."""
        import networkx as nx

        # Group nodes by depth
        layers: dict[int, list] = {}
        for nid in G.nodes():
            d = G.nodes[nid].get("depth", 0)
            layers.setdefault(d, []).append(nid)

        pos = {}
        for d, nodes in sorted(layers.items()):
            y = -d  # top = depth 0
            n = len(nodes)
            for i, nid in enumerate(nodes):
                x = (i - (n - 1) / 2) * 2.0
                pos[nid] = (x, y)

        return pos

    # ------------------------------------------------------------------
    # Interactive HTML render (pyvis)
    # ------------------------------------------------------------------

    @staticmethod
    def render_interactive(
        graph: ReconstructedGraph,
        output_path: str = "search_trace_graph.html",
        height: str = "600px",
        width: str = "100%",
        bgcolor: str = "#ffffff",
    ) -> Optional[str]:
        """
        Render an interactive HTML graph using pyvis.

        The output is a self-contained HTML file that can be opened
        in any browser. Supports zoom, pan, drag, and click.

        Args:
            graph: Reconstructed graph.
            output_path: Output HTML file path.
            height: Canvas height CSS value.
            width: Canvas width CSS value.
            bgcolor: Background color.

        Returns:
            output_path on success, None on failure.
        """
        try:
            from pyvis.network import Network

            G_nx = GraphExporter.to_networkx(graph)

            net = Network(
                height=height,
                width=width,
                bgcolor=bgcolor,
                directed=True,
            )

            # Configure physics for hierarchical layout
            net.set_options("""
            {
              "layout": {
                "hierarchical": {
                  "enabled": true,
                  "direction": "UD",
                  "sortMethod": "directed",
                  "levelSeparation": 120,
                  "nodeSpacing": 100
                }
              },
              "physics": {
                "hierarchicalRepulsion": {
                  "centralGravity": 0.0,
                  "springLength": 150,
                  "springStrength": 0.01,
                  "nodeDistance": 100
                },
                "minVelocity": 0.75,
                "solver": "hierarchicalRepulsion"
              }
            }
            """)

            # Add nodes with depth-based coloring
            depth_colors = [
                "#E3F2FD", "#BBDEFB", "#90CAF9", "#64B5F6",
                "#42A5F5", "#2196F3", "#1E88E5", "#1976D2",
            ]
            for nid, data in G_nx.nodes(data=True):
                label = data.get("label", nid)
                d = data.get("depth", 0)
                color = depth_colors[min(d, len(depth_colors) - 1)]
                title = (
                    f"Depth: {d}\n"
                    f"Occurrences: {data.get('occurrence_count', 1)}\n"
                    f"ID: {nid}"
                )
                net.add_node(nid, label=label, title=title, color=color)

            for src, dst, data in G_nx.edges(data=True):
                net.add_edge(src, dst, title=f"Depth: {data.get('depth', '?')}")

            net.save_graph(output_path)
            return output_path

        except ImportError:
            print("[WARN] pyvis not installed. Install: pip install pyvis")
            return None
        except Exception as e:
            print(f"[WARN] pyvis render failed: {e}")
            return None

    # ------------------------------------------------------------------
    # Convenience: render from traces directly
    # ------------------------------------------------------------------

    @staticmethod
    def from_traces(
        traces: list[SearchTrace],
        output_dir: str = ".",
        base_name: str = "search_trace_graph",
    ) -> dict:
        """
        One-shot: build graph from traces and render all available formats.

        Returns:
            {
              "graphviz": path | None,
              "matplotlib": path | None,
              "interactive": path | None,
              "json": path | None,
              "dot": path | None,
            }
        """
        import os

        # Build graph
        builder = TreeBuilder()
        graph = builder.build(traces)

        results: dict = {}

        # Graphviz static
        gv_path = os.path.join(output_dir, f"{base_name}.png")
        results["graphviz"] = GraphRenderer.render_static(graph, gv_path)

        # Matplotlib static
        mpl_path = os.path.join(output_dir, f"{base_name}_mpl.png")
        results["matplotlib"] = GraphRenderer.render_matplotlib(graph, mpl_path)

        # Pyvis interactive
        html_path = os.path.join(output_dir, f"{base_name}.html")
        results["interactive"] = GraphRenderer.render_interactive(graph, html_path)

        # JSON
        json_path = os.path.join(output_dir, f"{base_name}.json")
        GraphExporter.to_json_file(graph, json_path)
        results["json"] = json_path

        # DOT source
        dot_path = os.path.join(output_dir, f"{base_name}.dot")
        GraphExporter.to_dot_file(graph, dot_path)
        results["dot"] = dot_path

        return results
