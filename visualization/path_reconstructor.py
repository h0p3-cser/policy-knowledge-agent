"""
Path Reconstructor — traces full ancestor paths from any entity.

Supports:
  - Single-entity path backtracking
  - Multi-path merging
  - Path deduplication & frequency analysis
"""

from __future__ import annotations
from collections import defaultdict

from visualization.models import SearchTrace, ReconstructedGraph


class PathReconstructor:
    """
    Pure-function path reconstruction engine.

    Reconstructs full ancestor chains for any entity found in traces.
    """

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def paths_for_entity(self, entity: str, traces: list[SearchTrace]) -> list[list[str]]:
        """
        Find all ancestor paths that end at the given entity.

        Args:
            entity: The entity name to look up.
            traces: All SearchTrace records.

        Returns:
            List of paths, each a list of entity names from root to the target.
            Deduplicated. Sorted by length ascending.
        """
        # Collect traces where this entity appears
        target_traces = [t for t in traces if t.entity == entity]

        paths: list[list[str]] = []
        seen: set[tuple[str, ...]] = set()

        for t in target_traces:
            if t.path:
                path_tuple = tuple(t.path)
                if path_tuple not in seen:
                    seen.add(path_tuple)
                    paths.append(list(t.path))

        # Sort by length
        paths.sort(key=len)
        return paths

    def all_paths(self, traces: list[SearchTrace]) -> dict[str, list[list[str]]]:
        """
        Build a complete path index: entity → all paths that reach it.

        Returns:
            {entity_name: [ [root, ..., entity], ... ]}
        """
        entity_to_paths: dict[str, list[list[str]]] = defaultdict(list)
        seen: dict[str, set[tuple[str, ...]]] = defaultdict(set)

        for t in traces:
            if t.path:
                path_tuple = tuple(t.path)
                if path_tuple not in seen[t.entity]:
                    seen[t.entity].add(path_tuple)
                    entity_to_paths[t.entity].append(list(t.path))

        # Sort each entity's paths
        for entity in entity_to_paths:
            entity_to_paths[entity].sort(key=len)

        return dict(entity_to_paths)

    def path_frequency(self, traces: list[SearchTrace]) -> dict[tuple[str, ...], int]:
        """
        Count how many times each full path appears in traces.

        Returns:
            {(root, mid1, ..., entity): count}
        """
        freq: dict[tuple[str, ...], int] = defaultdict(int)
        for t in traces:
            if t.path:
                freq[tuple(t.path)] += 1
        return dict(sorted(freq.items(), key=lambda x: -x[1]))

    def downstream_entities(
        self, entity: str, traces: list[SearchTrace]
    ) -> list[str]:
        """
        Find all entities that were discovered from the given entity.

        I.e., entities that have `entity` in their path after the entity itself.
        """
        downstream: set[str] = set()
        for t in traces:
            if t.path and entity in t.path:
                idx = t.path.index(entity)
                # All entities in the path after `entity`
                for later in t.path[idx + 1:]:
                    downstream.add(later)
        return sorted(downstream)

    def path_summary(self, traces: list[SearchTrace]) -> dict:
        """
        Produce a summary of all paths for research analysis.

        Returns:
            {
              "total_paths": int,
              "unique_paths": int,
              "max_path_length": int,
              "avg_path_length": float,
              "most_common_paths": [(path_tuple, count), ...],
              "deepest_entities": [entity_name, ...],
            }
        """
        all_paths = self.all_paths(traces)
        freq = self.path_frequency(traces)

        total = sum(len(paths) for paths in all_paths.values())
        unique = len(freq)

        lengths = [len(k) for k in freq.keys()]
        max_len = max(lengths) if lengths else 0
        avg_len = sum(lengths) / max(len(lengths), 1)

        top_paths = sorted(freq.items(), key=lambda x: -x[1])[:10]

        # Deepest entities (longest paths)
        deepest = sorted(
            [(entity, max(len(p) for p in paths)) for entity, paths in all_paths.items()],
            key=lambda x: -x[1],
        )[:10]

        return {
            "total_paths": total,
            "unique_paths": unique,
            "max_path_length": max_len,
            "avg_path_length": round(avg_len, 2),
            "most_common_paths": [
                {"path": list(k), "count": v} for k, v in top_paths
            ],
            "deepest_entities": [
                {"entity": e, "max_depth": d} for e, d in deepest
            ],
        }

    # ------------------------------------------------------------------
    # Path merging utilities
    # ------------------------------------------------------------------

    @staticmethod
    def merge_paths(paths: list[list[str]]) -> list[list[str]]:
        """
        Merge overlapping paths into a minimal set.
        Removes sub-paths that are prefixes of longer paths.

        Args:
            paths: List of paths (each is a list of entity names).

        Returns:
            Minimal list of paths (no path is a prefix of another).
        """
        if not paths:
            return []

        # Sort by length descending
        sorted_paths = sorted(paths, key=len, reverse=True)
        result: list[list[str]] = []

        for i, path in enumerate(sorted_paths):
            is_subpath = False
            for j in range(i):
                longer = sorted_paths[j]
                # Check if path is a prefix of longer
                if len(path) <= len(longer) and path == longer[:len(path)]:
                    is_subpath = True
                    break
            if not is_subpath:
                result.append(path)

        return sorted(result, key=len)

    @staticmethod
    def to_tree(paths: list[list[str]]) -> dict:
        """
        Convert a list of flat paths into a nested tree dict.

        Args:
            paths: List of entity paths.

        Returns:
            Nested dict representing the merged tree.
            {entity: {child: {grandchild: {}}}}
        """
        tree: dict = {}
        for path in paths:
            current = tree
            for entity in path:
                if entity not in current:
                    current[entity] = {}
                current = current[entity]
        return tree
