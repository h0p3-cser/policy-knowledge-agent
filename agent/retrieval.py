"""
Retrieval Agent — searches authoritative government websites and fetches
policy documents. Uses LLM for semantic understanding when available.
"""

from __future__ import annotations
import re
import time
import asyncio
from typing import Optional
from datetime import datetime

import httpx
from bs4 import BeautifulSoup

from agent.models import Document, SEARCH_SOURCES, SEARCH_SUFFIXES
from agent.memory import MemoryStore


class RetrievalAgent:
    """Searches policy sources and downloads relevant documents."""

    def __init__(self, memory: MemoryStore, openai_client=None) -> None:
        self.memory = memory
        self.llm = openai_client  # optional LLM for semantic filtering
        self._session: Optional[httpx.AsyncClient] = None

    # ---- public API -------------------------------------------------------

    async def search(self, policy_name: str) -> list[Document]:
        """Execute full search pipeline for a policy name."""
        documents: list[Document] = []
        queries = [f"{policy_name} {suf}".strip() for suf in SEARCH_SUFFIXES]

        # For each source URL, attempt to search
        for source_url in SEARCH_SOURCES:
            for query in queries:
                if self.memory.has_url(f"{source_url}?q={query}"):
                    continue  # avoid re-search
                doc = await self._search_single(source_url, query, policy_name)
                if doc:
                    documents.append(doc)
                    self.memory.add_document(doc)
                await asyncio.sleep(1)  # be polite

        return documents

    async def fetch_url(self, url: str, policy_name: str = "") -> Optional[Document]:
        """Fetch a single URL and parse it into a Document."""
        if self.memory.has_url(url):
            return None
        doc = await self._fetch_and_parse(url, policy_name)
        if doc:
            self.memory.add_document(doc)
        return doc

    # ---- internal ---------------------------------------------------------

    async def _search_single(self, source_url: str, query: str, policy_name: str) -> Optional[Document]:
        """Search one source with one query. Returns a Document if relevant content found."""
        try:
            # Build a search-friendly URL
            search_url = self._build_search_url(source_url, query)
            return await self._fetch_and_parse(search_url, policy_name)
        except Exception:
            return None

    @staticmethod
    def _build_search_url(source: str, query: str) -> str:
        """Build a search URL by appending query params (best-effort)."""
        import urllib.parse
        # gov.cn search endpoint
        if "gov.cn" in source and "s?" not in source and "search" not in source:
            if "?" in source:
                return f"{source}&searchword={urllib.parse.quote(query)}"
            return f"{source}?searchword={urllib.parse.quote(query)}"
        return source

    async def _fetch_and_parse(self, url: str, policy_name: str) -> Optional[Document]:
        """Fetch a URL and extract text content."""
        if not self._session:
            self._session = httpx.AsyncClient(
                timeout=30.0,
                headers={
                    "User-Agent": (
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/120.0.0.0 Safari/537.36"
                    )
                },
            )

        try:
            resp = await self._session.get(url, follow_redirects=True)
            resp.raise_for_status()

            # Guess encoding
            resp.encoding = resp.encoding or "utf-8"
            html = resp.text

            return self._parse_html(html, url, policy_name)
        except Exception:
            return None

    @staticmethod
    def _parse_html(html: str, url: str, policy_name: str) -> Optional[Document]:
        """Parse HTML, extract title, text, date, authority."""
        soup = BeautifulSoup(html, "lxml")

        # Remove script, style, nav, footer noise
        for tag in soup(["script", "style", "nav", "footer", "header", "noscript"]):
            tag.decompose()

        # Title
        title = ""
        if soup.title:
            title = soup.title.get_text(strip=True)
            # remove common suffixes
            title = re.sub(r"_中国政府网|_国务院|_中华人民共和国.*$", "", title).strip()

        # Body text
        body = soup.body
        text = body.get_text(separator="\n", strip=True) if body else ""
        # collapse whitespace and keep reasonable length
        text = re.sub(r"\n{3,}", "\n\n", text)
        if len(text) > 20000:
            text = text[:20000]

        # Skip empty / irrelevant pages
        if len(text) < 100:
            return None

        # Attempt to find publish date
        pub_date = RetrievalAgent._extract_date(soup, text)

        # Attempt to find issuing authority
        authority = RetrievalAgent._extract_authority(soup, text)

        # Only return if likely relevant
        if not RetrievalAgent._is_likely_relevant(text, policy_name):
            return None

        from agent.models import Document as Doc
        return Doc(
            title=title,
            url=url,
            publish_date=pub_date,
            issuing_authority=authority,
            raw_text=text,
            crawled_at=datetime.now().isoformat(),
        )

    @staticmethod
    def _extract_date(soup: BeautifulSoup, text: str) -> Optional[str]:
        """Try to extract a publish date."""
        # Look for common date patterns in text
        patterns = [
            r"(\d{4})[年\-\/](\d{1,2})[月\-\/](\d{1,2})日?",
            r"发布日期[：:]\s*(\d{4}[年\-\/]\d{1,2}[月\-\/]\d{1,2})",
            r"(\d{4}-\d{2}-\d{2})",
        ]
        for pat in patterns:
            m = re.search(pat, text)
            if m:
                if len(m.groups()) == 3:
                    return f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
                return m.group(1)
        return None

    @staticmethod
    def _extract_authority(soup: BeautifulSoup, text: str) -> Optional[str]:
        """Try to extract issuing authority."""
        patterns = [
            r"发文机关[：:]\s*(.+?)(?:\n|$)",
            r"(国务院|工信部|财政部|教育部|科技部|国家发改委|发改委|中国人民银行|银保监会|证监会|外汇局|人社部|民政部|生态环境部|自然资源部|住建部|交通部|水利部|商务部|文旅部|卫健委|审计署)",
        ]
        for pat in patterns:
            m = re.search(pat, text)
            if m:
                return m.group(1).strip()
        return None

    @staticmethod
    def _is_likely_relevant(text: str, policy_name: str) -> bool:
        """Heuristic relevance check."""
        if not policy_name:
            return True
        # Check if policy name or its characters appear
        if policy_name in text:
            return True
        # For Chinese, check each char
        if all(ord(c) > 127 for c in policy_name):  # all CJK
            chars_in = sum(1 for c in policy_name if c in text)
            return chars_in >= len(policy_name) * 0.4  # at least 40% overlap
        return True

    async def close(self) -> None:
        if self._session:
            await self._session.aclose()
            self._session = None
