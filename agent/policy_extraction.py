"""
Policy Extraction Agent — builds a clean, concise policy outline from evidence.
Output: policy_name, background, enactment_time, goals, measures.
No quotes, no evidence_ids — pure readable prose.
"""

from __future__ import annotations
import re
import json as _json
from collections import defaultdict

from agent.models import PolicyKnowledge, DimensionItem, TimelineEntry
from agent.memory import MemoryStore


class PolicyExtractionAgent:

    def __init__(self, memory: MemoryStore, openai_client=None) -> None:
        self.memory = memory
        self.llm = openai_client

    # ---- public API -------------------------------------------------------

    def extract(self) -> PolicyKnowledge:
        if self.llm:
            return self._extract_with_llm()
        return self._extract_rule_based()

    def extract_with_reasoning(self) -> PolicyKnowledge:
        pk = self.extract()
        self.memory.save_policy_graph(pk)
        return pk

    # ---- rule-based fallback ----------------------------------------------

    def _extract_rule_based(self) -> PolicyKnowledge:
        evidence = self.memory.get_evidence()
        pk = PolicyKnowledge()
        if not evidence:
            return pk

        all_quotes = "；".join([e.get("quote", "") for e in evidence])
        pk.overview = all_quotes[:500]
        pk.goal = [DimensionItem(summary=all_quotes[:300])]
        pk.measures = [DimensionItem(summary=all_quotes[:300])]
        return pk

    # ---- LLM-based (clean output) -----------------------------------------

    def _extract_with_llm(self) -> PolicyKnowledge:
        evidence = self.memory.get_evidence()
        documents = self.memory.get_documents()

        parts: list[str] = []
        for doc in documents:
            raw = doc.get("raw_text", "")
            if raw and len(raw) > 50:
                parts.append(
                    f"[{doc.get('title', '?')}]\n"
                    f"发文: {doc.get('issuing_authority', '?') or '未知'}\n"
                    f"日期: {doc.get('publish_date', '?') or '未知'}\n"
                    f"内容:\n{raw[:5000]}"
                )
        for ev in evidence:
            parts.append(f"[{ev.get('evidence_id','?')}] {ev.get('quote','')}")

        source = "\n\n---\n\n".join(parts)

        prompt = f"""你是政策知识整理Agent。根据以下政策文件，写一份简洁的纲领性摘要。

## 输出格式
返回一个纯 JSON 对象，只包含5个字段。每个字段是一段中文叙述——不引用原文、不列出证据编号、不要任何标记。

```json
{{
  "policy_name": "政策的正式名称",
  "background": "一段说明政策出台原因和背景",
  "enactment_time": "政策颁布时间（年月即可，如 2020年11月）",
  "goals": "一段说明政策要做什么、影响哪些群体、想解决什么问题",
  "measures": "一段说明核心实施措施和手段"
}}
```

## 规则
- 每段 100-300 字。
- 用你自己的话整合信息，不要复制粘贴原文。
- 不要输出 quote、evidence_id、source 等字段。
- 如果某个字段信息不足，写"信息不足"即可。

## 政策文件内容
{source[:14000]}

返回纯 JSON。"""

        try:
            resp = self.llm.chat.completions.create(
                model="deepseek-chat",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.0,
                max_tokens=3000,
            )
            content = resp.choices[0].message.content or ""
            json_match = re.search(r"\{.*\}", content, re.DOTALL)
            if json_match:
                data = _json.loads(json_match.group(0))
                pk = PolicyKnowledge(
                    policy=data.get("policy_name", ""),
                    overview=data.get("background", ""),
                    background=[
                        DimensionItem(summary=data.get("background", "")),
                    ],
                    goal=[
                        DimensionItem(summary=data.get("goals", "")),
                    ],
                    measures=[
                        DimensionItem(summary=data.get("measures", "")),
                    ],
                )
                return pk
        except Exception as e:
            print(f"[WARN] LLM extraction failed: {e}")

        return self._extract_rule_based()
