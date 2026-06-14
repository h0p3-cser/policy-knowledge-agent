"""
Hypothesis-Driven Search Queue — schedules search tasks from hypothesis questions.

Extends the existing DiscoveryQueue with:
  - Priority by question type (upstream > downstream > impact_path > anomaly)
  - Question-to-search-query conversion
  - Deduplication of semantically similar queries
  - Trace-preserving queue operations
"""

from __future__ import annotations
from collections import deque
from typing import Optional

from agent.question_strategies import HypothesisQuestion


class HypothesisSearchTask:
    """A single search task derived from a hypothesis question."""

    def __init__(
        self,
        task_id: str,
        search_query: str,
        source_question: HypothesisQuestion,
        source_entity: str,
        depth: int,
        path: list[str],
        priority: int = 0,
    ):
        self.task_id = task_id
        self.search_query = search_query
        self.source_question = source_question
        self.source_entity = source_entity
        self.depth = depth
        self.path = list(path)
        self.priority = priority  # lower = higher priority

    def to_dict(self) -> dict:
        return {
            "task_id": self.task_id,
            "search_query": self.search_query,
            "question_type": self.source_question.question_type,
            "source_entity": self.source_entity,
            "depth": self.depth,
            "path": self.path,
            "priority": self.priority,
        }


class HypothesisSearchQueue:
    """
    Priority queue for hypothesis-driven search tasks.

    Priority order: upstream(0) > downstream(1) > impact_path(2) > anomaly(3)
    Within same priority: FIFO.

    Deduplicates search queries that share >80% character overlap.
    """

    # Priority mapping for question types
    _PRIORITY = {
        "upstream": 0,
        "downstream": 1,
        "impact_path": 2,
        "anomaly": 3,
    }

    def __init__(self) -> None:
        # Internal: list of deques, one per priority level
        self._lanes: list[deque[HypothesisSearchTask]] = [
            deque() for _ in range(len(self._PRIORITY))
        ]
        self._pushed_queries: set[str] = set()
        self._task_counter: int = 0

    @property
    def total_size(self) -> int:
        return sum(len(lane) for lane in self._lanes)

    def is_empty(self) -> bool:
        return self.total_size == 0

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def enqueue_from_questions(
        self,
        questions: dict[str, list[HypothesisQuestion]],
        depth: int,
        path: list[str],
    ) -> int:
        """
        Enqueue all hypothesis questions as search tasks.

        Args:
            questions: {entity_name: [HypothesisQuestion, ...]}
            depth: Current expansion depth.
            path: Current ancestor chain.

        Returns:
            Number of new tasks enqueued.
        """
        count = 0
        for entity, qs in questions.items():
            for q in qs:
                if self._enqueue_one(q, entity, depth, path):
                    count += 1
        return count

    def enqueue_single(
        self,
        question: HypothesisQuestion,
        source_entity: str,
        depth: int,
        path: list[str],
    ) -> bool:
        """Enqueue a single hypothesis question."""
        return self._enqueue_one(question, source_entity, depth, path)

    def dequeue(self) -> Optional[HypothesisSearchTask]:
        """Pop the highest-priority task (FIFO within same priority)."""
        for lane in self._lanes:
            if lane:
                return lane.popleft()
        return None

    def dequeue_all(self) -> list[HypothesisSearchTask]:
        """Dequeue all tasks in priority order."""
        tasks: list[HypothesisSearchTask] = []
        while not self.is_empty():
            t = self.dequeue()
            if t:
                tasks.append(t)
        return tasks

    def peek(self) -> Optional[HypothesisSearchTask]:
        """Return next task without removing it."""
        for lane in self._lanes:
            if lane:
                return lane[0]
        return None

    def stats(self) -> dict:
        """Queue statistics."""
        return {
            "total_pending": self.total_size,
            "by_priority": {
                "upstream": len(self._lanes[0]),
                "downstream": len(self._lanes[1]),
                "impact_path": len(self._lanes[2]),
                "anomaly": len(self._lanes[3]),
            },
            "total_enqueued": self._task_counter,
        }

    def clear(self) -> None:
        """Clear all pending tasks."""
        for lane in self._lanes:
            lane.clear()
        self._pushed_queries.clear()

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _enqueue_one(
        self,
        question: HypothesisQuestion,
        source_entity: str,
        depth: int,
        path: list[str],
    ) -> bool:
        """Enqueue a single question if not already queued (dedup)."""
        # Build search query
        search_query = self._to_query(question.question, source_entity)

        # Dedup check: skip if query is >80% similar to an existing one
        if self._is_duplicate(search_query):
            return False

        self._task_counter += 1
        priority = self._PRIORITY.get(question.question_type, 3)

        task = HypothesisSearchTask(
            task_id=f"TASK-{self._task_counter:04d}",
            search_query=search_query,
            source_question=question,
            source_entity=source_entity,
            depth=depth,
            path=path,
            priority=priority,
        )
        self._lanes[priority].append(task)
        self._pushed_queries.add(search_query)
        return True

    @staticmethod
    def _to_query(question: str, entity: str) -> str:
        """Convert question to search query string."""
        q = question.replace("？", "").replace("?", "").strip()
        if entity not in q:
            q = f"{entity} {q}"
        return q[:80]

    def _is_duplicate(self, query: str) -> bool:
        """
        Check if a query is semantically similar to an existing one.
        Uses character overlap ratio (>80%).
        """
        if not query:
            return True
        for existing in self._pushed_queries:
            overlap = len(set(query) & set(existing))
            max_len = max(len(query), len(existing))
            if max_len > 0 and overlap / max_len > 0.8:
                return True
        return False
