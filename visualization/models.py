"""
Data models for the visualization module.
All models use Pydantic v2.

Note: SearchTrace is defined here as the input contract.
It is NOT stored in agent/models.py to avoid modifying the existing system.
"""

from __future__ import annotations
from typing import Optional
from datetime import datetime
from uuid import uuid4
from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# SearchTrace — input data contract (defined here, not in agent/models.py)
# ---------------------------------------------------------------------------

class SearchTrace(BaseModel):
    """
    A single search trace record produced by the search system.
    Captures one step in a multi-hop entity expansion chain.
    """
    trace_id: str
    """Unique identifier for this trace step."""

    entity: str
    """The entity discovered at this step."""

    parent_entity: Optional[str] = None
    """The entity from which this entity was derived (None for root)."""

    depth: int = 0
    """Depth in the expansion tree (0 = root policy keyword)."""

    step_index: int = 0
    """Global step counter."""

    path: list[str] = Field(default_factory=list)
    """Full ancestor chain from root to this entity."""

    timestamp: Optional[str] = None
    """ISO-format timestamp of when this trace was recorded."""


# ---------------------------------------------------------------------------
# Internal graph representation
# ---------------------------------------------------------------------------

class GraphNode(BaseModel):
    """A node in the reconstructed tree/DAG."""
    id: str
    label: str
    depth: int
    is_root: bool = False
    is_leaf: bool = False
    first_seen_step: int = 0
    occurrence_count: int = 1
    paths: list[list[str]] = Field(default_factory=list)


class GraphEdge(BaseModel):
    """A directed edge in the reconstructed tree/DAG."""
    source: str
    target: str
    relation: str = "expands_to"
    depth: int = 0
    trace_ids: list[str] = Field(default_factory=list)


class ReconstructedGraph(BaseModel):
    """Complete reconstructed graph from SearchTrace data."""
    nodes: list[GraphNode] = Field(default_factory=list)
    edges: list[GraphEdge] = Field(default_factory=list)
    root_id: str = ""
    total_traces: int = 0
    max_depth: int = 0
    is_dag: bool = False


# ---------------------------------------------------------------------------
# Depth statistics
# ---------------------------------------------------------------------------

class DepthLayerStats(BaseModel):
    """Statistics for a single depth layer."""
    depth: int
    node_count: int
    new_entity_count: int
    repeat_rate: float
    entities: list[str] = Field(default_factory=list)


class DepthAnalysis(BaseModel):
    """Complete depth-layer analysis."""
    depth_stats: dict[int, DepthLayerStats] = Field(default_factory=dict)
    total_unique_entities: int = 0
    total_nodes: int = 0
    max_depth: int = 0
    convergence_rate: float = 0.0


# ---------------------------------------------------------------------------
# Export formats
# ---------------------------------------------------------------------------

class JsonGraphExport(BaseModel):
    """JSON-serializable graph for external consumption."""
    nodes: list[dict] = Field(default_factory=list)
    edges: list[dict] = Field(default_factory=list)
    metadata: dict = Field(default_factory=dict)


class ResearchExport(BaseModel):
    """
    Complete research export bundle.
    Contains graph, depth statistics, and raw convergence metrics.
    No saturation judgment — only raw statistics.
    """
    graph: JsonGraphExport = Field(default_factory=JsonGraphExport)
    depth_analysis: DepthAnalysis = Field(default_factory=DepthAnalysis)
    convergence_metrics: dict = Field(default_factory=dict)
    exported_at: str = Field(default_factory=lambda: datetime.now().isoformat())
    trace_count: int = 0
