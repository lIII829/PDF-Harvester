from __future__ import annotations
import xml.etree.ElementTree as ET
from typing import Iterable
import httpx
from .base import Source, PaperResult


class ArxivSource(Source):
    name = "arxiv"
    API = "https://export.arxiv.org/api/query"
    NS = {"a": "http://www.w3.org/2005/Atom"}

    def search(self, query: str, limit: int, client: httpx.Client) -> Iterable[PaperResult]:
        params = {
            "search_query": f"all:{query}",
            "start": 0,
            "max_results": min(limit, 100),
            "sortBy": "relevance",
        }
        r = client.get(self.API, params=params, timeout=45)
        r.raise_for_status()
        root = ET.fromstring(r.text)
        for entry in root.findall("a:entry", self.NS):
            id_url = entry.findtext("a:id", default="", namespaces=self.NS)
            if not id_url:
                continue
            arxiv_id = id_url.rsplit("/", 1)[-1]
            published = entry.findtext("a:published", default="", namespaces=self.NS)
            year = int(published[:4]) if published[:4].isdigit() else None
            title = (entry.findtext("a:title", default="", namespaces=self.NS) or "").strip()
            authors = [
                a.findtext("a:name", default="", namespaces=self.NS)
                for a in entry.findall("a:author", self.NS)
            ]
            yield PaperResult(
                source=self.name,
                title=title,
                pdf_url=f"https://arxiv.org/pdf/{arxiv_id}.pdf",
                landing_url=id_url,
                year=year,
                authors=authors,
                license="arXiv",
            )
