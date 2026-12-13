from __future__ import annotations
import xml.etree.ElementTree as ET
from typing import Iterable
import httpx
from .base import Source, PaperResult


class PMCOASource(Source):
    """PMC Open Access Subset via the OA Web Service."""
    name = "pmcoa"
    ESEARCH = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
    OA = "https://www.ncbi.nlm.nih.gov/pmc/utils/oa/oa.fcgi"

    def search(self, query: str, limit: int, client: httpx.Client) -> Iterable[PaperResult]:
        r = client.get(
            self.ESEARCH,
            params={
                "db": "pmc",
                "term": f"{query} AND open access[filter]",
                "retmax": min(limit, 50),
                "retmode": "json",
            },
            timeout=45,
        )
        r.raise_for_status()
        ids = r.json().get("esearchresult", {}).get("idlist", [])
        for pid in ids:
            pmcid = f"PMC{pid}"
            try:
                oa = client.get(self.OA, params={"id": pmcid}, timeout=30).text
                root = ET.fromstring(oa)
            except Exception:
                continue
            for link in root.iter("link"):
                if link.get("format") != "pdf":
                    continue
                href = link.get("href", "")
                if href.startswith("ftp://"):
                    href = href.replace(
                        "ftp://ftp.ncbi.nlm.nih.gov", "https://ftp.ncbi.nlm.nih.gov", 1
                    )
                yield PaperResult(
                    source=self.name,
                    title=pmcid,
                    pdf_url=href,
                    landing_url=f"https://www.ncbi.nlm.nih.gov/pmc/articles/{pmcid}/",
                    license="PMC OA subset",
                )
                break
