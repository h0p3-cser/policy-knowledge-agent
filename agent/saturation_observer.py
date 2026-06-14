"""
Saturation Observer — records saturation signals WITHOUT making stop decisions.

This module follows the principle:
  "Observe and record only. Never judge when to stop."

Outputs raw statistical signals that researchers use for their own analysis.
"""

from __future__ import annotations
from collections import defaultdict
from datetime import datetime
from typing import Optional

from agent.tree_models import SearchTrace


class SaturationSignal:
    """A single saturation observation at a point in time."""

    def __init__(
        self,
        timestamp: str = "",
        depth: int = 0,
        step: int = 0,
        total_entities_seen: int = 0,
        new_in_this_round: int = 0,
        repeated_in_this_round: int = 0,
        new_entity_ratio: float = 0.0,
        depth_expansion: bool = True,
        path_convergence_rate: float = 0.0,
    ):
        self.timestamp = timestamp or datetime.now().isoformat()
        self.depth = depth
        self.step = step
        self.total_entities_seen = total_entities_seen
        self.new_in_this_round = new_in_this_round
        self.repeated_in_this_round = repeated_in_this_round
        self.new_entity_ratio = new_entity_ratio
        self.depth_expansion = depth_expansion
        self.path_convergence_rate = path_convergence_rate

    def to_dict(self) -> dict:
        return {
            "timestamp": self.timestamp,
            "depth": self.depth,
            "step": self.step,
            "total_entities_seen": self.total_entities_seen,
            "new_in_this_round": self.new_in_this_round,
            "repeated_in_this_round": self.repeated_in_this_round,
            "new_entity_ratio": round(self.new_entity_ratio, 4),
            "depth_expansion": self.depth_expansion,
            "path_convergence_rate": round(self.path_convergence_rate, 4),
        }


class SaturationObserver:
    """
    Observes and records saturation signals.

    NO stop decision logic.
    Researchers interpret the recorded signals independently.
    """

    def __init__(self) -> None:
        self._signals: list[SaturationSignal] = []
        self._all_entities_seen: set[str] = set()
        self._previous_depth: int = -1
        self._prev_path_count: int = 0

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def observe_round(
        self,
        new_traces: list[SearchTrace],
        current_depth: int,
        current_step: int,
    ) -> SaturationSignal:
        """
        Record saturation signals for one expansion round.

        Args:
            new_traces: Newly generated SearchTrace records this round.
            current_depth: Current depth of expansion.
            current_step: Current global step index.

        Returns:
            The recorded SaturationSignal.
        """
        # Entities discovered this round
        entities_this_round = [t.entity for t in new_traces]
        unique_this_round = set(entities_this_round)

        new_entities = unique_this_round - self._all_entities_seen
        repeated_entities = unique_this_round & self._all_entities_seen

        # Update global seen set
        self._all_entities_seen |= unique_this_round

        # New entity ratio
        total_this_round = len(unique_this_round)
        new_ratio = len(new_entities) / max(total_this_round, 1)

        # Depth expansion check
        depth_expanding = current_depth > self._previous_depth
        self._previous_depth = current_depth

        # Path convergence
        unique_paths = len({tuple(t.path) for t in new_traces if t.path})
        path_conv_rate = unique_paths / max(len(new_traces), 1)

        signal = SaturationSignal(
            depth=current_depth,
            step=current_step,
            total_entities_seen=len(self._all_entities_seen),
            new_in_this_round=len(new_entities),
            repeated_in_this_round=len(repeated_entities),
            new_entity_ratio=new_ratio,
            depth_expansion=depth_expanding,
            path_convergence_rate=path_conv_rate,
        )
        self._signals.append(signal)
        return signal

    def get_all_signals(self) -> list[dict]:
        """Get all recorded saturation signals as dicts."""
        return [s.to_dict() for s in self._signals]

    def get_latest_signal(self) -> Optional[SaturationSignal]:
        """Get the most recent signal, or None."""
        return self._signals[-1] if self._signals else None

    def stats(self) -> dict:
        """Summary statistics of observed signals."""
        if not self._signals:
            return {"rounds_observed": 0}

        ratios = [s.new_entity_ratio for s in self._signals]
        return {
            "rounds_observed": len(self._signals),
            "total_unique_entities": len(self._all_entities_seen),
            "max_depth_reached": max(s.depth for s in self._signals),
            "new_entity_ratio_trend": ratios,
            "new_entity_ratio_first": ratios[0] if ratios else 0,
            "new_entity_ratio_last": ratios[-1] if ratios else 0,
            "new_entity_ratio_min": min(ratios) if ratios else 0,
            "new_entity_ratio_max": max(ratios) if ratios else 0,
        }

    def clear(self) -> None:
        """Reset all observations."""
        self._signals.clear()
        self._all_entities_seen.clear()
        self._previous_depth = -1
        self._prev_path_count = 0
