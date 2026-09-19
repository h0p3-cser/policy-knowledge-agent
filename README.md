# Policy Knowledge Discovery Agent

> 政策知识发现 Agent — 从权威政府网站自动化搜索、解析、结构化政策文本，构建可分析的政策知识图谱。

[![Python](https://img.shields.io/badge/Python-3.13+-blue.svg)](https://www.python.org/)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![DeepSeek](https://img.shields.io/badge/LLM-DeepSeek-orange.svg)](https://www.deepseek.com/)

---


**Policy Knowledge Discovery Agent** 是一个 LLM 驱动的 AI Agent 系统，它自动化完成以下流程：

```
用户输入政策关键词（如"新能源汽车补贴"）
      │
      ▼
 ① 搜索 13 个权威政府来源 → 下载相关文档
      │
      ▼
 ② 从文档中提取精确证据引用（不做改写、不产生幻觉）
      │
      ▼
 ③ 构建多维度结构化知识图谱：
    ├── 政策背景 (background)
    ├── 政策目标 (goals)
    ├── 政策措施 (measures)
    ├── 目标群体 (target_groups)
    ├── 实施主体 (implementers)
    ├── 时间线 (timeline)
    ├── 显式利益相关者 (explicit stakeholders)
    └── 隐式利益相关者 (implicit stakeholders)
      │
      ▼
 ④ 通过生态系统推理发现受影响实体 + 实体关系图
      │
      ▼
 ⑤ 导出 JSON / Markdown / CSV / 可视化图谱
```

### 核心设计原则

- **Evidence-First（证据优先）**：一切结论源自原始文档精确引用，LLM 只做分类和整合，不做内容生成
- **Append-Only Memory（只追加存储）**：所有中间产物以 JSON 数组追加写入磁盘，全程可追溯、可回放
- **LLM 可选降级**：每个 LLM 调用环节都有规则/正则回退路径，无 API Key 也可运行基础功能

---

## 系统架构

```
main.py                          # 入口：CLI 交互 / 命令行参数
  │
  ├── agent/manager.py            # 流程编排器 (AgentManager)
  │     ├── agent/retrieval.py        # 搜索 & 下载文档
  │     ├── agent/evidence.py         # 从文档抽取证据
  │     ├── agent/timeline.py         # 构建时间线
  │     ├── agent/policy_extraction.py # LLM 知识图谱生成
  │     ├── agent/stakeholder.py      # 利益相关者发现
  │     └── agent/entity_extraction.py # 受影响实体抽取
  │
  ├── agent/memory.py             # 持久化存储 (append-only JSON)
  ├── agent/models.py             # Pydantic 数据模型
  ├── agent/cli.py                # 交互式终端界面 (rich)
  │
  └── visualization/              # 🔶 独立可视化分析模块
        ├── tree_builder.py            # 搜索轨迹 → 树/DAG 重建
        ├── graph_exporter.py          # NetworkX / JSON / DOT 导出
        ├── depth_analyzer.py          # 深度分层统计
        ├── path_reconstructor.py      # 路径回溯与合并
        ├── renderer.py                # graphviz / matplotlib / pyvis 渲染
        └── export_api.py              # 科研导出统一接口
```

### 搜索来源

| # | 网站 | 说明 |
|---|------|------|
| 1 | `www.gov.cn` | 国务院政策文件库 |
| 2 | `flk.npc.gov.cn` | 全国人大法律法规库 |
| 3 | `xzfg.moj.gov.cn` | 司法部行政法规库 |
| 4-13 | ... | 政府信息公开、国家规章库、人民网、求是网等 10 个来源 |

> 详见 `agent/models.py` 中的 `SEARCH_SOURCES` 常量

---

## 快速开始

### 环境要求

- Python 3.13+
- DeepSeek API Key（可选，无 Key 时使用规则回退）

### 安装

```bash
git clone https://github.com/hope-wsv/policy-knowledge-agent.git
cd policy-knowledge-agent

# 创建虚拟环境
python3 -m venv venv
source venv/bin/activate

# 安装依赖
pip install -r requirements.txt

# 可视化模块额外依赖（可选）
pip install graphviz pyvis matplotlib networkx
brew install graphviz        # macOS 系统依赖，用于 graphviz 渲染

# 配置 API Key
cp .env.example .env         # 编辑 .env 填入你的 API Key
```

### 运行

```bash
# 交互式 CLI
python main.py

# 指定政策关键词 + 全流程导出
python main.py --policy "新能源汽车补贴" --export

# 非交互模式（输出 JSON 到 stdout）
python main.py --policy "新能源汽车补贴" --no-cli
```

### CLI 命令

| 命令 | 说明 |
|------|------|
| `/help` | 显示帮助 |
| `/status` | 显示当前工作状态 |
| `/search again` | 重新搜索 |
| `/rebuild` | 从全部文档重建知识图谱 |
| `/show graph` | 显示知识图谱 |
| `/show evidence` | 显示证据库 |
| `/show timeline` | 显示时间线 |
| `/export json` | 导出 JSON |
| `/export md` | 导出 Markdown |
| `/export csv` | 导出 CSV |
| `/export entities` | 导出受影响实体 JSON |
| `/quit` | 退出 |

---

## 输出数据结构

### PolicyKnowledge（核心输出）

```json
{
  "policy": "新能源汽车产业发展规划（2021—2035年）",
  "overview": "为推动我国新能源汽车产业实现高质量发展...",
  "background": [{"summary": "...", "evidence": ["原文引用..."], "evidence_ids": ["E-xxx"]}],
  "goal": [{"summary": "...", "evidence": [...], "evidence_ids": [...]}],
  "measures": [{"summary": "...", "evidence": [...], "evidence_ids": [...]}],
  "target_group": [],
  "implementer": [],
  "timeline": [{"date": "2020-11-02", "event": "[首次提出] ...", "source": "..."}],
  "explicit_stakeholders": [{"stakeholder": "新能源汽车企业", "reason": "...", "is_explicit": true}],
  "implicit_stakeholders": [{"stakeholder": "消费者", "reason": "...", "is_explicit": false}]
}
```

### 受影响实体输出

```json
{
  "entities": {
    "国家": ["地方政府", "交通运输管理部门"],
    "企业": ["新能源汽车企业", "动力电池供应商"],
    "个人": ["消费者", "充电桩安装从业人员"]
  },
  "implicit_entities": {
    "国家": ["国家电网及地方电力公司"],
    "企业": ["传统燃油汽车企业"],
    "个人": ["传统燃油车维修技师"]
  }
}
```

---

## 可视化模块

独立的 `visualization/` 模块将搜索轨迹转换为可分析图数据：

```python
from visualization import export_for_research
from visualization.models import SearchTrace

traces = [SearchTrace(trace_id="T001", entity="...", ...)]
result = export_for_research(traces, output_dir="output", render_images=True)
```

生成文件：
- `research_graph.png` — 静态层级图（graphviz，论文质量）
- `research_graph.html` — 交互式图谱（pyvis，可缩放拖拽）
- `research_graph.json` — JSON 图数据
- `depth_analysis.json` — 深度分层统计
- `convergence_metrics.json` — 收敛指标
- `path_summary.json` — 路径分析
- `research_graph.dot` — graphviz DOT 源文件

详见 [TECHNICAL_DOC.md](./TECHNICAL_DOC.md)

---

## 技术栈

| 层级 | 技术 |
|------|------|
| 语言 | Python 3.13+ |
| 异步 HTTP | `httpx` |
| HTML 解析 | `beautifulsoup4` + `lxml` |
| LLM 接口 | `openai` SDK → DeepSeek (`deepseek-chat`) |
| 数据模型 | `pydantic` v2 |
| 图分析 | `networkx` |
| 可视化 | `graphviz` / `matplotlib` / `pyvis` |
| CLI 交互 | `rich` |

---

## 许可证

MIT License

---

> **对接联系人**: 请通过 Issues 或 PR 参与贡献。
> **最后更新**: 2026-06-14
