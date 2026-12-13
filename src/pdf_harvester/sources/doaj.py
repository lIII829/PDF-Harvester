from __future__ import annotations
from typing import Iterable
from urllib.parse import quote
import httpx
from .base import Source, PaperResult


class DOAJSource(Source):
    name = "doaj"
    API = "https://doaj.org/api/search/articles/{q}"

    def search(self, query: str, limit: int, client: httpx.Client) -> Iterable[PaperResult]:
        url = self.API.format(q=quote(query, safe=""))
        r = client.get(url, params={"pageSize": min(limit, 100)}, timeout=45)
        r.raise_for_status()
        for item in r.json().get("results", []):
            bib = item.get("bibjson", {})
            pdf_url = ""
            for link in bib.get("link", []) or []:
                u = link.get("url", "") or ""
                if link.get("type") == "fulltext" and (
                    u.lower().endswith(".pdf") or "pdf" in u.lower()
                ):
                    pdf_url = u
                    break
            if not pdf_url:
                continue
            year = None
            y = bib.get("year")
            if isinstance(y, str) and y.isdigit():
                year = int(y)
            journal = bib.get("journal", {}) or {}
            license_list = journal.get("license") or []
            lic = license_list[0].get("type", "") if license_list else ""
            yield PaperResult(
                source=self.name,
                title=(bib.get("title") or "").strip(),
                pdf_url=pdf_url,
                landing_url=item.get("id", ""),
                doi=bib.get("doi", "") or "",
                year=year,
                authors=[a.get("name", "") for a in bib.get("author", []) or []],
                license=lic,
            )
