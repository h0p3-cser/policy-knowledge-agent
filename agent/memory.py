"""
Memory Agent — persistent, append-only storage for all agent artifacts.
File structure:
    memory/
    ├── documents.json
    ├── evidence.json
    ├── timeline.json
    ├── policy_graph.json
    └── logs.json
"""

from __future__ import annotations
import json
import os
from pathlib import Path
from typing import Any
from datetime import datetime

from agent.models import (
    Document, Evidence, TimelineEntry, PolicyKnowledge, LogEntry,
)


class MemoryStore:
    """Key-value append-only store backed by JSON files on disk."""

    def __init__(self, base_dir: str | Path = "") -> None:
        if not base_dir:
            base_dir = Path(__file__).resolve().parent.parent / "memory"
        self.base = Path(base_dir)
        self.base.mkdir(parents=True, exist_ok=True)

        # file paths
        self._paths = {
            "documents": self.base / "documents.json",
            "evidence": self.base / "evidence.json",
            "timeline": self.base / "timeline.json",
            "policy_graph": self.base / "policy_graph.json",
            "logs": self.base / "logs.json",
        }

    # ---- helpers ----------------------------------------------------------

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

    # ---- documents --------------------------------------------------------

    def add_document(self, doc: Document) -> None:
        self._append("documents", doc.model_dump())

    def get_documents(self) -> list[dict]:
        return self._load("documents")

    def has_url(self, url: str) -> bool:
        """Check if a URL has already been visited."""
        for d in self._load("documents"):
            if d.get("url") == url:
                return True
        return False

    def get_document(self, doc_id: str) -> dict | None:
        for d in self._load("documents"):
            if d.get("document_id") == doc_id:
                return d
        return None

    # ---- evidence ---------------------------------------------------------

    def add_evidence(self, ev: Evidence) -> None:
        self._append("evidence", ev.model_dump())

    def get_evidence(self) -> list[dict]:
        return self._load("evidence")

    def get_evidence_by_type(self, etype: str) -> list[dict]:
        return [e for e in self._load("evidence") if e.get("evidence_type") == etype]

    def get_evidence_by_document(self, doc_id: str) -> list[dict]:
        return [e for e in self._load("evidence") if e.get("document_id") == doc_id]

    # ---- timeline ---------------------------------------------------------

    def add_timeline_entry(self, entry: TimelineEntry) -> None:
        self._append("timeline", entry.model_dump())

    def get_timeline(self) -> list[dict]:
        entries = self._load("timeline")
        entries.sort(key=lambda x: x.get("date", ""))
        return entries

    # ---- policy graph -----------------------------------------------------

    def save_policy_graph(self, pk: PolicyKnowledge) -> None:
        """Save the final policy knowledge graph (overwrite, single entry)."""
        self._save_list("policy_graph", [pk.model_dump()])

    def get_policy_graph(self) -> dict | None:
        data = self._load("policy_graph")
        return data[0] if data else None

    # ---- logs -------------------------------------------------------------

    def add_log(self, log: LogEntry) -> None:
        self._append("logs", log.model_dump())

    def get_logs(self) -> list[dict]:
        return self._load("logs")

    # ---- stats ------------------------------------------------------------

    def stats(self) -> dict:
        return {
            "documents": len(self._load("documents")),
            "evidence": len(self._load("evidence")),
            "timeline": len(self._load("timeline")),
            "policy_graph": "exists" if self.get_policy_graph() else "empty",
            "logs": len(self._load("logs")),
        }

    # ---- clear ------------------------------------------------------------

    def clear(self) -> None:
        """Clear all memory (use with caution)."""
        for key in self._paths:
            self._save_list(key, [])

    def clear_cache(self) -> None:
        """Alias for clear() used by /clear cache command."""
        self.clear()
