from __future__ import annotations
import os
from typing import Iterable
import httpx
from .base import Source, PaperResult


class CORESource(Source):
    """CORE v3 API. Requires a free API key in CORE_API_KEY (core.ac.uk)."""
    name = "core"
    API = "https://api.core.ac.uk/v3/search/works"

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or os.environ.get("CORE_API_KEY", "")

    def search(self, query: str, limit: int, client: httpx.Client) -> Iterable[PaperResult]:
        if not self.api_key:
            return
        headers = {"Authorization": f"Bearer {self.api_key}"}
        body = {"q": query, "limit": min(limit, 100)}
        r = client.post(self.API, json=body, headers=headers, timeout=60)
        r.raise_for_status()
        for item in r.json().get("results", []):
            pdf_url = item.get("downloadUrl")
            if not pdf_url:
                continue
            links = item.get("links") or []
            yield PaperResult(
                source=self.name,
                title=(item.get("title") or "").strip(),
                pdf_url=pdf_url,
                landing_url=links[0].get("url", "") if links else "",
                doi=item.get("doi", "") or "",
                year=item.get("yearPublished"),
                authors=[a.get("name", "") for a in item.get("authors", []) or []],
                license="CORE / per item",
            )
