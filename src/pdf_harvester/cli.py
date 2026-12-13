from __future__ import annotations
import argparse
import logging
import sys
from pathlib import Path
import yaml

from .orchestrator import Orchestrator
from .sources import build_sources
from .storage import LocalStorage, S3Storage


def load_config(path: Path) -> dict:
    with path.open() as f:
        return yaml.safe_load(f)


def make_storage(args):
    if args.local_dir:
        return LocalStorage(Path(args.local_dir))
    if not args.bucket:
        raise SystemExit("Provide --bucket (R2/S3/B2) or --local-dir.")
    return S3Storage(
        bucket=args.bucket,
        endpoint_url=args.endpoint,
        key_id=args.key_id,
        app_key=args.app_key,
        region=args.region,
    )


def main(argv=None) -> int:
    p = argparse.ArgumentParser("pdf-harvester")
    p.add_argument("--config", default="config/niches.yaml")
    p.add_argument("--per-niche", type=int, default=None)
    p.add_argument("--only", nargs="*", help="Restrict to specific niches (substring match).")
    p.add_argument("--sources", nargs="*", help="Override sources from config.")
    p.add_argument("--local-dir", help="Store files locally instead of S3.")
    p.add_argument("--bucket")
    p.add_argument("--endpoint", help="S3 endpoint URL (R2/B2/MinIO).")
    p.add_argument("--key-id")
    p.add_argument("--app-key")
    p.add_argument("--region")
    p.add_argument("-v", "--verbose", action="store_true")
    args = p.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )

    cfg = load_config(Path(args.config))
    niches = cfg.get("niches", [])
    if args.only:
        wanted = [w.lower() for w in args.only]
        niches = [n for n in niches if any(w in n.lower() for w in wanted)]

    source_names = args.sources or cfg.get("sources", [])
    sources = build_sources(source_names)
    if not sources:
        raise SystemExit("No valid sources selected.")
    logging.info("sources: %s", ", ".join(s.name for s in sources))

    storage = make_storage(args)
    orch = Orchestrator(
        sources=sources,
        storage=storage,
        per_niche=args.per_niche or cfg.get("per_niche", 100),
    )
    orch.run(niches)
    return 0


if __name__ == "__main__":
    sys.exit(main())
