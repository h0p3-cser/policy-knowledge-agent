"""
CLI Interface — terminal control commands for the Policy Knowledge Discovery Agent.
Supports: /help, /status, /show memory, /show evidence, /show timeline,
/show graph, /search again, /rebuild, /export, /clear cache, /quit
"""

from __future__ import annotations
import json
import time
import asyncio
from datetime import datetime
from pathlib import Path
from typing import Optional

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.markdown import Markdown
from rich.syntax import Syntax
from rich import box

from agent.memory import MemoryStore
from agent.models import Document, Evidence, TimelineEntry, PolicyKnowledge, LogEntry


class CLI:
    """Interactive terminal interface for the Policy Knowledge Discovery Agent."""

    COMMANDS = {
        "/help": "显示帮助",
        "/status": "显示当前工作状态",
        "/show memory": "显示记忆统计",
        "/show evidence": "显示证据库",
        "/show timeline": "显示时间线",
        "/show graph": "显示知识图谱",
        "/search again": "重新搜索",
        "/rebuild": "重建知识图谱",
        "/export json": "导出JSON",
        "/export md": "导出Markdown",
        "/export csv": "导出CSV",
        "/export entities": "导出受影响实体JSON",
        "/clear cache": "清空缓存",
        "/quit": "退出",
        "/tree discover": "运行树状搜索发现",
        "/tree status": "树状搜索状态",
        "/tree export": "导出树状搜索结果",
            }

    def __init__(self, memory: MemoryStore, agent_manager=None, policy_name: str = "") -> None:
        self.console = Console()
        self.memory = memory
        self.manager = agent_manager
        self.policy_name = policy_name

    def _run_async(self, coro):
        """Run an async coroutine from sync code, safe with existing event loop."""
        import threading
        result = [None]
        error = [None]
        def _target():
            try:
                result[0] = asyncio.run(coro)
            except Exception as e:
                error[0] = e
        t = threading.Thread(target=_target)
        t.start()
        t.join()
        if error[0]:
            raise error[0]
        return result[0]

    # ---- main loop --------------------------------------------------------

    def run(self) -> None:
        self._print_banner()
        while True:
            try:
                cmd = self.console.input("[bold cyan]> [/bold cyan]").strip()
                if not cmd:
                    continue
                if cmd.startswith("/"):
                    handled = self._handle_command(cmd)
                    if cmd == "/quit":
                        break
                else:
                    self.console.print(f"[yellow]搜索政策: {cmd}[/yellow]")
                    self.policy_name = cmd
                    if self.manager:
                        self._run_async(self.manager.search(cmd))
                        self.console.print("[green]搜索完成。使用 /status 查看状态，/rebuild 构建知识图谱。[/green]")
            except KeyboardInterrupt:
                self.console.print("\n[yellow]使用 /quit 退出。[/yellow]")
            except EOFError:
                break
        self.console.print("[dim]再见。[/dim]")

    # ---- command handlers -------------------------------------------------

    def _handle_command(self, cmd: str) -> bool:
        cmd = cmd.strip()
        handlers = {
            "/help": self._cmd_help,
            "/status": self._cmd_status,
            "/show memory": self._cmd_show_memory,
            "/show evidence": self._cmd_show_evidence,
            "/show timeline": self._cmd_show_timeline,
            "/show graph": self._cmd_show_graph,
            "/search again": self._cmd_search_again,
            "/rebuild": self._cmd_rebuild,
            "/export json": self._cmd_export_json,
            "/export md": self._cmd_export_md,
            "/export csv": self._cmd_export_csv,
            "/export entities": self._cmd_export_entities,
            "/clear cache": self._cmd_clear_cache,
            "/quit": self._cmd_quit,
            "/tree discover": self._cmd_tree_discover,
            "/tree status": self._cmd_tree_status,
            "/tree export": self._cmd_tree_export,
                    }
        if cmd in handlers:
            return handlers[cmd]()
        self.console.print(f"[red]未知命令: {cmd}[/red]。输入 /help 查看可用命令。")
        return False

    def _cmd_help(self) -> bool:
        table = Table(title="可用命令", box=box.ROUNDED)
        table.add_column("命令", style="cyan", no_wrap=True)
        table.add_column("说明", style="white")
        for cmd, desc in self.COMMANDS.items():
            table.add_row(cmd, desc)
        self.console.print(table)
        return True

    def _cmd_status(self) -> bool:
        stats = self.memory.stats()
        table = Table(title=f"工作状态 — [{self.policy_name or '未设定'}]", box=box.ROUNDED)
        table.add_column("项目", style="cyan")
        table.add_column("数量", style="green")
        table.add_row("📄 已采集文档", str(stats["documents"]))
        table.add_row("📌 已提取证据", str(stats["evidence"]))
        table.add_row("📅 时间线事件", str(stats["timeline"]))
        table.add_row("🧠 政策知识图谱", str(stats["policy_graph"]))
        table.add_row("📝 操作日志", str(stats["logs"]))
        self.console.print(table)
        return True

    def _cmd_show_memory(self) -> bool:
        stats = self.memory.stats()
        self.console.print(Panel.fit(
            "\n".join([
                f"[cyan]文档数量:[/cyan] {stats['documents']}",
                f"[cyan]证据数量:[/cyan] {stats['evidence']}",
                f"[cyan]时间线事件:[/cyan] {stats['timeline']}",
                f"[cyan]知识图谱:[/cyan] {stats['policy_graph']}",
                f"[cyan]日志数量:[/cyan] {stats['logs']}",
            ]),
            title="记忆状态", border_style="cyan",
        ))
        return True

    def _cmd_show_evidence(self) -> bool:
        evidence = self.memory.get_evidence()
        if not evidence:
            self.console.print("[yellow]暂无证据。[/yellow]")
            return True
        self.console.print(f"[bold]证据库 — 共 {len(evidence)} 条[/bold]\n")
        for ev in evidence[-20:]:
            eid = ev.get("evidence_id", "?")
            etype = ev.get("evidence_type", "?")
            src = ev.get("source_title", "?")[:40]
            quote = ev.get("quote", "")
            if len(quote) > 200:
                quote = quote[:200] + "..."
            self.console.print(Panel(
                f"[dim]来源:[/dim] {src}\n[dim]类型:[/dim] {etype}\n\n[white]{quote}[/white]",
                title=f"[bold yellow]{eid}[/bold yellow]",
                border_style="yellow",
            ))
        return True

    def _cmd_show_timeline(self) -> bool:
        timeline = self.memory.get_timeline()
        if not timeline:
            self.console.print("[yellow]暂无时间线。[/yellow]")
            return True
        table = Table(title="政策时间线", box=box.ROUNDED)
        table.add_column("日期", style="cyan")
        table.add_column("事件", style="white")
        table.add_column("来源", style="dim")
        for entry in timeline:
            table.add_row(
                entry.get("date", "?"),
                entry.get("event", "?")[:100],
                entry.get("source", "?")[:50],
            )
        self.console.print(table)
        return True

    def _cmd_show_graph(self) -> bool:
        graph = self.memory.get_policy_graph()
        if not graph:
            self.console.print("[yellow]暂无知识图谱。请先运行 /rebuild 从证据构建图谱。[/yellow]")
            return True

        # Overview
        overview = graph.get("overview", "")
        if overview:
            self.console.print(Panel(
                overview,
                title=f"[bold green]📋 政策总览 — {graph.get('policy', '')}[/bold green]",
                border_style="green",
            ))

        # Each dimension
        sections = [
            ("📖 背景 (Background)", "background", "dim"),
            ("🎯 政策目标 (Goals)", "goal", "yellow"),
            ("👥 目标群体 (Target Groups)", "target_group", "cyan"),
            ("🏛️ 实施主体 (Implementers)", "implementer", "magenta"),
            ("📋 政策措施 (Measures)", "measures", "green"),
        ]

        for label, key, color in sections:
            items = graph.get(key, [])
            if not items:
                continue
            self.console.print(f"\n[bold {color}]{label} ({len(items)} 条)[/bold {color}]")
            for i, item in enumerate(items, 1):
                summary = item.get("summary", "")
                evidence = item.get("evidence", [])
                evidence_ids = item.get("evidence_ids", [])

                self.console.print(Panel(
                    f"[white]{summary}[/white]\n\n"
                    f"[dim]支撑证据 ({len(evidence)} 条):[/dim]\n" +
                    "\n".join(f"  [yellow]›[/yellow] {e[:150]}" for e in evidence[:3]) +
                    (f"\n\n[dim]证据ID: {', '.join(evidence_ids)}[/dim]" if evidence_ids else ""),
                    title=f"[bold]{label} #{i}[/bold]",
                    border_style=color,
                ))

        # Stakeholders
        explicit = graph.get("explicit_stakeholders", [])
        if explicit:
            self.console.print(f"\n[bold]👤 显式利益相关者 ({len(explicit)} 个)[/bold]")
            for s in explicit:
                self.console.print(f"  • [cyan]{s.get('stakeholder', '?')}[/cyan]: {s.get('reason', '?')[:120]}")

        implicit = graph.get("implicit_stakeholders", [])
        if implicit:
            self.console.print(f"\n[bold]👥 隐式利益相关者 ({len(implicit)} 个)[/bold]")
            for s in implicit:
                self.console.print(f"  • [cyan]{s.get('stakeholder', '?')}[/cyan]: {s.get('reason', '?')[:120]}")

        return True

    def _cmd_search_again(self) -> bool:
        if not self.policy_name:
            self.console.print("[red]请先设置政策关键词。[/red]")
            return True
        self.console.print(f"[yellow]重新搜索: {self.policy_name}[/yellow]")
        if self.manager:
            t0 = time.time()
            self._run_async(self.manager.search(self.policy_name))
            elapsed = time.time() - t0
            self.console.print(f"[green]搜索完成。耗时: {elapsed:.1f}s。请运行 /rebuild 构建知识图谱。[/green]")
        return True

    def _cmd_rebuild(self) -> bool:
        self.console.print("[yellow]从证据重建知识图谱...（调用 LLM 进行深度分析）[/yellow]")
        if self.manager:
            t0 = time.time()
            self._run_async(self.manager.rebuild())
            elapsed = time.time() - t0
            self.console.print(f"[green]✅ 知识图谱重建完成。耗时: {elapsed:.1f}s[/green]")
            self.console.print("[dim]使用 /show graph 查看完整图谱。[/dim]")
        return True

    def _cmd_export_json(self) -> bool:
        graph = self.memory.get_policy_graph()
        evidence = self.memory.get_evidence()
        timeline = self.memory.get_timeline()

        if not graph:
            self.console.print("[red]请先运行 /rebuild 构建知识图谱后再导出。[/red]")
            return True

        export = {
            "policy_knowledge_graph": graph,
            "evidence_count": len(evidence),
            "evidence": evidence,
            "timeline": timeline,
            "exported_at": datetime.now().isoformat(),
            "policy_name": self.policy_name,
        }

        export_dir = Path(__file__).resolve().parent.parent / "exports"
        export_dir.mkdir(parents=True, exist_ok=True)
        path = export_dir / "policy_graph" / f"policy_{datetime.now():%Y%m%d_%H%M%S}.json"
        with open(path, "w", encoding="utf-8") as f:
            json.dump(export, f, ensure_ascii=False, indent=2)

        self.console.print(f"[green]✅ 已导出 JSON: {path}[/green]")
        return True

    def _cmd_export_md(self) -> bool:
        graph = self.memory.get_policy_graph()
        evidence = self.memory.get_evidence()
        timeline = self.memory.get_timeline()

        if not graph:
            self.console.print("[red]请先运行 /rebuild 构建知识图谱后再导出。[/red]")
            return True

        md_lines = [
            f"# 政策知识图谱: {graph.get('policy', self.policy_name)}",
            "",
        ]

        # Overview
        overview = graph.get("overview", "")
        if overview:
            md_lines.append("## 📋 政策总览\n")
            md_lines.append(overview)
            md_lines.append("")

        # Each dimension
        sections = [
            ("📖 背景", "background"),
            ("🎯 政策目标", "goal"),
            ("👥 目标群体", "target_group"),
            ("🏛️ 实施主体", "implementer"),
            ("📋 政策措施", "measures"),
        ]

        for label, key in sections:
            items = graph.get(key, [])
            if not items:
                continue
            md_lines.append(f"## {label}\n")
            for i, item in enumerate(items, 1):
                md_lines.append(f"### {i}. {item.get('summary', '')[:80]}...\n")
                md_lines.append(item.get("summary", ""))
                md_lines.append("")
                ev_list = item.get("evidence", [])
                ev_ids = item.get("evidence_ids", [])
                if ev_list:
                    md_lines.append("**支撑证据：**\n")
                    for j, ev in enumerate(ev_list):
                        eid = ev_ids[j] if j < len(ev_ids) else "?"
                        md_lines.append(f"> [{eid}] {ev}\n")
                md_lines.append("")

        # Stakeholders
        explicit = graph.get("explicit_stakeholders", [])
        if explicit:
            md_lines.append("## 👤 显式利益相关者\n")
            for s in explicit:
                md_lines.append(f"- **{s.get('stakeholder', '?')}**: {s.get('reason', '?')}\n")

        implicit = graph.get("implicit_stakeholders", [])
        if implicit:
            md_lines.append("\n## 👥 隐式利益相关者\n")
            for s in implicit:
                md_lines.append(f"- **{s.get('stakeholder', '?')}**: {s.get('reason', '?')}\n")

        # Timeline
        if timeline:
            md_lines.append("\n## 📅 时间线\n")
            for entry in timeline:
                md_lines.append(f"- **{entry.get('date', '?')}**: {entry.get('event', '?')}\n")

        # Evidence appendix
        if evidence:
            md_lines.append(f"\n## 📌 证据附录（共 {len(evidence)} 条）\n")
            for ev in evidence:
                md_lines.append(f"### {ev.get('evidence_id', '?')} ({ev.get('evidence_type', '?')})\n")
                md_lines.append(f"- **来源**: {ev.get('source_title', '?')}\n")
                md_lines.append(f"- **URL**: {ev.get('source_url', '?')}\n")
                md_lines.append(f"\n> {ev.get('quote', '')}\n")

        export_dir = Path(__file__).resolve().parent.parent / "exports"
        export_dir.mkdir(parents=True, exist_ok=True)
        path = export_dir / "policy_graph" / f"policy_{datetime.now():%Y%m%d_%H%M%S}.md"
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(md_lines))

        self.console.print(f"[green]✅ 已导出 Markdown: {path}[/green]")
        return True

    def _cmd_export_csv(self) -> bool:
        import csv

        export_dir = Path(__file__).resolve().parent.parent / "exports"
        export_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")

        # Also export the graph as a readable CSV with dimension summaries
        graph = self.memory.get_policy_graph()
        if graph:
            gpath = export_dir / "policy_graph" / f"knowledge_graph_{ts}.csv"
            with open(gpath, "w", encoding="utf-8", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(["维度", "序号", "概括(summary)", "支撑证据(evidence)", "证据ID"])
                for dim in ["background", "goal", "target_group", "implementer", "measures"]:
                    for i, item in enumerate(graph.get(dim, []), 1):
                        writer.writerow([
                            dim, i,
                            item.get("summary", ""),
                            " | ".join(item.get("evidence", [])),
                            ", ".join(item.get("evidence_ids", [])),
                        ])
            self.console.print(f"[green]✅ 知识图谱 CSV: {gpath}[/green]")

        # Evidence CSV
        evidence = self.memory.get_evidence()
        if evidence:
            ev_path = export_dir / "policy_graph" / f"evidence_{ts}.csv"
            with open(ev_path, "w", encoding="utf-8", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=[
                    "evidence_id", "source_title", "source_url", "publish_date",
                    "evidence_type", "quote", "confidence",
                ])
                writer.writeheader()
                for ev in evidence:
                    writer.writerow({k: ev.get(k, "") for k in writer.fieldnames})
            self.console.print(f"[green]✅ 证据 CSV: {ev_path}[/green]")

        # Timeline CSV
        timeline = self.memory.get_timeline()
        if timeline:
            tl_path = export_dir / "policy_graph" / f"timeline_{ts}.csv"
            with open(tl_path, "w", encoding="utf-8", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=["date", "event", "source"])
                writer.writeheader()
                for entry in timeline:
                    writer.writerow({k: entry.get(k, "") for k in writer.fieldnames})
            self.console.print(f"[green]✅ 时间线 CSV: {tl_path}[/green]")

        return True


    def _cmd_export_entities(self) -> bool:
        """Export affected entities (国家/企业/个人) — names only, no metadata."""
        from agent.entity_extraction import EntityExtractionAgent

        if not self.manager or not self.manager.llm:
            self.console.print("[red]需要 LLM 连接才能抽取实体。[/red]")
            return True

        self.console.print("[yellow]LLM抽取受影响实体（纯名称）...[/yellow]")
        agent = EntityExtractionAgent(self.memory, self.manager.llm)
        result = agent.extract_all()

        export_dir = Path(__file__).resolve().parent.parent / "exports" / "entities"
        export_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = export_dir / f"entities_{ts}.json"
        with open(path, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)

        entities = result.get("entities", {})
        self.console.print(f"[green]已导出: {path}[/green]")
        self.console.print(f"   国家: [{', '.join(entities.get('国家', []))}]")
        self.console.print(f"   企业: [{', '.join(entities.get('企业', []))}]")
        self.console.print(f"   个人: [{', '.join(entities.get('个人', []))}]")
        return True

    def _guess_enactment_time(self) -> str:
        """Guess enactment time from timeline or documents."""
        timeline = self.memory.get_timeline()
        if timeline:
            dates = [t.get("date", "")[:7] for t in timeline if t.get("date")]
            if dates:
                return min(dates)
        docs = self.memory.get_documents()
        for d in docs:
            if d.get("publish_date"):
                return d["publish_date"][:7]
        return "未知"



    # ---- Tree Discovery commands ------------------------------------------

    def _cmd_tree_discover(self) -> bool:
        """Run tree-based entity discovery."""
        if not self.manager or not self.manager.llm:
            self.console.print("[red]需要 LLM 连接。[/red]")
            return True
        if not self.policy_name:
            self.console.print("[red]请先设置政策关键词。[/red]")
            return True

        from agent.entity_extraction import EntityExtractionAgent
        from agent.tree_integration import TreeIntegration

        entity_agent = EntityExtractionAgent(self.memory, self.manager.llm)
        integration = TreeIntegration(self.memory, entity_agent, self.policy_name)

        self.console.print(f"[yellow]🌳 启动树状搜索: {self.policy_name}[/yellow]")
        try:
            result = self._run_async(
                integration.run_tree_discovery(
                    policy_name=self.policy_name, max_depth=4, max_steps=50, export=True
                )
            )
            stats = result.get("stats", {})
            sat = result.get("saturation", {})

            self.console.print(f"[green]✅ 树状搜索完成[/green]")
            self.console.print(f"  节点: {stats.get('total_nodes', 0)}")
            self.console.print(f"  轨迹: {stats.get('total_traces', 0)}")
            self.console.print(f"  独立实体: {stats.get('unique_entities', 0)}")
            self.console.print(f"  最大深度: {stats.get('max_depth_reached', 0)}")
        except Exception as e:
            self.console.print(f"[red]树状搜索失败: {e}[/red]")
        return True

    def _cmd_tree_status(self) -> bool:
        """Show tree discovery status."""
        from agent.tree_store import TreeStore
        ts = TreeStore()
        traces = ts.get_traces()
        nodes = ts.get_nodes()
        occ = ts.get_occurrences()
        sat = ts.get_saturation()

        self.console.print(Panel.fit(
            f"[cyan]节点数:[/cyan] {len(nodes)}\n"
            f"[cyan]轨迹数:[/cyan] {len(traces)}\n"
            f"[cyan]实体出现统计:[/cyan] {len(occ)} 个独立实体\n"
            f"[cyan]饱和度层数:[/cyan] {len(sat)} 层",
            title="🌳 树状搜索状态",
            border_style="cyan",
        ))


        return True

    def _cmd_tree_export(self) -> bool:
        """Export tree discovery results."""
        from agent.tree_store import TreeStore
        from datetime import datetime
        from pathlib import Path
        ts = TreeStore()

        export_dir = Path(__file__).resolve().parent.parent / "exports" / "tree_discovery"
        export_dir.mkdir(parents=True, exist_ok=True)
        ts_str = datetime.now().strftime("%Y%m%d_%H%M%S")

        result = {
            "nodes": ts.get_nodes(),
            "traces": ts.get_traces(),
            "occurrences": ts.get_occurrences(),
            "saturation": ts.get_saturation(),
            "exported_at": datetime.now().isoformat(),
        }

        path = export_dir / f"tree_{ts_str}.json"
        with open(path, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        self.console.print(f"[green]✅ 已导出: {path}[/green]")
        return True


    def _cmd_clear_cache(self) -> bool:
        self.console.print("[yellow]⚠️  确认清空所有缓存? (yes/no)[/yellow]")
        confirm = self.console.input("> ").strip().lower()
        if confirm in ("yes", "y"):
            self.memory.clear()
            self.console.print("[green]✅ 缓存已清空。[/green]")
        else:
            self.console.print("[dim]已取消。[/dim]")
        return True

    def _cmd_quit(self) -> bool:
        self.console.print("[dim]正在退出...[/dim]")
        return True

    def _print_banner(self) -> None:
        self.console.print()
        self.console.print(Panel.fit(
            "[bold cyan]Policy Knowledge Discovery Agent[/bold cyan]\n"
            "[dim]政策知识发现Agent — 从权威来源构建结构化政策知识[/dim]\n\n"
            f"[white]当前政策: {self.policy_name or '未设定'}[/white]\n"
            "[dim]输入 /help 查看命令列表 | /quit 退出[/dim]",
            border_style="cyan",
        ))
        self.console.print()
