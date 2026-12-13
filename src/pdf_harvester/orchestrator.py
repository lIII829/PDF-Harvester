from __future__ import annotations
import logging
import re
import tempfile
from pathlib import Path
import httpx
from .downloader import download_pdf
from .storage import Storage

log = logging.getLogger(__name__)
_slug_re = re.compile(r"[^a-z0-9]+")


def slugify(s: str) -> str:
    return _slug_re.sub("-", s.lower()).strip("-")[:80] or "niche"


class Orchestrator:
    def __init__(self, sources, storage: Storage, per_niche: int = 100):
        self.sources = sources
        self.storage = storage
        self.per_niche = per_niche
        self.manifest = storage.get_manifest()
        self.seen = self.manifest.setdefault("sha256", {})

    def run(self, niches: list[str]) -> None:
        headers = {"User-Agent": "pdf-harvester/0.1 (personal research tool)"}
        with httpx.Client(headers=headers, follow_redirects=True) as client:
            for niche in niches:
                log.info("=== %s ===", niche)
                try:
                    self._run_niche(client, niche)
                finally:
                    self.storage.save_manifest(self.manifest)

    def _run_niche(self, client: httpx.Client, niche: str) -> None:
        saved = 0
        per_source = max(3, self.per_niche // max(1, len(self.sources)))
        for src in self.sources:
            if saved >= self.per_niche:
                break
            log.info("  source=%s", src.name)
            try:
                results = list(src.search(niche, per_source, client))
            except Exception as e:
                log.warning("  search failed (%s): %s", src.name, e)
                continue
            for r in results:
                if saved >= self.per_niche:
                    break
                if not r.pdf_url:
                    continue
                ok, info = self._fetch_one(client, niche, r)
                if ok:
                    saved += 1
                    log.info("    [%d] %s", saved, r.title[:80])
                else:
                    log.debug("    skip %s: %s", info, r.pdf_url)
        log.info("  niche=%s saved=%d", niche, saved)

    def _fetch_one(self, client, niche, result) -> tuple[bool, str]:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td) / "candidate.pdf"
            ok, info = download_pdf(client, result.pdf_url, tmp)
            if not ok:
                return False, info
            sha = info
            if sha in self.seen:
                return False, "duplicate"
            key = f"{slugify(niche)}/{result.source}/{sha[:2]}/{sha}.pdf"
            try:
                uri = self.storage.put(tmp, key)
            except Exception as e:
                return False, f"upload_error:{e}"
            self.seen[sha] = {
                "key": key,
                "uri": uri,
                "source": result.source,
                "niche": niche,
                "title": result.title,
                "doi": result.doi,
                "landing": result.landing_url,
                "license": result.license,
            }
            return True, sha
