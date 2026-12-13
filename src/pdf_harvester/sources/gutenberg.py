from __future__ import annotations
from typing import Iterable
import httpx
from .base import Source, PaperResult


class GutenbergSource(Source):
    name = "gutenberg"
    API = "https://gutendex.com/books"

    def search(self, query: str, limit: int, client: httpx.Client) -> Iterable[PaperResult]:
        r = client.get(self.API, params={"search": query}, timeout=45)
        r.raise_for_status()
        for book in r.json().get("results", [])[:limit]:
            formats = book.get("formats", {})
            pdf_url = formats.get("application/pdf")
            if not pdf_url:
                continue
            authors = [a.get("name", "") for a in book.get("authors", [])]
            year = None
            for a in book.get("authors", []):
                d = a.get("death_year")
                if d:
                    year = d
            yield PaperResult(
                source=self.name,
                title=book.get("title", "").strip(),
                pdf_url=pdf_url,
                landing_url=f"https://www.gutenberg.org/ebooks/{book.get('id')}",
                year=year,
                authors=authors,
                license="Public domain (Project Gutenberg)",
            )
