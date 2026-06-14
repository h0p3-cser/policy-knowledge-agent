"""
Question Strategies — per-entity-type hypothesis question generation.

Each strategy produces:
  - 2 upstream hypothesis questions
  - 2 downstream hypothesis questions
  - 2 impact-path questions
  - 1 anomaly/non-obvious relationship question

All questions are: searchable, entity-pointing, non-abstract.
"""

from __future__ import annotations
from typing import Optional

from agent.entity_classifier import EntityType


# ---------------------------------------------------------------------------
# Hypothesis Question data model
# ---------------------------------------------------------------------------

class HypothesisQuestion:
    """A single hypothesis-driven question with metadata."""
    def __init__(
        self,
        question: str,
        question_type: str,  # "upstream" | "downstream" | "impact_path" | "anomaly"
        source_entity: str,
        source_type: str,
        expected_new_entity_category: str,
        dimension: str = "",
    ):
        self.question = question
        self.question_type = question_type
        self.source_entity = source_entity
        self.source_type = source_type
        self.expected_new_entity_category = expected_new_entity_category
        self.dimension = dimension

    def to_dict(self) -> dict:
        return {
            "question": self.question,
            "question_type": self.question_type,
            "source_entity": self.source_entity,
            "source_type": self.source_type,
            "expected_new_entity_category": self.expected_new_entity_category,
            "dimension": self.dimension,
        }

    def __repr__(self) -> str:
        return f"HypothesisQuestion({self.question_type}: {self.question[:40]}...)"


# ---------------------------------------------------------------------------
# Strategy: Company
# ---------------------------------------------------------------------------

class CompanyStrategy:
    """Question strategy for Company-type entities."""

    @staticmethod
    def generate(entity_name: str, policy_context: str = "") -> list[HypothesisQuestion]:
        questions: list[HypothesisQuestion] = []

        # ---- Upstream (2) ----
        questions.append(HypothesisQuestion(
            question=f"{entity_name}的关键原材料或上游供应商是哪些？供应链来源是什么？",
            question_type="upstream",
            source_entity=entity_name,
            source_type="Company",
            expected_new_entity_category="Company",
            dimension="supply_chain",
        ))
        questions.append(HypothesisQuestion(
            question=f"{entity_name}依赖哪些核心技术或专利？技术瓶颈在哪里？",
            question_type="upstream",
            source_entity=entity_name,
            source_type="Company",
            expected_new_entity_category="Company / Infrastructure",
            dimension="technology_dependency",
        ))

        # ---- Downstream (2) ----
        questions.append(HypothesisQuestion(
            question=f"{entity_name}的产品或服务主要销售给哪些下游行业或终端用户？",
            question_type="downstream",
            source_entity=entity_name,
            source_type="Company",
            expected_new_entity_category="Company / Individual",
            dimension="market_outlet",
        ))
        questions.append(HypothesisQuestion(
            question=f"{entity_name}的产能扩张或收缩如何分别影响其下游客户和竞争者？",
            question_type="downstream",
            source_entity=entity_name,
            source_type="Company",
            expected_new_entity_category="Company / Market/System",
            dimension="market_impact",
        ))

        # ---- Impact Path (2) ----
        questions.append(HypothesisQuestion(
            question=f"{entity_name}的生产经营在哪些地区产生就业和经济带动效应？",
            question_type="impact_path",
            source_entity=entity_name,
            source_type="Company",
            expected_new_entity_category="Community / Individual",
            dimension="regional_economic",
        ))
        questions.append(HypothesisQuestion(
            question=f"如果{entity_name}的成本结构发生变化（如原材料涨价），哪些群体或行业会受到连锁影响？",
            question_type="impact_path",
            source_entity=entity_name,
            source_type="Company",
            expected_new_entity_category="Company / Individual",
            dimension="cost_transmission",
        ))

        # ---- Anomaly (1) ----
        questions.append(HypothesisQuestion(
            question=f"是否存在与{entity_name}形成替代或竞争关系的非显性企业或技术路线？",
            question_type="anomaly",
            source_entity=entity_name,
            source_type="Company",
            expected_new_entity_category="Company / Market/System",
            dimension="hidden_competition",
        ))

        return questions


# ---------------------------------------------------------------------------
# Strategy: Government
# ---------------------------------------------------------------------------

