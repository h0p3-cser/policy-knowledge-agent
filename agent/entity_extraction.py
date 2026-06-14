"""
Entity Extraction Agent — extracts affected entities and predicts implicit
ecosystem entities that are likely affected but not directly named.

Two-phase:
  Phase 1: Extract explicit entities (国家/企业/个人)
  Phase 2: Predict implicit entities via ecosystem reasoning
"""

from __future__ import annotations
import re
import json as _json
from datetime import datetime

from agent.memory import MemoryStore


CATEGORY_DEFINITIONS = {
    "国家": (
        "地方政府、监管机构、事业单位、公立学校/医院、国有企业、军队等"
        "受政策影响的国家实体。"
        "排除：发文机关本身。"
    ),
    "企业": (
        "公司、企业、工厂、民营企业、外资企业、合资企业、中小企业、"
        "个体工商户、行业协会、产业联盟等被政策影响的企业组织。"
    ),
    "个人": (
        "自然人个体或群体：消费者、居民、农民、学生、教师、工人、"
        "驾驶员、科研人员、老年人、残疾人、未成年人等。"
    ),
}


class EntityExtractionAgent:
    """Extracts explicit entities and predicts implicit ecosystem entities."""

    def __init__(self, memory: MemoryStore, openai_client=None) -> None:
        self.memory = memory
        self.llm = openai_client

    # ---- public API -------------------------------------------------------

    def extract_all(self) -> dict:
        if not self.llm:
            return self._fallback()

        try:
            # Phase 1: explicit entities
            explicit = self._extract_explicit()
            # Phase 2: predict implicit entities from explicit ones
            implicit = self._predict_implicit(explicit)
            return {
                "entities": explicit,
                "implicit_entities": implicit,
                "extracted_at": datetime.now().isoformat(),
            }
        except Exception as e:
            return self._fallback()

    # ---- Phase 1: explicit extraction -------------------------------------

    def _extract_explicit(self) -> dict[str, list[str]]:
        evidence = self.memory.get_evidence()
        documents = self.memory.get_documents()

        if not evidence and not documents:
            return {"国家": [], "企业": [], "个人": []}

        parts: list[str] = []
        for doc in documents:
            raw = doc.get("raw_text", "")
            if raw and len(raw) > 50:
                parts.append(f"[{doc.get('title', '?')}]\n{raw[:3000]}")
        for ev in evidence:
            parts.append(f"[{ev.get('evidence_id', '?')}] {ev.get('quote', '')}")

        source = "\n\n---\n\n".join(parts)

        prompt = f"""你是政策影响实体抽取Agent。提取政策文件中所有**被政策影响**的实体，按三类归类。

- **国家**: {CATEGORY_DEFINITIONS['国家']}
- **企业**: {CATEGORY_DEFINITIONS['企业']}
- **个人**: {CATEGORY_DEFINITIONS['个人']}

规则:
1. 发文机关不算（如"国务院办公厅印发"→排除国务院办公厅）。
2. 提取明确提及或政策措施作用对象合理指向的实体。例如"购置补贴"→购买者。
3. 名称精确。
4. 同名只出现一次。

政策内容:
{source[:10000]}

返回纯 JSON:
```json
{{"国家":[], "企业":[], "个人":[]}}
```"""

        resp = self.llm.chat.completions.create(
            model="deepseek-chat",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.0, max_tokens=2000,
        )
        content = resp.choices[0].message.content or ""
        json_match = re.search(r"\{.*\}", content, re.DOTALL)
        if json_match:
            data = _json.loads(json_match.group(0))
            return {
                "国家": data.get("国家", []),
                "企业": data.get("企业", []),
                "个人": data.get("个人", []),
            }
        return {"国家": [], "企业": [], "个人": []}

    # ---- Phase 2: implicit prediction -------------------------------------

    def _predict_implicit(self, explicit: dict[str, list[str]]) -> dict[str, list[str]]:
        """Predict implicit entities via ecosystem reasoning."""
        all_explicit = []
        for cat, names in explicit.items():
            for name in names:
                all_explicit.append(f"[{cat}] {name}")

        if not all_explicit:
            return {"国家": [], "企业": [], "个人": []}

        explicit_str = "\n".join(all_explicit)

        prompt = f"""你是政策生态分析Agent。以下是政策文件中**已明确提及**的受影响实体：

{explicit_str}

## 任务

基于这些实体，用**生态系统推理**预测还有哪些**未被政策文本明确提及、但很可能同样受到影响的隐性实体**。

## 推理方法

对每个显式实体，思考它所在的生态系统：
- **竞争/替代关系**：同一市场里的竞争者。如"新能源汽车企业"→"传统燃油车企"。
- **上下游关系**：价值链中的供应商/客户。如"车企"→"零部件供应商"、"电池回收企业"。
- **组织层级**：一个组织里的不同角色。如"企业"→"管理者"、"工人"、"股东"。
- **监管/政策链**：一个监管对象→监管者、同级监管对象。如"新能源汽车企业"→"工信部相关司局"。
- **间接波及**：政策措施的连锁反应。如"购车补贴"→"二手车市场"、"汽车金融公司"。
- **同类推导**：一个群体→相似群体。如提到"公交领域"→"出租车领域"、"物流配送"。

## 规则
1. 只输出**未被显式实体列表包含**的新实体。
2. 分类到 国家/企业/个人。
3. 每个类别 2-5 个即可，不必过多。
4. 名称要具体——"传统燃油汽车企业"而不是"其他企业"。

## 输出格式
```json
{{
  "国家": ["隐性实体1", "隐性实体2"],
  "企业": ["隐性实体1", "隐性实体2"],
  "个人": ["隐性实体1", "隐性实体2"]
}}
```"""

        resp = self.llm.chat.completions.create(
            model="deepseek-chat",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3, max_tokens=2000,
        )
        content = resp.choices[0].message.content or ""
        json_match = re.search(r"\{.*\}", content, re.DOTALL)
        if json_match:
            data = _json.loads(json_match.group(0))
            # Remove any overlap with explicit entities
            for cat in ["国家", "企业", "个人"]:
                explicit_set = set(explicit.get(cat, []))
                implicit_list = data.get(cat, [])
                data[cat] = [x for x in implicit_list if x not in explicit_set]
            return {
                "国家": data.get("国家", []),
                "企业": data.get("企业", []),
                "个人": data.get("个人", []),
            }
        return {"国家": [], "企业": [], "个人": []}

    # ---- fallback ---------------------------------------------------------

    def _fallback(self) -> dict:
        evidence = self.memory.get_evidence()
        documents = self.memory.get_documents()

        entity_map: dict[str, list[str]] = {"国家": [], "企业": [], "个人": []}
        seen = set()
        exclude = {"国务院办公厅", "国务院", "中共中央", "全国人大", "全国人大常委会", "中央军委"}

        patterns = {
            "国家": [
                r"([\u4e00-\u9fff]{2,8}(?:政府|部门|主管|机构|机关|委员会|办公厅))",
                r"(地方政府|省级政府|市级政府|县级政府|基层政府)",
                r"([\u4e00-\u9fff]{2,4}(?:部|委|局|厅|办|会|署|院|行))",
            ],
            "企业": [
                r"([\u4e00-\u9fff]{2,12}(?:企业|公司|集团|厂商|制造商))",
                r"([\u4e00-\u9fff]{2,8}(?:行业|产业|协会|商会))",
                r"(市场主体|经营主体|制造业|服务业|平台经济)",
            ],
            "个人": [
                r"([\u4e00-\u9fff]{1,4}(?:消费者|用户|购车人|居民|农民|学生|工人|教师|家长|驾驶员|司机|乘客))",
                r"([\u4e00-\u9fff]{2,6}(?:群众|个人|家庭|住户|职工|员工|劳动者|公民))",
                r"(科研人员|老年人|残疾人|未成年人|退役军人|农民工)",
            ],
        }

        all_text = "\n".join([
            d.get("raw_text", "") for d in documents
        ] + [e.get("quote", "") for e in evidence])

        for cat, pats in patterns.items():
            for pat in pats:
                for m in re.finditer(pat, all_text):
                    name = m.group(1).strip()
                    if len(name) >= 2 and name not in seen and name not in exclude:
                        seen.add(name)
                        entity_map[cat].append(name)

        return {
            "entities": entity_map,
            "implicit_entities": {"国家": [], "企业": [], "个人": []},
            "extracted_at": datetime.now().isoformat(),
            "extraction_method": "rule-based",
        }
