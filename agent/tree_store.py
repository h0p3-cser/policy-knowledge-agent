"""
Tree Discovery Store — append-only JSON persistence for tree framework data.

Files (all under memory/):
  search_nodes.json       — SearchNode records
  search_trace.json       — SearchTrace records (NO DEDUP)
  thread_state.json       — ThreadState (single active, history preserved)
  saturation_metrics.json  — SaturationMetrics per depth
  entity_occurrence.json  — EntityOccurrence stats

Follows the same pattern as MemoryStore: _load / _save_list / _append.
Does NOT modify MemoryStore.
"""

from __future__ import annotations
import json
from pathlib import Path
from typing import Optional

from agent.tree_models import (
    SearchNode, SearchTrace, ThreadState, EntityOccurrence, SaturationMetrics,
)


class TreeStore:
    """Append-only JSON store for tree discovery framework data."""

    def __init__(self, base_dir: str | Path = "") -> None:
        if not base_dir:
            base_dir = Path(__file__).resolve().parent.parent / "memory"
        self.base = Path(base_dir)
        self.base.mkdir(parents=True, exist_ok=True)

        self._paths = {
            "search_nodes": self.base / "search_nodes.json",
            "search_trace": self.base / "search_trace.json",
            "thread_state": self.base / "thread_state.json",
            "saturation_metrics": self.base / "saturation_metrics.json",
            "entity_occurrence": self.base / "entity_occurrence.json",
        }

    # ---- helpers (same pattern as MemoryStore) -----------------------------

    def _load(self, key: str) -> list[dict]:
        path = self._paths[key]
        if not path.exists():
            return []
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, list) else []
        except (json.JSONDecodeError, FileNotFoundError):
            return []

    def _save_list(self, key: str, items: list[dict]) -> None:
        path = self._paths[key]
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(items, f, ensure_ascii=False, indent=2)

    def _append(self, key: str, item: dict) -> None:
        items = self._load(key)
        items.append(item)
        self._save_list(key, items)

    # ---- SearchNode -------------------------------------------------------

    def add_node(self, node: SearchNode) -> None:
        self._append("search_nodes", node.model_dump())

    def get_nodes(self) -> list[dict]:
        return self._load("search_nodes")

    def get_node(self, node_id: str) -> dict | None:
        for n in self._load("search_nodes"):
            if n.get("id") == node_id:
                return n
        return None

    def get_children(self, parent_name: str) -> list[dict]:
        return [n for n in self._load("search_nodes") if n.get("parent_entity") == parent_name]

    def get_nodes_by_depth(self, depth: int) -> list[dict]:
        return [n for n in self._load("search_nodes") if n.get("depth") == depth]

    def get_node_by_entity(self, entity_name: str) -> dict | None:
        for n in self._load("search_nodes"):
            if n.get("entity_name") == entity_name:
                return n
        return None

    # ---- SearchTrace (NO DEDUP — keep all) ---------------------------------

    def add_trace(self, trace: SearchTrace) -> None:
        self._append("search_trace", trace.model_dump())

    def get_traces(self) -> list[dict]:
        return self._load("search_trace")

    def get_traces_by_entity(self, entity: str) -> list[dict]:
        return [t for t in self._load("search_trace") if t.get("entity") == entity]

    def get_traces_by_depth(self, depth: int) -> list[dict]:
        return [t for t in self._load("search_trace") if t.get("depth") == depth]

    def get_traces_by_step_range(self, start: int, end: int) -> list[dict]:
        return [
            t for t in self._load("search_trace")
            if start <= t.get("step_index", 0) <= end
        ]

    def trace_count(self) -> int:
        return len(self._load("search_trace"))

    def unique_entities_in_traces(self) -> set[str]:
        return {t.get("entity", "") for t in self._load("search_trace")}

    # ---- ThreadState ------------------------------------------------------

    def save_thread_state(self, state: ThreadState) -> None:
        """Save current thread state (overwrite last)."""
        states = self._load("thread_state")
        # Remove old state with same thread_id
        states = [s for s in states if s.get("thread_id") != state.thread_id]
        states.append(state.model_dump())
        self._save_list("thread_state", states)

    def get_thread_state(self, thread_id: str) -> dict | None:
        for s in self._load("thread_state"):
            if s.get("thread_id") == thread_id:
                return s
        return None

    # ---- SaturationMetrics ------------------------------------------------

    def save_saturation(self, metrics: SaturationMetrics) -> None:
        """Append per-depth metrics."""
        self._append("saturation_metrics", metrics.model_dump())

    def get_saturation(self) -> list[dict]:
        return self._load("saturation_metrics")

    def get_saturation_by_depth(self, depth: int) -> dict | None:
        for m in self._load("saturation_metrics"):
            if m.get("depth") == depth:
                return m
        return None

    # ---- EntityOccurrence --------------------------------------------------

    def update_occurrence(self, entity_name: str, entity_type: str, depth: int, path: list[str]) -> None:
        """Increment occurrence counts for an entity (upsert)."""
        items = self._load("entity_occurrence")
        found = False
        now = datetime.now().isoformat()

        for item in items:
            if item.get("entity_name") == entity_name:
                item["discovered_count"] = item.get("discovered_count", 0) + 1
                item["last_seen"] = now
                if not item.get("first_seen"):
                    item["first_seen"] = now
                # Track unique paths
                path_key = "→".join(path)
                paths_seen: set = set(item.get("_paths_seen", []))
                if path_key not in paths_seen:
                    paths_seen.add(path_key)
                    item["unique_path_count"] = len(paths_seen)
                    item["_paths_seen"] = list(paths_seen)
                # Depth distribution
                dd = item.get("depth_distribution", {})
                dd[str(depth)] = dd.get(str(depth), 0) + 1
                item["depth_distribution"] = dd
                found = True
                break

        if not found:
            items.append({
                "entity_name": entity_name,
                "entity_type": entity_type,
                "discovered_count": 1,
                "unique_path_count": 1,
                "depth_distribution": {str(depth): 1},
                "source_count": 0,
                "first_seen": now,
                "last_seen": now,
                "_paths_seen": ["→".join(path)],
            })

        self._save_list("entity_occurrence", items)

    def get_occurrences(self) -> list[dict]:
        items = self._load("entity_occurrence")
        # Strip internal helper field
        for item in items:
            item.pop("_paths_seen", None)
        return items

    # ---- clear (for testing) -----------------------------------------------

    def clear(self) -> None:
        for key in self._paths:
            self._save_list(key, [])


# needed for update_occurrence
from datetime import datetime
