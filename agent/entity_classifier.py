"""
Entity Type Classifier — determines the type of each discovered entity.

Classification is keyword + pattern-based (deterministic).
No LLM calls — fast, reproducible, deterministic.

Types (7):
  - Company          (公司/企业)
  - Government       (政府/政策机构/监管机构)
  - Individual       (个人/群体)
  - Environment      (环境/资源/生态系统)
  - Community        (社区/地区/社会群体)
  - Infrastructure   (基础设施/系统类实体)
  - Market/System    (市场/行业结构)
"""

from __future__ import annotations
from typing import Optional
import re


# ---------------------------------------------------------------------------
# Type definitions
# ---------------------------------------------------------------------------

EntityType = str  # Literal union for type safety in documentation

ENTITY_TYPES: list[str] = [
    "Company",
    "Government",
    "Individual",
    "Environment",
    "Community",
    "Infrastructure",
    "Market/System",
]

ENTITY_TYPE_DESCRIPTIONS: dict[str, str] = {
    "Company": "公司、企业、工厂、制造商、供应商、服务商等商业组织",
    "Government": "政府部门、监管机构、政策制定机关、地方政府、事业单位",
    "Individual": "自然人个体或群体：消费者、居民、工人、农民、学生等",
    "Environment": "环境、资源、生态系统、能源、碳排放等自然/物理实体",
    "Community": "社区、地区、城市、农村、区域、社会群体",
    "Infrastructure": "基础设施、交通系统、电网、网络、公共服务设施",
    "Market/System": "市场、行业结构、产业链、金融体系、价格机制等抽象系统",
}


# ---------------------------------------------------------------------------
# Pattern sets per type (Chinese-focused)
# ---------------------------------------------------------------------------

_PATTERNS: dict[str, list[str]] = {
    "Company": [
        # 明确企业标识
        r"(公司|企业|集团|厂|厂商|制造商|供应商|服务商|运营商|经销商|零售商)$",
        r"(公司|企业|集团|厂|厂商|制造商|供应商|服务商|运营商)(?!政府|部门|机关)",
        # 行业组织
        r"(协会|商会|行会|联盟|平台)",
        # 金融机构
        r"(银行|保险|证券|基金|信托|期货|担保|金融|信贷|融资|投资)(公司|机构|企业)?",
        # 特定企业类型
        r"(国企|央企|民企|外企|合资|独资|个体户|工商户|中小企业|小微企业)",
        r"(新能源汽车|动力电池|充电桩|光伏|风电|储能|芯片|半导体|医药|互联网|电商|物流|航天)",
    ],
    "Government": [
        # 政府部门
        r"(国务院|中共中央|全国人大|全国政协|中央军委|发改委|财政部|工信部|教育部|科技部|生态环境部|自然资源部|住建部|交通部|水利部|商务部|文旅部|卫健委|人社部|民政部|审计署|人民银行|银保监会|证监会|外汇局)$",
        r"(政府|部门|机关|机构|委员会|办公厅|管理局|监管局|办事[处厅])$",
        r"(省|市|县|区|乡|镇|街道|村)(政府|人民|党委)",
        # 政策相关
        r"(政策|法规|条例|办法|规划|方案|补贴|优惠|减免|标准)",
        # 司法
        r"(法院|检察院|公安|司法|监察)",
    ],
    "Individual": [
        r"(消费者|用户|顾客|客户|购车人|购房人|投保人|参保人)$",
        r"(居民|村民|市民|群众|公众|百姓|个人|家庭|住户)$",
        r"(工人|职工|员工|劳动者|雇员|农民工|打工者|从业人[员者]|工作者)$",
        r"(农民|农户|渔民|牧民|林农)$",
        r"(学生|教师|教授|科研人[员者]|学者|专家|医生|护士|患者|病人)$",
        r"(老年人|退休人员|残疾人|未成年人|儿童|妇女|孕[产妇]|军人|退役军人)$",
        r"(驾驶员|司机|乘客|行人|骑手|快递员|外卖[员骑])$",
    ],
    "Environment": [
        # 自然实体
        r"(环境|生态|气候|大气|水[质源体]|土壤|空气|森林|草原|湿地|海洋|河流|湖泊|矿产|能源|生物多样性)$",
        r"(碳[排中]|碳中和|碳排放|碳达峰|碳交易|温室气体|PM2\.5|雾霾)",
        r"(污染物|废弃物|排放|废气|废水|固废|危废|噪声)",
        r"(可再生|清洁|绿色|低碳|节能|减排|环保|循环)",
        # 资源
        r"(锂矿|钴矿|镍矿|稀土|石油|天然气|煤炭|光伏|风电|水电|核电|氢能)",
    ],
    "Community": [
        r"(社区|小区|街道|村镇|乡村|农村|城市|城镇|县城|地区|区域|片区|新区|开发区|园区|高新区|自贸区)$",
        r"(京津冀|长三角|珠三角|粤港澳|成渝|长江经济带|黄河流域)",
        r"(东部|西部|南部|北部|中部|沿海|内陆|边疆)",
        r"(民族地区|贫困地区|革命老区|资源枯竭城市|资源型城市)",
    ],
    "Infrastructure": [
        r"(基础设施|公共设施|交通|运输|铁路|公路|高铁|地铁|机场|港口|桥梁|隧道|管道|电网|通信|网络|基站|宽带|5G|物联网|数据中心|云计算|卫星)$",
        r"(充电桩|换电站|加氢站|加油站|充电站|停车[场库]|物流园|仓储)",
        r"(水利|供水|排水|污水|垃圾|供暖|燃气)",
        r"(学校|医院|图书馆|体育馆|公园|绿地|广场|公共空间)",
    ],
    "Market/System": [
        r"(市场|行业|产业|供应链|产业链|价值链|生态圈|体系|机制|体制|制度|结构|格局|趋势|周期)$",
        r"(供需|价格|竞争|垄断|寡头|份额|规模|容量|增速)",
        r"(金融市场|资本市场|货币市场|债券市场|股票市场|期货市场|外汇市场)",
        r"(房地产|楼市|房价|土地|住房|租赁|商业地产)",
        r"(数字经济|平台经济|共享经济|实体经济|虚拟经济|循环经济)",
    ],
}