class GovernmentStrategy:
    """Question strategy for Government-type entities."""

    @staticmethod
    def generate(entity_name: str, policy_context: str = "") -> list[HypothesisQuestion]:
        questions: list[HypothesisQuestion] = []

        # ---- Upstream (2) ----
        questions.append(HypothesisQuestion(
            question=f"{entity_name}的决策受哪些上级机构或法律法规的约束和指导？",
            question_type="upstream",
            source_entity=entity_name,
            source_type="Government",
            expected_new_entity_category="Government",
            dimension="authority_chain",
        ))
        questions.append(HypothesisQuestion(
            question=f"{entity_name}的预算或资源来自哪些财政渠道或上级拨款？",
            question_type="upstream",
            source_entity=entity_name,
            source_type="Government",
            expected_new_entity_category="Government",
            dimension="fiscal_source",
        ))

        # ---- Downstream (2) ----
        questions.append(HypothesisQuestion(
            question=f"{entity_name}发布的政策直接影响哪些行业或企业？执行链条是什么？",
            question_type="downstream",
            source_entity=entity_name,
            source_type="Government",
            expected_new_entity_category="Company / Market/System",
            dimension="policy_execution",
        ))
        questions.append(HypothesisQuestion(
            question=f"{entity_name}的政策受益群体是谁？是否存在受损群体？",
            question_type="downstream",
            source_entity=entity_name,
            source_type="Government",
            expected_new_entity_category="Individual / Community",
            dimension="beneficiary_analysis",
        ))

        # ---- Impact Path (2) ----
        questions.append(HypothesisQuestion(
            question=f"{entity_name}的政策在不同地区是否存在执行差异？哪些地区受影响最大？",
            question_type="impact_path",
            source_entity=entity_name,
            source_type="Government",
            expected_new_entity_category="Community / Government",
            dimension="regional_variation",
        ))
        questions.append(HypothesisQuestion(
            question=f"{entity_name}的政策传导是否存在时滞？滞后效应对哪些群体影响最深？",
            question_type="impact_path",
            source_entity=entity_name,
            source_type="Government",
            expected_new_entity_category="Individual / Market/System",
            dimension="policy_lag",
        ))

        # ---- Anomaly (1) ----
        questions.append(HypothesisQuestion(
            question=f"{entity_name}是否存在政策目标之间的隐性冲突或未预期的副作用？",
            question_type="anomaly",
            source_entity=entity_name,
            source_type="Government",
            expected_new_entity_category="Government / Market/System",
            dimension="policy_conflict",
        ))

        return questions


# ---------------------------------------------------------------------------
# Strategy: Individual
# ---------------------------------------------------------------------------

class IndividualStrategy:
    """Question strategy for Individual-type entities."""

    @staticmethod
    def generate(entity_name: str, policy_context: str = "") -> list[HypothesisQuestion]:
        questions: list[HypothesisQuestion] = []

        # ---- Upstream (2) ----
        questions.append(HypothesisQuestion(
            question=f"哪些政策或市场变化直接影响{entity_name}的收入水平或就业机会？",
            question_type="upstream",
            source_entity=entity_name,
            source_type="Individual",
            expected_new_entity_category="Government / Market/System",
            dimension="income_driver",
        ))
        questions.append(HypothesisQuestion(
            question=f"{entity_name}获取相关信息的渠道是什么？信息不对称如何影响其决策？",
            question_type="upstream",
            source_entity=entity_name,
            source_type="Individual",
            expected_new_entity_category="Infrastructure / Company",
            dimension="information_channel",
        ))

        # ---- Downstream (2) ----
        questions.append(HypothesisQuestion(
            question=f"{entity_name}的行为变化（如消费、出行、就业选择）如何影响相关产业？",
            question_type="downstream",
            source_entity=entity_name,
            source_type="Individual",
            expected_new_entity_category="Company / Market/System",
            dimension="behavioral_impact",
        ))
        questions.append(HypothesisQuestion(
            question=f"{entity_name}的迁移或流动趋势对原居住地和目标地分别产生什么社会影响？",
            question_type="downstream",
            source_entity=entity_name,
            source_type="Individual",
            expected_new_entity_category="Community / Government",
            dimension="migration_effect",
        ))

        # ---- Impact Path (2) ----
        questions.append(HypothesisQuestion(
            question=f"政策变动如何通过改变{entity_name}的行为进而影响市场供需结构？",
            question_type="impact_path",
            source_entity=entity_name,
            source_type="Individual",
            expected_new_entity_category="Market/System",
            dimension="behavior_market_link",
        ))
        questions.append(HypothesisQuestion(
            question=f"{entity_name}的社会网络关系如何放大或缓冲政策冲击的影响？",
            question_type="impact_path",
            source_entity=entity_name,
            source_type="Individual",
            expected_new_entity_category="Community / Individual",
            dimension="social_network",
        ))

        # ---- Anomaly (1) ----
        questions.append(HypothesisQuestion(
            question=f"是否存在{entity_name}群体内部因政策差异而产生的非预期分化现象？",
            question_type="anomaly",
            source_entity=entity_name,
            source_type="Individual",
            expected_new_entity_category="Individual / Community",
            dimension="internal_differentiation",
        ))

        return questions


