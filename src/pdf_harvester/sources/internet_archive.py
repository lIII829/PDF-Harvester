from __future__ import annotations
from typing import Iterable
import httpx
from .base import Source, PaperResult


class InternetArchiveSource(Source):
    name = "internetarchive"
    SEARCH = "https://archive.org/advancedsearch.php"
    META = "https://archive.org/metadata/{id}"

    def search(self, query: str, limit: int, client: httpx.Client) -> Iterable[PaperResult]:
        params = [
            ("q", f"({query}) AND mediatype:texts AND format:PDF"),
            ("fl[]", "identifier"),
            ("fl[]", "title"),
            ("fl[]", "year"),
            ("fl[]", "licenseurl"),
            ("rows", min(limit, 50)),
            ("page", 1),
            ("output", "json"),
        ]
        r = client.get(self.SEARCH, params=params, timeout=45)
        r.raise_for_status()
        docs = r.json().get("response", {}).get("docs", [])
        for doc in docs:
            ident = doc.get("identifier")
            if not ident:
                continue
            try:
                m = client.get(self.META.format(id=ident), timeout=30).json()
            except Exception:
                continue
            for f in m.get("files", []):
                fname = f.get("name", "")
                if fname.lower().endswith(".pdf"):
                    yield PaperResult(
                        source=self.name,
                        title=(doc.get("title") or ident).strip() if isinstance(doc.get("title"), str) else ident,
                        pdf_url=f"https://archive.org/download/{ident}/{fname}",
                        landing_url=f"https://archive.org/details/{ident}",
                        year=doc.get("year"),
                        license=doc.get("licenseurl", "") or "",
                    )
                    break
