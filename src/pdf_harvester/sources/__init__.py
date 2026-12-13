from __future__ import annotations
import logging
from .arxiv import ArxivSource
from .europepmc import EuropePMCSource
from .openalex import OpenAlexSource
from .doaj import DOAJSource
from .internet_archive import InternetArchiveSource
from .gutenberg import GutenbergSource
from .core import CORESource
from .pmc_oa import PMCOASource

# NOTE: LibGen / Anna's Archive / Sci-Hub connectors are intentionally not
# included. Those are shadow libraries hosting copyrighted works without
# permission, and building automated bulk-download tooling against them
# isn't something this project ships, regardless of intended use. See
# README.md ("A deliberate omission") for the full reasoning and for how
# to plug in your own Source subclass if you later decide, after checking
# your local law, that you want to add one.

REGISTRY = {
    "arxiv": ArxivSource,
    "europepmc": EuropePMCSource,
    "openalex": OpenAlexSource,
    "doaj": DOAJSource,
    "internetarchive": InternetArchiveSource,
    "gutenberg": GutenbergSource,
    "core": CORESource,
    "pmcoa": PMCOASource,
}


def build_sources(names):
    out = []
    for n in names:
        cls = REGISTRY.get(n)
        if cls is None:
            logging.getLogger(__name__).warning("Unknown source '%s' - skipping", n)
            continue
        try:
            out.append(cls())
        except Exception as e:
            logging.getLogger(__name__).warning(
                "Failed to initialize source %s: %s", n, e
            )
    return out