# ---------------------------------------------------------------------------
# Strategy: Environment
# ---------------------------------------------------------------------------

class EnvironmentStrategy:
    """Question strategy for Environment-type entities."""

    @staticmethod
    def generate(entity_name: str, policy_context: str = "") -> list[HypothesisQuestion]:
        questions: list[HypothesisQuestion] = []

        # ---- Upstream (2) ----
        questions.append(HypothesisQuestion(
            question=f"哪些产业活动或政策是{entity_name}的主要影响源或污染源？",
            question_type="upstream",
            source_entity=entity_name,
            source_type="Environment",
            expected_new_entity_category="Company / Government",
            dimension="pollution_source",
        ))
        questions.append(HypothesisQuestion(
            question=f"{entity_name}的变化受哪些自然因素或全球气候趋势的驱动？",
            question_type="upstream",
            source_entity=entity_name,
            source_type="Environment",
            expected_new_entity_category="Environment / Market/System",
            dimension="natural_driver",
        ))

        # ---- Downstream (2) ----
        questions.append(HypothesisQuestion(
            question=f"{entity_name}的变化反馈到哪些产业链或经济活动？影响路径是什么？",
            question_type="downstream",
            source_entity=entity_name,
            source_type="Environment",
            expected_new_entity_category="Company / Market/System",
            dimension="eco_feedback",
        ))
        questions.append(HypothesisQuestion(
            question=f"{entity_name}的退化或改善对哪些生物种群或生态系统产生级联效应？",
            question_type="downstream",
            source_entity=entity_name,
            source_type="Environment",
            expected_new_entity_category="Environment / Community",
            dimension="ecological_cascade",
        ))

        # ---- Impact Path (2) ----
        questions.append(HypothesisQuestion(
            question=f"{entity_name}相关的环保政策如何影响企业的生产成本和竞争力？",
            question_type="impact_path",
            source_entity=entity_name,
            source_type="Environment",
            expected_new_entity_category="Company / Market/System",
            dimension="regulatory_cost",
        ))
        questions.append(HypothesisQuestion(
            question=f"{entity_name}的变化通过哪些路径影响居民健康和生活质量？",
            question_type="impact_path",
            source_entity=entity_name,
            source_type="Environment",
            expected_new_entity_category="Individual / Community",
            dimension="health_impact",
        ))

        # ---- Anomaly (1) ----
        questions.append(HypothesisQuestion(
            question=f"针对{entity_name}的保护措施是否产生了未预期的经济或社会副作用？",
            question_type="anomaly",
            source_entity=entity_name,
            source_type="Environment",
            expected_new_entity_category="Community / Market/System",
            dimension="protection_side_effect",
        ))

        return questions


# ---------------------------------------------------------------------------
# Strategy: Community
# ---------------------------------------------------------------------------

