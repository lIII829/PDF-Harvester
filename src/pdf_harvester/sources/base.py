from __future__ import annotations
from dataclasses import dataclass, field
from typing import Iterable, Optional
import httpx


@dataclass
class PaperResult:
    source: str
    title: str
    pdf_url: str
    landing_url: str = ""
    doi: str = ""
    year: Optional[int] = None
    authors: list[str] = field(default_factory=list)
    license: str = ""


class Source:
    """Base class for a PDF source. Each source is a plain HTTP client."""
    name: str = "base"

    def search(
        self, query: str, limit: int, client: httpx.Client
    ) -> Iterable[PaperResult]:
        raise NotImplementedError
