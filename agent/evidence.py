"""
Evidence Agent — extracts policy evidence from documents following strict rules:
- Prioritize original text (exact quotes)
- No rewriting, no compression, no summarization
- Every claim must be traceable to source evidence
"""

from __future__ import annotations
import re
from typing import Optional, Callable

from agent.models import Document, Evidence, EVIDENCE_TYPES
from agent.memory import MemoryStore


class EvidenceAgent:
    """
    Extracts structured evidence from policy documents.
    All evidence is preserved as exact quotes from source material.
    """

    def __init__(self, memory: MemoryStore, openai_client=None) -> None:
        self.memory = memory
        self.llm = openai_client

    # ---- public API -------------------------------------------------------

    def extract_from_document(self, doc: Document) -> list[Evidence]:
        """
        Extract all evidence from a single document.
        Returns a list of Evidence objects to be saved.
        """
        evidence_list: list[Evidence] = []

        text = doc.raw_text
        if not text:
            return evidence_list

        # Split into paragraphs/sentences for processing
        paragraphs = self._split_paragraphs(text)

        for i, para in enumerate(paragraphs):
            etype = self._classify_paragraph(para)
            if etype:
                ev = Evidence(
                    document_id=doc.document_id,
                    source_title=doc.title,
                    source_url=doc.url,
                    publish_date=doc.publish_date,
                    quote=para.strip(),
                    location=f"paragraph {i + 1}",
                    evidence_type=etype,
                )
                evidence_list.append(ev)
                self.memory.add_evidence(ev)

        return evidence_list

    def extract_with_llm(self, doc: Document) -> list[Evidence]:
        """
        Use LLM to extract evidence from a document with precise quoting.
        Falls back to rule-based extraction if LLM is unavailable.
        """
        if not self.llm:
            return self.extract_from_document(doc)

        evidence_list: list[Evidence] = []

        try:
            import json as _json

            prompt = f"""You are an evidence extraction agent for policy documents.

CRITICAL RULES:
1. Only extract exact quotes from the document text. NEVER rewrite, summarize, or paraphrase.
2. Every quote must be a complete sentence or clause from the original text.
3. For each quote, classify it into one of these types: {', '.join(EVIDENCE_TYPES)}
4. If no relevant policy content is found, return an empty list.
5. Do NOT speculate, infer, or fabricate any content.

Document title: {doc.title}
Publish date: {doc.publish_date or 'Unknown'}
Source URL: {doc.source_url}

Document text (excerpts):
---
{doc.raw_text[:8000]}
---

Return a JSON array of objects with these fields:
- "quote": exact original text (one complete sentence/clause)
- "evidence_type": one of {', '.join(EVIDENCE_TYPES)}
- "location": paragraph reference if possible

Return ONLY valid JSON, nothing else.
If no evidence found, return: []"""

            resp = self.llm.chat.completions.create(
                model="deepseek-chat",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.0,
                max_tokens=4000,
            )
            content = resp.choices[0].message.content or ""
            # Extract JSON from response
            json_match = re.search(r"\[.*\]", content, re.DOTALL)
            if json_match:
                items = _json.loads(json_match.group(0))
                for item in items:
                    if isinstance(item, dict) and item.get("quote"):
                        etype = item.get("evidence_type", "measure")
                        if etype not in EVIDENCE_TYPES:
                            etype = "measure"
                        ev = Evidence(
                            document_id=doc.document_id,
                            source_title=doc.title,
                            source_url=doc.url,
                            publish_date=doc.publish_date,
                            quote=item["quote"],
                            location=item.get("location", ""),
                            evidence_type=etype,
                        )
                        evidence_list.append(ev)
                        self.memory.add_evidence(ev)

        except Exception:
            # Fallback to rule-based
            return self.extract_from_document(doc)

        return evidence_list

    # ---- helpers ----------------------------------------------------------

    @staticmethod
    def _split_paragraphs(text: str) -> list[str]:
        """Split text into meaningful paragraphs."""
        # Split on double newlines or Chinese paragraph indicators
        parts = re.split(r"\n\s*\n|(?<=。)\s*(?=[一二三四五六七八九十]+[、．.])", text)
        result = []
        for p in parts:
            p = p.strip()
            # Filter out very short fragments and noise
            if len(p) >= 10 and not re.match(r"^[\d\s\./\\\-_#!/]+$", p):
                result.append(p)
        return result

    @staticmethod
    def _classify_paragraph(paragraph: str) -> Optional[str]:
        """
        Classify a paragraph into an evidence type based on keyword patterns.
        Returns None if no match.
        """
        patterns: list[tuple[str, str]] = [
            # (evidence_type, regex pattern)
            ("goal", r"目标|目的是|旨在|为[了]?.*?(发展|促进|推动|实现|提升|提高|加强|完善|建成|达到)"),
            ("background", r"背景|当前|现状|面临|形势|问题|挑战|随着|近年来|基础上|背景下"),
            ("implementer", r"(由|责成|要求|组织|协调|指导|监督|负责|牵头|会同).*?(部|委|局|厅|政府|省|市|县|部门|单位|机构)"),
            ("implementer", r"(国务院|各部委|地方政府|省级|市级|县级|有关部门|主管部门)"),
            ("target_group", r"(面向|针对|覆盖|惠及|服务于|对象|群体).*?(企业|消费者|农民|学生|居民|群众|行业|产业|市场主体)"),
            ("measure", r"(实施|推行|开展|建立|制定|出台|完善|加强|推进|落实|执行|补贴|优惠|减免|支持|扶持|鼓励)"),
            ("measure", r"(列入|纳入|划入|设立|设立专项|专项资金|财政拨款|税收优惠|减免税)"),
            ("history", r"(自\d{4}|从\d{4}|\d{4}年|[前此之]前|早期|最初|第一[次个]|历史|沿革|演变|发展历程)"),
            ("stakeholder", r"(企业|公司|消费者|用户|农民|学生|家长|教师|居民|农户|经营主体|行业协会|社会组[织织])"),
            ("impact", r"(影响|效果|成效|成果|带[来动]|促进|推动|提升|实现|取得|达到|产生)"),
        ]

        for etype, pat in patterns:
            if re.search(pat, paragraph):
                return etype

        # Default: if it mentions policy-related terms, classify as measure
        if re.search(r"政策|制度|法规|条例|规定|办法|方案|意见|通知|规划", paragraph):
            return "measure"

        return None