class CommunityStrategy:
    """Question strategy for Community-type entities."""

    @staticmethod
    def generate(entity_name: str, policy_context: str = "") -> list[HypothesisQuestion]:
        questions: list[HypothesisQuestion] = []

        # ---- Upstream (2) ----
        questions.append(HypothesisQuestion(
            question=f"{entity_name}的经济主要依赖哪些支柱产业或上级财政转移？",
            question_type="upstream",
            source_entity=entity_name,
            source_type="Community",
            expected_new_entity_category="Company / Government",
            dimension="economic_dependency",
        ))
        questions.append(HypothesisQuestion(
            question=f"哪些上级政策或规划直接决定了{entity_name}的发展方向和资源分配？",
            question_type="upstream",
            source_entity=entity_name,
            source_type="Community",
            expected_new_entity_category="Government",
            dimension="policy_dependency",
        ))

        # ---- Downstream (2) ----
        questions.append(HypothesisQuestion(
            question=f"{entity_name}的产业转型或衰退如何影响周边地区的劳动力流动？",
            question_type="downstream",
            source_entity=entity_name,
            source_type="Community",
            expected_new_entity_category="Individual / Community",
            dimension="labor_mobility",
        ))
        questions.append(HypothesisQuestion(
            question=f"{entity_name}的基础设施建设或更新对邻近地区产生什么辐射效应？",
            question_type="downstream",
            source_entity=entity_name,
            source_type="Community",
            expected_new_entity_category="Infrastructure / Community",
            dimension="infrastructure_spillover",
        ))

        # ---- Impact Path (2) ----
        questions.append(HypothesisQuestion(
            question=f"政策变化如何通过改变{entity_name}的就业结构影响居民收入和社会稳定？",
            question_type="impact_path",
            source_entity=entity_name,
            source_type="Community",
            expected_new_entity_category="Individual",
            dimension="employment_stability",
        ))
        questions.append(HypothesisQuestion(
            question=f"{entity_name}的人口年龄结构和技能结构与政策目标的匹配度如何？是否存在结构性失衡？",
            question_type="impact_path",
            source_entity=entity_name,
            source_type="Community",
            expected_new_entity_category="Individual / Market/System",
            dimension="demographic_match",
        ))

        # ---- Anomaly (1) ----
        questions.append(HypothesisQuestion(
            question=f"{entity_name}是否存在因政策倾斜而产生的非预期社会分层或地区分化？",
            question_type="anomaly",
            source_entity=entity_name,
            source_type="Community",
            expected_new_entity_category="Community / Individual",
            dimension="social_stratification",
        ))

        return questions


# ---------------------------------------------------------------------------
# Strategy: Infrastructure
# ---------------------------------------------------------------------------

class InfrastructureStrategy:
    """Question strategy for Infrastructure-type entities."""

    @staticmethod
    def generate(entity_name: str, policy_context: str = "") -> list[HypothesisQuestion]:
        questions: list[HypothesisQuestion] = []

        # ---- Upstream (2) ----
        questions.append(HypothesisQuestion(
            question=f"{entity_name}的建设或运营依赖于哪些关键技术和设备供应商？",
            question_type="upstream",
            source_entity=entity_name,
            source_type="Infrastructure",
            expected_new_entity_category="Company",
            dimension="tech_supply",
        ))
        questions.append(HypothesisQuestion(
            question=f"{entity_name}的规划布局由哪些政府审批环节和政策文件决定？",
            question_type="upstream",
            source_entity=entity_name,
            source_type="Infrastructure",
            expected_new_entity_category="Government",
            dimension="planning_authority",
        ))

        # ---- Downstream (2) ----
        questions.append(HypothesisQuestion(
            question=f"{entity_name}的建成或扩容如何改变相关产业的空间布局和物流成本？",
            question_type="downstream",
            source_entity=entity_name,
            source_type="Infrastructure",
            expected_new_entity_category="Company / Market/System",
            dimension="spatial_reorganization",
        ))
        questions.append(HypothesisQuestion(
            question=f"{entity_name}的服务覆盖范围对哪些群体或地区的可及性影响最大？",
            question_type="downstream",
            source_entity=entity_name,
            source_type="Infrastructure",
            expected_new_entity_category="Individual / Community",
            dimension="accessibility",
        ))

        # ---- Impact Path (2) ----
        questions.append(HypothesisQuestion(
            question=f"{entity_name}的运营成本和定价机制如何影响下游用户的使用行为和产业竞争力？",
            question_type="impact_path",
            source_entity=entity_name,
            source_type="Infrastructure",
            expected_new_entity_category="Company / Individual",
            dimension="cost_pricing",
        ))
        questions.append(HypothesisQuestion(
            question=f"{entity_name}的故障或瓶颈对经济社会运行的潜在冲击路径是什么？",
            question_type="impact_path",
            source_entity=entity_name,
            source_type="Infrastructure",
            expected_new_entity_category="Company / Community",
            dimension="failure_ripple",
        ))

        # ---- Anomaly (1) ----
        questions.append(HypothesisQuestion(
            question=f"{entity_name}是否存在因技术迭代而产生的沉没成本风险或被替代的可能性？",
            question_type="anomaly",
            source_entity=entity_name,
            source_type="Infrastructure",
            expected_new_entity_category="Infrastructure / Market/System",
            dimension="obsolescence_risk",
        ))

        return questions


