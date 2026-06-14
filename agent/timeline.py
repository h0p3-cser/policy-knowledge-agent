"""
Timeline Agent — builds a policy evolution timeline from evidence.
Automatically identifies: first proposal, major revisions, implementation phases,
policy upgrades, and policy termination.
"""

from __future__ import annotations
import re
from datetime import datetime
from typing import Optional
from collections import defaultdict

from agent.models import TimelineEntry, Evidence
from agent.memory import MemoryStore


class TimelineAgent:
    """
    Builds and maintains a chronological timeline of policy events
    derived from collected evidence.
    """

    EVENT_TYPES = [
        "首次提出",   # first proposal
        "重大修订",   # major revision
        "实施阶段",   # implementation phase
        "政策升级",   # policy upgrade
        "政策终止",   # policy termination
        "一般事件",   # general event
    ]

    def __init__(self, memory: MemoryStore, openai_client=None) -> None:
        self.memory = memory
        self.llm = openai_client

    # ---- public API -------------------------------------------------------

    def build_from_evidence(self) -> list[TimelineEntry]:
        """
        Build timeline by scanning all collected evidence for dated events.
        Returns sorted list of TimelineEntry.
        """
        all_evidence = self.memory.get_evidence()
        entries: list[TimelineEntry] = []

        for ev_dict in all_evidence:
            ev = Evidence(**ev_dict)
            entry = self._extract_event(ev)
            if entry:
                entries.append(entry)

        # De-duplicate by date+event
        seen = set()
        unique: list[TimelineEntry] = []
        for e in sorted(entries, key=lambda x: x.date):
            key = (e.date, e.event[:50])
            if key not in seen:
                seen.add(key)
                unique.append(e)
                self.memory.add_timeline_entry(e)

        return unique

    def build_with_llm(self) -> list[TimelineEntry]:
        """Use LLM to extract timeline events from evidence."""
        if not self.llm:
            return self.build_from_evidence()

        evidence = self.memory.get_evidence()
        if not evidence:
            return []

        # Prepare evidence summary
        ev_texts = "\n\n".join([
            f"[{e.get('evidence_id', '?')}] "
            f"Date: {e.get('publish_date', 'unknown')} | "
            f"Type: {e.get('evidence_type', '?')} | "
            f"Source: {e.get('source_title', '?')}\n"
            f"Quote: {e['quote']}"
            for e in evidence[:30]
        ])

        try:
            prompt = f"""Build a policy evolution timeline from the evidence below.
Identify these event types: 首次提出, 重大修订, 实施阶段, 政策升级, 政策终止, 一般事件.

Evidence:
---
{ev_texts[:8000]}
---

Return a JSON array of objects with:
- "date": YYYY-MM-DD format (use best estimate from context)
- "event": description of the event (concise, in Chinese)
- "source": evidence_id or source title
Return ONLY valid JSON. No other output."""

            import json as _json
            resp = self.llm.chat.completions.create(
                model="deepseek-chat",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.0,
                max_tokens=2000,
            )
            content = resp.choices[0].message.content or ""
            json_match = re.search(r"\[.*\]", content, re.DOTALL)
            if json_match:
                items = _json.loads(json_match.group(0))
                entries: list[TimelineEntry] = []
                for item in items:
                    if isinstance(item, dict):
                        entry = TimelineEntry(
                            date=item.get("date", ""),
                            event=item.get("event", ""),
                            source=item.get("source", ""),
                        )
                        entries.append(entry)
                        self.memory.add_timeline_entry(entry)
                entries.sort(key=lambda x: x.date)
                return entries
        except Exception:
            pass

        return self.build_from_evidence()

    # ---- internal ---------------------------------------------------------

    @staticmethod
    def _extract_event(ev: Evidence) -> Optional[TimelineEntry]:
        """Extract a timeline event from a single evidence item."""
        text = ev.quote

        # Try to find a date
        date = ev.publish_date or TimelineAgent._infer_date(text)
        if not date:
            return None

        # Classify event type
        event_type = TimelineAgent._classify_event(text)
        event_desc = TimelineAgent._summarize_event(text, event_type)

        return TimelineEntry(
            date=date,
            event=f"[{event_type}] {event_desc}",
            source=ev.source_title,
        )

    @staticmethod
    def _infer_date(text: str) -> Optional[str]:
        """Infer date from text content."""
        patterns = [
            r"(\d{4})[年\-\/](\d{1,2})[月\-\/](\d{1,2})日?",
            r"(\d{4})年",
            r"(\d{4}-\d{2}-\d{2})",
        ]
        for pat in patterns:
            m = re.search(pat, text)
            if m:
                if len(m.groups()) >= 2:
                    try:
                        return f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
                    except (IndexError, ValueError):
                        pass
                return f"{m.group(1)}-01-01"  # default to Jan 1
        return None

    @staticmethod
    def _classify_event(text: str) -> str:
        """Classify the event type."""
        if re.search(r"首次|第一[次个]|提出|启动|开始|试点|先行|率先", text):
            return "首次提出"
        if re.search(r"修订|修改|修正|调整|完善|补充|更新", text):
            return "重大修订"
        if re.search(r"实施|执行|施行|落实|开展|推行", text):
            return "实施阶段"
        if re.search(r"升级|深化|拓展|扩大|提升|强化|进一步", text):
            return "政策升级"
        if re.search(r"终止|废止|取消|停止|废除|撤销|不再", text):
            return "政策终止"
        return "一般事件"

    @staticmethod
    def _summarize_event(text: str, event_type: str) -> str:
        """Create a brief event description from the text."""
        # Take first meaningful sentence (up to 80 chars)
        sentences = re.split(r"[。！；;！\n]", text)
        for s in sentences:
            s = s.strip()
            if len(s) >= 8:
                if len(s) > 120:
                    s = s[:120] + "..."
                return s
        return text[:120]
