"""
Helpers the Streamlit GUI uses to drive the harvester without blocking
the UI thread. The orchestrator runs in a worker thread and log lines
stream back to the UI through a queue.
"""
from __future__ import annotations
import logging
import queue
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import yaml

from .orchestrator import Orchestrator
from .sources import build_sources
from .storage import LocalStorage, S3Storage


@dataclass
class RunConfig:
    niches: list[str]
    sources: list[str]
    per_niche: int
    local_dir: str | None
    bucket: str | None
    endpoint: str | None
    key_id: str | None
    app_key: str | None
    region: str | None
    core_api_key: str | None = None


def _make_storage(cfg: RunConfig):
    if cfg.local_dir:
        return LocalStorage(Path(cfg.local_dir))
    if not cfg.bucket:
        raise RuntimeError("Provide a local folder or an S3 bucket.")
    return S3Storage(
        bucket=cfg.bucket,
        endpoint_url=cfg.endpoint,
        key_id=cfg.key_id,
        app_key=cfg.app_key,
        region=cfg.region,
    )


class QueueLogHandler(logging.Handler):
    def __init__(self, q: "queue.Queue[str]"):
        super().__init__()
        self.q = q

    def emit(self, record: logging.LogRecord) -> None:
        try:
            self.q.put(self.format(record))
        except Exception:
            pass


def stream_run(
    cfg: RunConfig,
    log_queue: "queue.Queue[str]",
    done_event: threading.Event,
) -> threading.Thread:
    """Runs the harvest in a background thread, streaming log lines into log_queue."""

    def worker():
        root = logging.getLogger()
        for h in list(root.handlers):
            root.removeHandler(h)

        handler = QueueLogHandler(log_queue)
        handler.setFormatter(logging.Formatter("%(asctime)s  %(levelname)s  %(message)s", "%H:%M:%S"))
        root.addHandler(handler)
        root.setLevel(logging.INFO)

        try:
            import os
            if cfg.core_api_key:
                os.environ["CORE_API_KEY"] = cfg.core_api_key

            sources = build_sources(cfg.sources)
            if not sources:
                log_queue.put("ERROR  No valid sources selected.")
                return
            log_queue.put(f"INFO   Sources: {', '.join(s.name for s in sources)}")

            storage = _make_storage(cfg)

            orch = Orchestrator(
                sources=sources,
                storage=storage,
                per_niche=cfg.per_niche,
            )
            orch.run(cfg.niches)
            log_queue.put("INFO   Run complete.")
        except Exception as e:
            log_queue.put(f"ERROR  {type(e).__name__}: {e}")
        finally:
            done_event.set()

    t = threading.Thread(target=worker, daemon=True)
    t.start()
    return t


def load_config(path: Path) -> dict:
    if not path.exists():
        return {}
    with path.open() as f:
        return yaml.safe_load(f) or {}


def save_config(path: Path, niches: list[str], sources: list[str], per_niche: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as f:
        yaml.safe_dump(
            {"niches": niches, "sources": sources, "per_niche": per_niche},
            f,
            sort_keys=False,
        )


def list_manifest(storage) -> list[dict]:
    m = storage.get_manifest()
    rows = []
    for sha, meta in (m.get("sha256") or {}).items():
        rows.append({"sha256": sha[:12], **meta})
    return rows


def iter_logs(q: "queue.Queue[str]") -> Iterable[str]:
    while True:
        try:
            yield q.get_nowait()
        except queue.Empty:
            return
