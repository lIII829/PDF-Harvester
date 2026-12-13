from __future__ import annotations
from typing import Iterable
import httpx
from .base import Source, PaperResult


class OpenAlexSource(Source):
    name = "openalex"
    API = "https://api.openalex.org/works"

    def __init__(self, mailto: str = "pdf-harvester@example.com"):
        self.mailto = mailto

    def search(self, query: str, limit: int, client: httpx.Client) -> Iterable[PaperResult]:
        params = {
            "search": query,
            "filter": "is_oa:true",
            "per-page": min(limit, 100),
            "mailto": self.mailto,
        }
        r = client.get(self.API, params=params, timeout=45)
        r.raise_for_status()
        for w in r.json().get("results", []):
            loc = w.get("best_oa_location") or {}
            pdf_url = loc.get("pdf_url")
            if not pdf_url:
                continue
            authors = [
                (a.get("author") or {}).get("display_name", "")
                for a in (w.get("authorships") or [])
            ]
            yield PaperResult(
                source=self.name,
                title=(w.get("title") or "").strip(),
                pdf_url=pdf_url,
                landing_url=loc.get("landing_page_url") or w.get("doi") or "",
                doi=(w.get("doi") or "").replace("https://doi.org/", ""),
                year=w.get("publication_year"),
                authors=authors,
                license=(loc.get("license") or ""),
            )
