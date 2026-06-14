"""
Tree Discovery Framework — Data Models
=======================================

All models for:
  - SearchNode      (tree node in entity discovery)
  - SearchTrace     (immutable discovery event record — NO DEDUP)
  - ThreadState     (per-thread context isolation)
  - EntityOccurrence (duplicate tracking stats)
  - SaturationMetrics (per-depth statistical output)
  - StopCondition   (researcher stub)

Design principles:
  - All fields traceable to source evidence
  - Append-only: never delete or mutate history
  - Path-preserving: full ancestor chain on every node
"""

from __future__ import annotations
from datetime import datetime
from typing import Optional
from uuid import uuid4
from pydantic import BaseModel, Field


def _uid(prefix: str) -> str:
    return f"{prefix}-{uuid4().hex[:8]}"


# ---------------------------------------------------------------------------
# SearchNode — one entity in the discovery tree
# ---------------------------------------------------------------------------

class SearchNode(BaseModel):
    """A discovered entity node in the discovery tree."""
    id: str = Field(default_factory=lambda: _uid("NODE"))
    entity_name: str
    entity_type: str = ""  # 国家 | 企业 | 个人
    parent_entity: Optional[str] = None  # entity_name of the parent; None for root
    root_policy: str = ""  # root policy name
    depth: int = 0  # 0 = root policy, 1 = first-level entity ...
    path: list[str] = Field(default_factory=list)  # full ancestor chain
    source_evidence_ids: list[str] = Field(default_factory=list)
    created_at: str = Field(default_factory=lambda: datetime.now().isoformat())


# ---------------------------------------------------------------------------
# SearchTrace — immutable record of each discovery event (NO DEDUP)
# ---------------------------------------------------------------------------

class SearchTrace(BaseModel):
    """One discovery event. Keep duplicates — they are research data."""
    trace_id: str = Field(default_factory=lambda: _uid("TRACE"))
    entity: str
    entity_type: str = ""
    parent_entity: Optional[str] = None
    depth: int = 0
    step_index: int = 0  # global step counter
    path: list[str] = Field(default_factory=list)
    discovered_from: str = ""  # "llm_inference" | "ecosystem_reasoning" | "entity_extraction"
    evidence_ids: list[str] = Field(default_factory=list)
    timestamp: str = Field(default_factory=lambda: datetime.now().isoformat())


# ---------------------------------------------------------------------------
# ThreadState — per-thread context isolation
# ---------------------------------------------------------------------------

class ThreadState(BaseModel):
    """Independent search thread state. Threads share only the database."""
    thread_id: str = Field(default_factory=lambda: _uid("THREAD"))
    current_node: Optional[str] = None  # current SearchNode.id
    current_depth: int = 0
    visited_entities: list[str] = Field(default_factory=list)
    discovered_entities: list[str] = Field(default_factory=list)  # in this thread
    evidence_ids: list[str] = Field(default_factory=list)
    search_history: list[str] = Field(default_factory=list)  # trace_ids
    compressed_summary: str = ""  # for future context compression
    last_update: str = Field(default_factory=lambda: datetime.now().isoformat())


# ---------------------------------------------------------------------------
# EntityOccurrence — duplicate tracking (NEVER dedup, only count)
# ---------------------------------------------------------------------------

class EntityOccurrence(BaseModel):
    """Tracks how many times each entity was discovered."""
    entity_name: str
    entity_type: str = ""
    discovered_count: int = 0
    unique_path_count: int = 0
    depth_distribution: dict[int, int] = Field(default_factory=dict)  # depth → count
    source_count: int = 0
    first_seen: Optional[str] = None
    last_seen: Optional[str] = None


# ---------------------------------------------------------------------------
# Saturation Metrics — per-depth statistical output
# ---------------------------------------------------------------------------

class SaturationMetrics(BaseModel):
    """Per-depth raw statistics. Researchers compute their own saturation metrics."""
    depth: int = 0
    new_entity_count: int = 0
    repeated_entity_count: int = 0
    new_relation_count: int = 0
    repeated_relation_count: int = 0
    path_count: int = 0
    average_branch_factor: float = 0.0


# ---------------------------------------------------------------------------
# StopCondition — researcher stub (do not implement)
# ---------------------------------------------------------------------------

