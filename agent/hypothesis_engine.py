"""
Hypothesis-Driven Questioning Engine
=====================================

The core Agent that drives entity discovery through hypothesis questioning.

Pipeline per round:
  1. Receive current entities (from TreeDiscoveryEngine or EntityExtractionAgent)
  2. Classify each entity into one of 7 types
  3. Generate hypothesis questions for each entity per type-specific strategy
  4. Convert questions to searchable queries (Search Targets)
  5. Output structured round results (entities, questions, targets, trace info)
  6. Record saturation signals (observe only, no stop decision)

Design principles:
  - Search is NOT retrieval — it's hypothesis validation
  - Entities are NOT results — they are "expansion nodes"
  - Questions matter MORE than answers
  - MUST continuously create new information space

Does NOT modify any existing module.
Integrates with: TreeDiscoveryEngine, TraceRecorder, SaturationObserver.
"""

from __future__ import annotations
from datetime import datetime
from typing import Optional

from agent.entity_classifier import EntityClassifier, ENTITY_TYPES, ENTITY_TYPE_DESCRIPTIONS
from agent.question_strategies import (
    HypothesisQuestion,
    generate_questions_for_entities,
)
from agent.saturation_observer import SaturationObserver


# ---------------------------------------------------------------------------
# Round Result — structured output per round
# ---------------------------------------------------------------------------

class RoundResult:
    """Complete output for one hypothesis-driven expansion round."""

    def __init__(
        self,
        round_id: str = "",
        depth: int = 0,
        step_start: int = 0,
        step_end: int = 0,
    ):
        self.round_id = round_id
        self.depth = depth
        self.step_start = step_start
        self.step_end = step_end
        self.timestamp = datetime.now()

        # Section 1: Extracted Entities (input to this round)
        self.input_entities: dict[str, list[str]] = {"国家": [], "企业": [], "个人": []}
        self.entity_types: dict[str, str] = {}  # entity_name → EntityType

        # Section 2: Hypothesis Questions (output of this round)
        self.questions: dict[str, list[HypothesisQuestion]] = {}  # entity → questions

        # Section 3: Search Targets (searchable queries)
        self.search_targets: list[dict] = []

        # Section 4: Trace Update Info
        self.trace_updates: list[dict] = []

        # Section 5: Saturation signal
        self.saturation_signal: Optional[dict] = None

    def to_dict(self) -> dict:
        return {
            "round_id": self.round_id,
            "depth": self.depth,
            "step_start": self.step_start,
            "step_end": self.step_end,
            "timestamp": self.timestamp.isoformat(),
            "extracted_entities": self.input_entities,
            "entity_types": self.entity_types,
            "hypothesis_questions": {
                entity: [q.to_dict() for q in qs]
                for entity, qs in self.questions.items()
            },
            "search_targets": self.search_targets,
            "trace_updates": self.trace_updates,
            "saturation_signal": self.saturation_signal,
        }


# ---------------------------------------------------------------------------
# Hypothesis Questioning Engine
# ---------------------------------------------------------------------------

