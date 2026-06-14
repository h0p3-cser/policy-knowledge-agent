"""
SearchTrace Recorder — records every entity discovery event.
NO DEDUP — duplicates are research data for saturation analysis.

Also includes:
  - EntityOccurrence tracking
  - KnowledgeSaturationAnalyzer
  - StopCondition (stub)
"""

from __future__ import annotations
from datetime import datetime
from typing import Optional

from agent.tree_models import SearchTrace
from agent.tree_store import TreeStore


class TraceRecorder:
    """Records every discovery event to SearchTrace. Never dedup."""

    def __init__(self, tree_store: TreeStore) -> None:
        self.store = tree_store
        self._step_counter: int = 0

    @property
    def next_step(self) -> int:
        self._step_counter += 1
        return self._step_counter

    def record(
        self,
        entity: str,
        entity_type: str,
        parent_entity: Optional[str],
        depth: int,
        path: list[str],
        discovered_from: str,
        evidence_ids: list[str] | None = None,
    ) -> SearchTrace:
        """Record one discovery event. Returns the Trace for further use."""
        trace = SearchTrace(
            entity=entity,
            entity_type=entity_type,
            parent_entity=parent_entity,
            depth=depth,
            step_index=self.next_step,
            path=list(path),
            discovered_from=discovered_from,
            evidence_ids=evidence_ids or [],
            timestamp=datetime.now().isoformat(),
        )
        self.store.add_trace(trace)

        # Also update occurrence stats
        self.store.update_occurrence(
            entity_name=entity,
            entity_type=entity_type,
            depth=depth,
            path=path,
        )

        return trace

    def get_all_traces(self) -> list[dict]:
        return self.store.get_traces()

    def get_unique_entities(self) -> set[str]:
        return self.store.unique_entities_in_traces()


# ---------------------------------------------------------------------------
# KnowledgeSaturationAnalyzer
# ---------------------------------------------------------------------------