# ---------------------------------------------------------------------------
# Strategy: Market/System
# ---------------------------------------------------------------------------

class MarketSystemStrategy:
    """Question strategy for Market/System-type entities."""

    @staticmethod
    def generate(entity_name: str, policy_context: str = "") -> list[HypothesisQuestion]:
        questions: list[HypothesisQuestion] = []

        # ---- Upstream (2) ----
        questions.append(HypothesisQuestion(
            question=f"{entity_name}的结构变化由哪些关键政策或技术突破驱动？",
            question_type="upstream",
            source_entity=entity_name,
            source_type="Market/System",
            expected_new_entity_category="Government / Infrastructure",
            dimension="structural_driver",
        ))
        questions.append(HypothesisQuestion(
            question=f"{entity_name}的价格形成机制由哪些核心参与者的行为主导？",
            question_type="upstream",
            source_entity=entity_name,
            source_type="Market/System",
            expected_new_entity_category="Company / Government",
            dimension="price_formation",
        ))

        # ---- Downstream (2) ----
        questions.append(HypothesisQuestion(
            question=f"{entity_name}的重组或重构如何改变产业链上不同环节的议价能力和利润分配？",
            question_type="downstream",
            source_entity=entity_name,
            source_type="Market/System",
            expected_new_entity_category="Company / Market/System",
            dimension="value_redistribution",
        ))
        questions.append(HypothesisQuestion(
            question=f"{entity_name}是否出现集中度上升趋势？对中小参与者和消费者的影响是什么？",
            question_type="downstream",
            source_entity=entity_name,
            source_type="Market/System",
            expected_new_entity_category="Company / Individual",
            dimension="concentration_effect",
        ))

        # ---- Impact Path (2) ----
        questions.append(HypothesisQuestion(
            question=f"{entity_name}的供需失衡如何通过价格信号传导至上下游产业和终端消费者？",
            question_type="impact_path",
            source_entity=entity_name,
            source_type="Market/System",
            expected_new_entity_category="Company / Individual",
            dimension="price_transmission",
        ))
        questions.append(HypothesisQuestion(
            question=f"{entity_name}的变化会引发哪些替代性市场或新商业模式的兴起？",
            question_type="impact_path",
            source_entity=entity_name,
            source_type="Market/System",
            expected_new_entity_category="Market/System / Company",
            dimension="market_substitution",
        ))

        # ---- Anomaly (1) ----
        questions.append(HypothesisQuestion(
            question=f"{entity_name}中是否存在被主流分析忽视的边缘参与者或非正规经济活动？",
            question_type="anomaly",
            source_entity=entity_name,
            source_type="Market/System",
            expected_new_entity_category="Individual / Company",
            dimension="hidden_economy",
        ))

        return questions


# ---------------------------------------------------------------------------
# Strategy Dispatcher
# ---------------------------------------------------------------------------

_STRATEGY_MAP = {
    "Company": CompanyStrategy,
    "Government": GovernmentStrategy,
    "Individual": IndividualStrategy,
    "Environment": EnvironmentStrategy,
    "Community": CommunityStrategy,
    "Infrastructure": InfrastructureStrategy,
    "Market/System": MarketSystemStrategy,
}


def generate_questions_for_entity(
    entity_name: str,
    entity_type: str | None = None,
    policy_context: str = "",
) -> list[HypothesisQuestion]:
    """
    Generate hypothesis questions for a single entity.

    If entity_type is not provided, it will be auto-classified.
    """
    from agent.entity_classifier import EntityClassifier
    if entity_type is None:
        entity_type = EntityClassifier.classify(entity_name)

    strategy_cls = _STRATEGY_MAP.get(entity_type, MarketSystemStrategy)
    return strategy_cls.generate(entity_name, policy_context)


def generate_questions_for_entities(
    entities: list[str],
    entity_types: dict[str, str] | None = None,
    policy_context: str = "",
) -> dict[str, list[HypothesisQuestion]]:
    """
    Generate hypothesis questions for multiple entities.

    Returns: {entity_name: [HypothesisQuestion, ...]}
    """
    from agent.entity_classifier import EntityClassifier

    result: dict[str, list[HypothesisQuestion]] = {}
    for entity in entities:
        etype = (entity_types or {}).get(entity)
        if etype is None:
            etype = EntityClassifier.classify(entity)
        result[entity] = generate_questions_for_entity(entity, etype, policy_context)
    return result
