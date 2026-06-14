"""
Stakeholder Discovery Agent — identifies explicit and implicit stakeholders
from policy evidence.

Rules:
- Explicit stakeholders: entities DIRECTLY named in policy text
- Implicit stakeholders: entities NOT named but affected
  - MUST have >= 2 pieces of evidence supporting their inclusion
  - Otherwise NOT allowed
"""

from __future__ import annotations
import re
from collections import defaultdict

from agent.models import Stakeholder, Evidence, Document
from agent.memory import MemoryStore


class StakeholderDiscovery:
    """Discovers and validates policy stakeholders."""

    # Common explicit stakeholder patterns in Chinese policy text
    EXPLICIT_PATTERNS = [
        (r"(企业|公司|市场主体)", "企业/公司/市场主体"),
        (r"(消费者|用户|顾客)", "消费者/用户"),
        (r"(农民|农户|农村居民)", "农民/农户"),
        (r"(学生|在校学生)", "学生"),
        (r"(学校|高校|教育机构|科研院所)", "学校/教育机构"),
        (r"(医院|医疗机构|卫生机构)", "医院/医疗机构"),
        (r"(教师|教职工)", "教师"),
        (r"(家长|监护人)", "家长"),
        (r"(居民|社区居民|城乡居民)", "居民"),
        (r"(行业协会|行业组织|商会)", "行业协会"),
        (r"(地方政府|省级政府|市级政府|县级政府|基层政府)", "地方政府"),
        (r"(中央部委|国务院部门|部委)", "中央部委"),
        (r"(科研机构|研究机构|高校科研)", "科研机构"),
        (r"(国有企业|央企|国企)", "国有企业"),
        (r"(民营企业|民营经济|个体户|中小微企业)", "民营企业/中小微企业"),
        (r"(外资企业|外商投资|外资)", "外资企业"),
        (r"(社会组织|社会团体|非营利|公益)", "社会组织"),
        (r"(劳动者|员工|职工|工人)", "劳动者/职工"),
        (r"(投资者|股东)", "投资者"),
        (r"(老年人|退休人员)", "老年人"),
        (r"(残疾人|弱势群体|困难群体)", "弱势群体"),
        (r"(军人|退役军人)", "军人/退役军人"),
        (r"(妇女|儿童|未成年人)", "妇女/儿童"),
    ]

    # Co-occurrence based implicit stakeholder inference
    IMPLICIT_KEYWORDS: dict[str, list[str]] = {
        "上下游产业": ["产业链", "供应链", "上游", "下游", "配套", "关联产业"],
        "相关服务业": ["服务业", "配套服务", "第三方", "中介", "咨询"],
        "金融体系": ["银行", "保险", "基金", "信贷", "融资", "金融"],
        "科技行业": ["技术", "创新", "研发", "专利", "科技"],
        "环境": ["环境", "生态", "绿色", "低碳", "减排", "节能"],
        "就业市场": ["就业", "岗位", "失业", "再就业", "培训"],
        "国际市场": ["国际", "出口", "进口", "贸易", "海外"],
        "下一代": ["未来", "后代", "可持续", "长期"],
    }

    def __init__(self, memory: MemoryStore, openai_client=None) -> None:
        self.memory = memory
        self.llm = openai_client

    # ---- public API -------------------------------------------------------

    def discover(self) -> tuple[list[Stakeholder], list[Stakeholder]]:
        """
        Discover explicit and implicit stakeholders.
        Returns (explicit_stakeholders, implicit_stakeholders).
        """
        evidence = self.memory.get_evidence()
        documents = self.memory.get_documents()

        explicit = self._find_explicit(evidence, documents)
        implicit = self._find_implicit(evidence)

        return explicit, implicit

    def discover_with_llm(self) -> tuple[list[Stakeholder], list[Stakeholder]]:
        """Use LLM for stakeholder discovery when available."""
        if self.llm:
            return self._llm_discover()
        return self.discover()

    # ---- explicit stakeholders --------------------------------------------

    def _find_explicit(self, evidence: list[dict], documents: list[dict]) -> list[Stakeholder]:
        """Find stakeholders directly named in policy text."""
        found: dict[str, list[str]] = defaultdict(list)

        # Scan all evidence
        for ev in evidence:
            quote = ev.get("quote", "")
            ev_id = ev.get("evidence_id", "")
            for pattern, name in self.EXPLICIT_PATTERNS:
                if re.search(pattern, quote):
                    if ev_id:
                        found[name].append(ev_id)

        # Scan all documents
        for doc in documents:
            text = doc.get("raw_text", "")
            for pattern, name in self.EXPLICIT_PATTERNS:
                if re.search(pattern, text):
                    eids = self._evidence_ids_for_doc(doc.get("document_id", ""))
                    for eid in eids:
                        if eid not in found[name]:
                            found[name].append(eid)

        stakeholders: list[Stakeholder] = []
        for name, ev_ids in found.items():
            # Deduplicate evidence IDs
            unique_ids = list(set(ev_ids))[:5]
            stakeholders.append(Stakeholder(
                stakeholder=name,
                reason=f"政策文本中明确提及 {name}",
                evidence_ids=unique_ids,
                is_explicit=True,
            ))

        return stakeholders

    # ---- implicit stakeholders --------------------------------------------

    def _find_implicit(self, evidence: list[dict]) -> list[Stakeholder]:
        """
        Find implicit stakeholders — entities affected but not directly named.
        MUST have >= 2 evidence items supporting inclusion.
        """
        # Build a combined text from all evidence
        all_text = "\n".join([ev.get("quote", "") for ev in evidence])

        candidates: list[Stakeholder] = []

        for stakeholder_name, keywords in self.IMPLICIT_KEYWORDS.items():
            matching_eids: set[str] = set()
            reasons: list[str] = []

            for ev in evidence:
                quote = ev.get("quote", "")
                ev_id = ev.get("evidence_id", "")
                for kw in keywords:
                    if kw in quote:
                        matching_eids.add(ev_id)
                        if len(reasons) < 3:
                            reasons.append(f"关键词'{kw}'出现在证据 {ev_id} 中")

            if len(matching_eids) >= 2:
                candidates.append(Stakeholder(
                    stakeholder=stakeholder_name,
                    reason="; ".join(reasons[:3]),
                    evidence_ids=list(matching_eids)[:5],
                    is_explicit=False,
                ))

        return candidates

    # ---- LLM-based --------------------------------------------------------

    def _llm_discover(self) -> tuple[list[Stakeholder], list[Stakeholder]]:
        """Use LLM for stakeholder discovery."""
        evidence = self.memory.get_evidence()

        ev_text = "\n".join([
            f"[{e.get('evidence_id', '?')}] {e.get('quote', '')}"
            for e in evidence
        ])

        if not ev_text.strip():
            return [], []

        try:
            prompt = f"""Identify explicit and implicit stakeholders from policy evidence.

Explicit stakeholders = entities DIRECTLY named in the text.
Implicit stakeholders = entities NOT directly named but likely affected by the policy.

CRITICAL RULES for implicit stakeholders:
- MUST have at least 2 pieces of evidence that support their inclusion.
- If fewer than 2 evidence items, do NOT include them.
- Provide specific evidence IDs.

Evidence:
---
{ev_text[:6000]}
---

Return JSON:
{{
    "explicit": [
        {{"stakeholder": "name", "reason": "why", "evidence_ids": ["E01"]}}
    ],
    "implicit": [
        {{"stakeholder": "name", "reason": "why they are affected (not directly named)", "evidence_ids": ["E01", "E02"]}}
    ]
}}
Return ONLY valid JSON."""

            import json as _json
            resp = self.llm.chat.completions.create(
                model="deepseek-chat",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.0,
                max_tokens=2000,
            )
            content = resp.choices[0].message.content or ""
            json_match = re.search(r"\{.*\}", content, re.DOTALL)
            if json_match:
                data = _json.loads(json_match.group(0))
                explicit = [
                    Stakeholder(**{**s, "is_explicit": True})
                    for s in data.get("explicit", [])
                ]
                implicit = [
                    Stakeholder(**{**s, "is_explicit": False})
                    for s in data.get("implicit", [])
                    if len(s.get("evidence_ids", [])) >= 2
                ]
                return explicit, implicit
        except Exception:
            pass

        return self.discover()

    # ---- helpers ----------------------------------------------------------

    def _evidence_ids_for_doc(self, doc_id: str) -> list[str]:
        """Get all evidence IDs for a given document."""
        ev_list = self.memory.get_evidence_by_document(doc_id)
        return [e.get("evidence_id", "") for e in ev_list if e.get("evidence_id")]
