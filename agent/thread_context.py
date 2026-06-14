"""
ThreadContext — per-thread state manager.

Each search thread maintains independent state.
Threads do NOT share context — only the database (TreeStore).
"""

from __future__ import annotations
from datetime import datetime
from typing import Optional

from agent.tree_models import ThreadState
from agent.tree_store import TreeStore


class ThreadContext:
    """Manages a single thread's isolated state."""

    def __init__(self, tree_store: TreeStore, thread_id: str = "") -> None:
        self.store = tree_store
        if thread_id:
            # Restore existing thread
            saved = self.store.get_thread_state(thread_id)
            if saved:
                self.state = ThreadState(**saved)
            else:
                self.state = ThreadState(thread_id=thread_id)
        else:
            self.state = ThreadState()
        self._flush()

    # ---- accessors --------------------------------------------------------

    @property
    def thread_id(self) -> str:
        return self.state.thread_id

    @property
    def current_depth(self) -> int:
        return self.state.current_depth

    @property
    def visited(self) -> list[str]:
        return self.state.visited_entities

    def has_visited(self, entity: str) -> bool:
        return entity in self.state.visited_entities

    # ---- mutations --------------------------------------------------------

    def mark_visited(self, entity: str) -> None:
        if entity not in self.state.visited_entities:
            self.state.visited_entities.append(entity)

    def add_discovered(self, entity: str) -> None:
        if entity not in self.state.discovered_entities:
            self.state.discovered_entities.append(entity)

    def set_current(self, node_id: str, depth: int) -> None:
        self.state.current_node = node_id
        self.state.current_depth = depth

    def add_evidence(self, ev_id: str) -> None:
        if ev_id not in self.state.evidence_ids:
            self.state.evidence_ids.append(ev_id)

    def add_to_history(self, trace_id: str) -> None:
        self.state.search_history.append(trace_id)

    def update_summary(self, text: str) -> None:
        self.state.compressed_summary = text

    def _flush(self) -> None:
        """Persist state to store."""
        self.state.last_update = datetime.now().isoformat()
        self.store.save_thread_state(self.state)

    def save(self) -> None:
        self._flush()

    # ---- stats ------------------------------------------------------------

    def stats(self) -> dict:
        return {
            "thread_id": self.state.thread_id,
            "current_depth": self.state.current_depth,
            "visited_count": len(self.state.visited_entities),
            "discovered_count": len(self.state.discovered_entities),
            "evidence_count": len(self.state.evidence_ids),
            "history_steps": len(self.state.search_history),
        }