class HypothesisQuestioningEngine:
    """
    Core Agent for hypothesis-driven entity expansion.

    Usage:
        engine = HypothesisQuestioningEngine(policy_name="新能源汽车补贴")
        result = engine.process_round(
            entities={"企业": ["动力电池企业", "充电桩企业"], "个人": ["消费者"]},
            parent_entity="新能源汽车企业",
            depth=2,
            path=["新能源汽车补贴", "新能源汽车企业"],
            step_start=10,
        )
    """

    def __init__(
        self,
        policy_name: str = "",
        trace_recorder=None,         # Optional TraceRecorder instance
        saturation_observer: Optional[SaturationObserver] = None,
        max_questions_per_entity: int = 7,
    ) -> None:
        self.policy_name = policy_name
        self.trace_recorder = trace_recorder
        self.saturation = saturation_observer or SaturationObserver()
        self.max_questions_per_entity = max_questions_per_entity

        self._round_counter: int = 0
        self._history: list[RoundResult] = []

    # ------------------------------------------------------------------
    # Public API — process one round
    # ------------------------------------------------------------------

    def process_round(
        self,
        entities: dict[str, list[str]],
        parent_entity: Optional[str] = None,
        depth: int = 0,
        path: list[str] | None = None,
        step_start: int = 0,
        policy_context: str = "",
    ) -> RoundResult:
        """
        Execute one hypothesis questioning round.

        Args:
            entities: {"国家": [...], "企业": [...], "个人": [...]}
            parent_entity: The entity that led to discovering these entities.
            depth: Current depth in the discovery tree.
            path: Full ancestor chain from root.
            step_start: Starting step index for this round.
            policy_context: Additional context about the policy.

        Returns:
            RoundResult with all structured output.
        """
        self._round_counter += 1
        path = path or []

        result = RoundResult(
            round_id=f"R{self._round_counter:03d}",
            depth=depth,
            step_start=step_start,
        )

        # ---- Section 1: Record input entities + classify ----
        all_entity_names: list[str] = []
        for category in ["国家", "企业", "个人"]:
            names = entities.get(category, [])
            result.input_entities[category] = list(names)
            all_entity_names.extend(names)

        # Classify each entity
        for name in all_entity_names:
            etype, confidence = EntityClassifier.classify_with_confidence(name)
            result.entity_types[name] = etype

        # ---- Section 2: Generate hypothesis questions ----
        result.questions = generate_questions_for_entities(
            all_entity_names,
            entity_types=result.entity_types,
            policy_context=policy_context or self.policy_name,
        )

        # ---- Section 3: Convert questions to search targets ----
        result.search_targets = self._build_search_targets(
            result.questions, depth, path
        )

        # ---- Section 4: Build trace updates ----
        result.trace_updates = self._build_trace_updates(
            entities=all_entity_names,
            entity_types=result.entity_types,
            parent_entity=parent_entity,
            depth=depth,
            path=path,
            step_start=step_start,
        )

        # Record traces if recorder is available
        new_traces_for_saturation = []
        if self.trace_recorder and parent_entity:
            for name in all_entity_names:
                trace = self.trace_recorder.record(
                    entity=name,
                    entity_type=result.entity_types.get(name, "Market/System"),
                    parent_entity=parent_entity,
                    depth=depth,
                    path=path + [name],
                    discovered_from="hypothesis_engine",
                )
                new_traces_for_saturation.append(trace)

        # ---- Section 5: Observe saturation signals ----
        if new_traces_for_saturation:
            step_end = step_start + len(all_entity_names)
            signal = self.saturation.observe_round(
                new_traces=new_traces_for_saturation,
                current_depth=depth,
                current_step=step_end,
            )
            result.saturation_signal = signal.to_dict()
            result.step_end = step_end
        else:
            result.step_end = step_start + len(all_entity_names)

        self._history.append(result)
        return result

    # ------------------------------------------------------------------
    # Search target construction
    # ------------------------------------------------------------------

    def _build_search_targets(
        self,
        questions: dict[str, list[HypothesisQuestion]],
        depth: int,
        path: list[str],
    ) -> list[dict]:
        """
        Convert hypothesis questions to executable search queries.

        Each search target includes:
          - The searchable query string
          - The source question and entity for traceability
          - Expected entity type to find
        """
        targets: list[dict] = []
        seen_queries: set[str] = set()

        for entity, qs in questions.items():
            for q in qs:
                # Extract a concise searchable phrase from the question
                search_query = self._to_search_query(q.question, entity, depth)

                if search_query not in seen_queries:
                    seen_queries.add(search_query)
                    targets.append({
                        "search_query": search_query,
                        "source_entity": entity,
                        "source_question": q.question,
                        "question_type": q.question_type,
                        "expected_entity_type": q.expected_new_entity_category,
                        "depth": depth,
                        "path": list(path),
                    })

        return targets

    @staticmethod
    def _to_search_query(question: str, entity: str, depth: int) -> str:
        """
        Convert a hypothesis question to a concise, searchable query.

        Strips question marks and redundancy; keeps key terms.
        """
        # Remove question marks and particles
        query = question.replace("？", "").replace("?", "").replace("是什么", "").strip()
        query = query.replace("是否存在", "").replace("如何影响", "影响").strip()
        query = query.replace("哪些", "").replace("什么", "").strip()

        # Ensure entity is in the query
        if entity not in query:
            query = f"{entity} {query}"

        # Truncate to reasonable search length
        if len(query) > 60:
            # Keep first meaningful segment
            query = query[:57] + "..."

        return query

    # ------------------------------------------------------------------
    # Trace update construction
    # ------------------------------------------------------------------

    def _build_trace_updates(
        self,
        entities: list[str],
        entity_types: dict[str, str],
        parent_entity: Optional[str],
        depth: int,
        path: list[str],
        step_start: int,
    ) -> list[dict]:
        """Build trace update entries for this round."""
        updates: list[dict] = []
        for i, name in enumerate(entities):
            updates.append({
                "entity": name,
                "entity_type": entity_types.get(name, "Market/System"),
                "parent_entity": parent_entity,
                "depth": depth,
                "step_index": step_start + i + 1,
                "path": path + [name],
                "discovered_from": "hypothesis_engine",
                "timestamp": datetime.now().isoformat(),
            })
        return updates

    # ------------------------------------------------------------------
    # History & stats
    # ------------------------------------------------------------------

    def get_history(self) -> list[dict]:
        """Get all round results as dicts."""
        return [r.to_dict() for r in self._history]

    def get_all_questions(self) -> list[dict]:
        """Get all generated questions across all rounds."""
        all_qs: list[dict] = []
        for r in self._history:
            for entity, qs in r.questions.items():
                for q in qs:
                    all_qs.append({
                        **q.to_dict(),
                        "round_id": r.round_id,
                        "depth": r.depth,
                    })
        return all_qs

    def get_saturation_summary(self) -> dict:
        """Get saturation observation summary."""
        return self.saturation.stats()

    def stats(self) -> dict:
        """Overall engine statistics."""
        total_questions = sum(
            len(qs) for r in self._history for qs in r.questions.values()
        )
        total_search_targets = sum(len(r.search_targets) for r in self._history)
        all_entities = set()
        for r in self._history:
            for names in r.input_entities.values():
                all_entities.update(names)

        return {
            "rounds_completed": self._round_counter,
            "total_questions_generated": total_questions,
            "total_search_targets": total_search_targets,
            "total_unique_entities_processed": len(all_entities),
            "entity_type_distribution": self._entity_type_distribution(),
            "saturation": self.get_saturation_summary(),
        }

    def _entity_type_distribution(self) -> dict[str, int]:
        """Count entities by type across all rounds."""
        dist: dict[str, int] = {t: 0 for t in ENTITY_TYPES}
        for r in self._history:
            for etype in r.entity_types.values():
                dist[etype] = dist.get(etype, 0) + 1
        return dist
