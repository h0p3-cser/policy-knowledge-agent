"""
Core data models for Policy Knowledge Discovery Agent.
All models use Pydantic for validation and serialization.
"""

from __future__ import annotations
from datetime import datetime
from typing import Optional
from uuid import uuid4
from pydantic import BaseModel, Field


def _uid(prefix: str) -> str:
    return f"{prefix}-{uuid4().hex[:8]}"


# ---------------------------------------------------------------------------
# Dimension Item — rich per-dimension entry with summary + evidence
# ---------------------------------------------------------------------------

class DimensionItem(BaseModel):
    """A single item in any policy dimension, with detailed summary and evidence."""
    summary: str = ""
    """Detailed prose description of what this item means — the '纲领性信息' the user wants."""

    evidence: list[str] = Field(default_factory=list)
    """Supporting evidence quotes (original text)."""

    evidence_ids: list[str] = Field(default_factory=list)
    """Evidence IDs for traceability."""


# ---------------------------------------------------------------------------
# Document
# ---------------------------------------------------------------------------

class Document(BaseModel):
    """A policy document discovered during search."""
    document_id: str = Field(default_factory=lambda: _uid("DOC"))
    title: str
    url: str
    publish_date: Optional[str] = None
    issuing_authority: Optional[str] = None
    raw_text: str = ""
    crawled_at: Optional[str] = None

    class Config:
        extra = "allow"


# ---------------------------------------------------------------------------
# Evidence
# ---------------------------------------------------------------------------

class Evidence(BaseModel):
    """A single piece of evidence extracted from a source document."""
    evidence_id: str = Field(default_factory=lambda: _uid("E"))
    document_id: str = ""
    source_title: str = ""
    source_url: str = ""
    publish_date: Optional[str] = None
    quote: str
    location: str = ""
    evidence_type: str = ""
    confidence: str = "HIGH"


# ---------------------------------------------------------------------------
# Timeline entry
# ---------------------------------------------------------------------------

class TimelineEntry(BaseModel):
    """A single event on the policy timeline."""
    date: str = ""
    event: str = ""
    source: str = ""


# ---------------------------------------------------------------------------
# Policy Knowledge Graph (rich version)
# ---------------------------------------------------------------------------

class PolicyKnowledge(BaseModel):
    """Final structured policy knowledge — every dimension entry has summary + evidence."""

    policy: str = ""
    """Policy name."""

    overview: str = ""
    """A comprehensive overview/summary of the entire policy (2-3 paragraphs)."""

    background: list[DimensionItem] = Field(default_factory=list)
    """Historical background, context, reasons for the policy."""

    goal: list[DimensionItem] = Field(default_factory=list)
    """Policy objectives and targets."""

    target_group: list[DimensionItem] = Field(default_factory=list)
    """Groups targeted or affected by the policy."""

    implementer: list[DimensionItem] = Field(default_factory=list)
    """Implementing bodies and their responsibilities."""

    measures: list[DimensionItem] = Field(default_factory=list)
    """Specific measures, actions, and instruments."""

    timeline: list[TimelineEntry] = Field(default_factory=list)
    """Policy evolution timeline."""

    explicit_stakeholders: list[dict] = Field(default_factory=list)
    """Explicitly named stakeholders."""

    implicit_stakeholders: list[dict] = Field(default_factory=list)
    """Implicit stakeholders (≥2 evidence required)."""


# ---------------------------------------------------------------------------
# Stakeholder
# ---------------------------------------------------------------------------

class Stakeholder(BaseModel):
    """An explicit or implicit stakeholder identified during discovery."""
    stakeholder: str
    reason: str
    evidence_ids: list[str] = Field(default_factory=list)
    is_explicit: bool = True


# ---------------------------------------------------------------------------
# Log entry
# ---------------------------------------------------------------------------

class LogEntry(BaseModel):
    """A single operation log for traceability."""
    timestamp: str = Field(default_factory=lambda: datetime.now().isoformat())
    action: str
    detail: str = ""
    evidence_added: int = 0
    conclusions_added: int = 0
    elapsed_sec: Optional[float] = None


# ---------------------------------------------------------------------------
# Search configuration
# ---------------------------------------------------------------------------

SEARCH_SOURCES: list[str] = [
    "https://www.gov.cn/zhengce/zhengcewenjianku",
    "https://flk.npc.gov.cn",
    "http://xzfg.moj.gov.cn/search2.html",
    "https://www.gov.cn/zhengce/xzfgk",
    "https://www.gov.cn/zhengce/xxgk/gjgzk/index.htm",
    "http://www.ceilaw.com.cn",
    "http://www.qstheory.cn/v9zhuanqu/resource/sjzl/index.htm",
    "https://www.ncpssd.org",
    "http://fgk.mof.gov.cn/ui/start/#/outerHomePage/categoryGuide",
    "https://ebook.dswxyjy.org.cn",
    "http://www.12348.gov.cn",
    "http://jhsjk.people.cn",
    "https://data.people.com.cn/pd/xjpsx",
]

SEARCH_SUFFIXES: list[str] = [
    "",
    "通知",
    "实施意见",
    "解读",
    "规划",
    "历史沿革",
    "工作报告",
    "政策目标",
    "实施方案",
]

EVIDENCE_TYPES: list[str] = [
    "goal",
    "background",
    "implementer",
    "target_group",
    "measure",
    "history",
    "stakeholder",
    "impact",
]
