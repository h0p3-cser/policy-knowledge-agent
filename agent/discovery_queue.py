"""
DiscoveryQueue — BFS-style queue for entity discovery scheduling.

Tree structure + Queue scheduling: the knowledge structure is a tree,
but the task dispatch is via a FIFO queue. No recursion.
"""

from __future__ import annotations
from collections import deque
from typing import Optional

from agent.tree_models import SearchNode


class DiscoveryQueue:
    """FIFO queue of SearchNode objects pending expansion."""

    def __init__(self) -> None:
        self._q: deque[SearchNode] = deque()
        self._pushed_ids: set[str] = set()

    def push(self, node: SearchNode) -> None:
        """Add a node to the expansion queue."""
        if node.id not in self._pushed_ids:
            self._pushed_ids.add(node.id)
            self._q.append(node)

    def pop(self) -> Optional[SearchNode]:
        """Remove and return the next node to expand (FIFO)."""
        try:
            return self._q.popleft()
        except IndexError:
            return None

    def peek(self) -> Optional[SearchNode]:
        """Return next node without removing."""
        try:
            return self._q[0]
        except IndexError:
            return None

    def size(self) -> int:
        """Number of pending nodes."""
        return len(self._q)

    def is_empty(self) -> bool:
        return len(self._q) == 0

    def to_list(self) -> list[SearchNode]:
        return list(self._q)
