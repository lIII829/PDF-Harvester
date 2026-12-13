from __future__ import annotations
from typing import Iterable
import httpx
from .base import Source, PaperResult


class EuropePMCSource(Source):
    name = "europepmc"
    API = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"

    def search(self, query: str, limit: int, client: httpx.Client) -> Iterable[PaperResult]:
        params = {
            "query": f"({query}) AND OPEN_ACCESS:Y AND HAS_PDF:Y",
            "format": "json",
            "pageSize": min(limit, 100),
            "resultType": "core",
        }
        r = client.get(self.API, params=params, timeout=45)
        r.raise_for_status()
        results = r.json().get("resultList", {}).get("result", [])
        for item in results:
            pmcid = item.get("pmcid")
            if not pmcid:
                continue
            yield PaperResult(
                source=self.name,
                title=item.get("title", "").strip(),
                pdf_url=(
                    f"https://www.ebi.ac.uk/europepmc/webservices/rest/"
                    f"{pmcid}/fullTextPDF"
                ),
                landing_url=f"https://europepmc.org/article/{item.get('source','')}/{item.get('id','')}",
                doi=item.get("doi", "") or "",
                year=int(item["pubYear"]) if str(item.get("pubYear", "")).isdigit() else None,
                authors=[
                    a.get("fullName", "")
                    for a in item.get("authorList", {}).get("author", [])
                ],
                license=item.get("license", "") or "",
            )