class EntityClassifier:
    """
    Deterministic entity type classifier.

    Classifies entities into one of 7 types based on keyword/pattern matching.
    Priority order: more specific patterns match first.
    """

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    @staticmethod
    def classify(entity_name: str) -> EntityType:
        """
        Classify a single entity name into one of 7 types.

        Returns "Market/System" as default fallback for ambiguous entities.
        """
        name = entity_name.strip()

        # Check each type's patterns (in priority order)
        for etype in ENTITY_TYPES:
            if EntityClassifier._matches_type(name, etype):
                return etype

        # Fallback: heuristic based on entity length and content
        return EntityClassifier._heuristic_fallback(name)

    @staticmethod
    def classify_batch(entities: list[str]) -> dict[str, EntityType]:
        """Classify multiple entities at once."""
        return {e: EntityClassifier.classify(e) for e in entities}

    @staticmethod
    def classify_with_confidence(entity_name: str) -> tuple[EntityType, float]:
        """
        Classify and return confidence score.
        1.0 = definitive pattern match; < 1.0 = fallback.
        """
        etype = EntityClassifier.classify(entity_name)
        name = entity_name.strip()

        # If matched by pattern, high confidence
        for pat in _PATTERNS.get(etype, []):
            if re.search(pat, name):
                return etype, 1.0

        # Fallback = lower confidence
        return etype, 0.5

    @staticmethod
    def is_type(entity_name: str, etype: EntityType) -> bool:
        """Check if entity matches a specific type."""
        return EntityClassifier.classify(entity_name) == etype

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    @staticmethod
    def _matches_type(name: str, etype: EntityType) -> bool:
        """Check if entity name matches any pattern for the given type."""
        for pat in _PATTERNS.get(etype, []):
            if re.search(pat, name):
                return True
        return False

    @staticmethod
    def _heuristic_fallback(name: str) -> EntityType:
        """Heuristic fallback when no pattern matches."""
        # Contains government-related keywords
        if re.search(r"(政策|补贴|优惠|减免|税收|财政|监管|审批|许可|标准|规范)", name):
            return "Government"

        # Contains entity keywords
        if re.search(r"(企业|公司|集团|产业|行业|制造业)", name):
            return "Company"

        # Contains personal keywords
        if re.search(r"(居民|消费者|群众|个人|农民|工人|学生|教师)", name):
            return "Individual"

        # Default
        return "Market/System"
