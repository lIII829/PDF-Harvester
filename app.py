"""
pdf-harvester GUI
Run with:  streamlit run app.py
"""
from __future__ import annotations

import os
import queue
import threading
import time
from pathlib import Path

import streamlit as st
import pandas as pd

from pdf_harvester.gui_runner import (
    RunConfig,
    stream_run,
    load_config,
    save_config,
    list_manifest,
)
from pdf_harvester.storage import LocalStorage, S3Storage

st.set_page_config(page_title="PDF Harvester", page_icon="\U0001F4DA", layout="wide")

ROOT = Path(__file__).parent
CONFIG_PATH = ROOT / "config" / "niches.yaml"

ALL_SOURCES = [
    "arxiv", "europepmc", "openalex", "doaj",
    "internetarchive", "gutenberg", "core", "pmcoa",
]

if "log_queue" not in st.session_state:
    st.session_state.log_queue = queue.Queue()
if "done_event" not in st.session_state:
    st.session_state.done_event = threading.Event()
    st.session_state.done_event.set()
if "worker" not in st.session_state:
    st.session_state.worker = None
if "log_buffer" not in st.session_state:
    st.session_state.log_buffer = []

st.sidebar.title("PDF Harvester")
st.sidebar.caption("Open-access PDFs -> Cloudflare R2")

page = st.sidebar.radio(
    "Section",
    ["Harvest", "Niches & Sources", "Storage", "Library", "Help"],
)

running = not st.session_state.done_event.is_set()
st.sidebar.markdown("---")
if running:
    st.sidebar.warning("Harvest running...")
else:
    st.sidebar.success("Idle")


def drain_logs() -> None:
    while True:
        try:
            st.session_state.log_buffer.append(st.session_state.log_queue.get_nowait())
        except queue.Empty:
            break


def read_niches() -> list[str]:
    cfg = load_config(CONFIG_PATH)
    return cfg.get("niches", []) or [
        "ADHD interventions adults",
        "personal finance budgeting",
        "homeschooling curriculum design",
    ]


def read_sources() -> list[str]:
    cfg = load_config(CONFIG_PATH)
    return cfg.get("sources", ["arxiv", "openalex"])


def read_per_niche() -> int:
    cfg = load_config(CONFIG_PATH)
    return int(cfg.get("per_niche", 20))


if page == "Harvest":
    st.title("Run a Harvest")

    niches = read_niches()
    sources = read_sources()
    per_niche = read_per_niche()

    col1, col2, col3 = st.columns(3)
    col1.metric("Niches", len(niches))
    col2.metric("Sources", len(sources))
    col3.metric("PDFs per niche", per_niche)

    st.markdown("### Select niches to run now")
    selected_niches = st.multiselect(
        "Niches (blank = all)", options=niches, default=[],
        help="Leave empty to run every niche in config/niches.yaml.",
    )
    niches_to_run = selected_niches or niches

    only_these_sources = st.multiselect(
        "Restrict to specific sources (optional)", options=sources, default=[],
    )
    sources_to_run = only_these_sources or sources

    st.markdown("---")
    c1, c2 = st.columns([1, 1])
    start = c1.button("Start harvest", type="primary", disabled=running, use_container_width=True)
    stop_note = c2.empty()

    if running:
        stop_note.info("A run is already in progress - see the live log below.")

    if start and not running:
        cfg = RunConfig(
            niches=niches_to_run,
            sources=sources_to_run,
            per_niche=int(per_niche),
            local_dir=st.session_state.get("local_dir") or "./out",
            bucket=st.session_state.get("bucket"),
            endpoint=st.session_state.get("endpoint"),
            key_id=st.session_state.get("key_id"),
            app_key=st.session_state.get("app_key"),
            region=st.session_state.get("region"),
            core_api_key=st.session_state.get("core_api_key"),
        )
        if cfg.key_id:
            os.environ["AWS_ACCESS_KEY_ID"] = cfg.key_id
        if cfg.app_key:
            os.environ["AWS_SECRET_ACCESS_KEY"] = cfg.app_key

        st.session_state.log_buffer = []
        st.session_state.done_event = threading.Event()
        st.session_state.log_queue = queue.Queue()
        st.session_state.worker = stream_run(
            cfg, st.session_state.log_queue, st.session_state.done_event
        )
        st.rerun()

    st.markdown("### Live log")
    log_box = st.empty()

    drain_logs()
    if st.session_state.log_buffer:
        log_box.code("\n".join(st.session_state.log_buffer[-400:]), language="log")
    else:
        log_box.code("(waiting for output...)", language="log")

    if running:
        time.sleep(1.0)
        st.rerun()

elif page == "Niches & Sources":
    st.title("Edit Niches & Sources")

    niches_text = st.text_area(
        "One niche per line", value="\n".join(read_niches()), height=300,
    )
    current_sources = read_sources()

    st.markdown("**Sources** (all legal, open-access)")
    cols = st.columns(3)
    picked = []
    for i, s in enumerate(ALL_SOURCES):
        default = s in current_sources
        if cols[i % 3].checkbox(s, value=default, key=f"src_{s}"):
            picked.append(s)

    per_niche = st.number_input(
        "PDFs per niche", min_value=1, max_value=500, value=read_per_niche()
    )

    if st.button("Save config", type="primary"):
        niches = [n.strip() for n in niches_text.splitlines() if n.strip()]
        save_config(CONFIG_PATH, niches, picked, int(per_niche))
        st.success(f"Saved to {CONFIG_PATH.relative_to(ROOT)}")

    st.markdown("---")
    with st.expander("Raw YAML"):
        if CONFIG_PATH.exists():
            st.code(CONFIG_PATH.read_text(), language="yaml")

elif page == "Storage":
    st.title("Storage Settings")
    st.caption("Local disk, or any S3-compatible bucket (Cloudflare R2, Backblaze B2, AWS S3, MinIO).")

    mode = st.radio("Backend", ["Local folder", "S3-compatible bucket"], horizontal=True)

    if mode == "Local folder":
        st.session_state["local_dir"] = st.text_input(
            "Local folder", value=st.session_state.get("local_dir", "./out")
        )
        st.session_state["bucket"] = None
        st.info("Files are written under `{niche}/{source}/{sha[:2]}/{sha}.pdf`.")
    else:
        st.session_state["bucket"] = st.text_input("Bucket name", value=st.session_state.get("bucket", "pdf-harvester"))
        st.session_state["endpoint"] = st.text_input(
            "Endpoint URL",
            value=st.session_state.get("endpoint", "https://9f6bf22c2740748b5bea7b4981e5535c.r2.cloudflarestorage.com"),
            help="Cloudflare R2: https://<account_id>.r2.cloudflarestorage.com",
        )
        st.session_state["region"] = st.text_input("Region", value=st.session_state.get("region", "auto"))
        st.session_state["key_id"] = st.text_input("R2 Access Key ID", value=st.session_state.get("key_id", ""), type="password")
        st.session_state["app_key"] = st.text_input("R2 Secret Access Key", value=st.session_state.get("app_key", ""), type="password")
        st.session_state["local_dir"] = None

    st.markdown("---")
    st.session_state["core_api_key"] = st.text_input(
        "CORE API key (optional, free at core.ac.uk)",
        value=st.session_state.get("core_api_key", ""), type="password",
    )

    st.markdown("---")
    if st.button("Test connection"):
        try:
            if st.session_state.get("local_dir"):
                p = Path(st.session_state["local_dir"])
                p.mkdir(parents=True, exist_ok=True)
                (p / ".write_test").write_text("ok")
                (p / ".write_test").unlink()
                st.success(f"Local folder OK: {p.resolve()}")
            else:
                s = S3Storage(
                    bucket=st.session_state["bucket"],
                    endpoint_url=st.session_state.get("endpoint"),
                    key_id=st.session_state.get("key_id"),
                    app_key=st.session_state.get("app_key"),
                    region=st.session_state.get("region"),
                )
                s.s3.list_objects_v2(Bucket=s.bucket, MaxKeys=1)
                st.success(f"Bucket reachable: s3://{s.bucket}")
        except Exception as e:
            st.error(f"Connection failed: {type(e).__name__}: {e}")

elif page == "Library":
    st.title("Library Index")
    st.caption("Contents of `_manifest.json` in the current storage backend.")

    try:
        if st.session_state.get("local_dir"):
            storage = LocalStorage(Path(st.session_state["local_dir"]))
        else:
            storage = S3Storage(
                bucket=st.session_state.get("bucket", ""),
                endpoint_url=st.session_state.get("endpoint"),
                key_id=st.session_state.get("key_id"),
                app_key=st.session_state.get("app_key"),
                region=st.session_state.get("region"),
            )
        rows = list_manifest(storage)
    except Exception as e:
        st.error(f"Could not read manifest: {e}")
        rows = []

    if not rows:
        st.info("No files indexed yet. Run a harvest first.")
    else:
        df = pd.DataFrame(rows)
        c1, c2, c3 = st.columns(3)
        c1.metric("Files", len(df))
        c2.metric("Sources", df["source"].nunique() if "source" in df else 0)
        c3.metric("Niches", df["niche"].nunique() if "niche" in df else 0)

        f1, f2 = st.columns(2)
        src_filter = f1.multiselect("Filter by source", sorted(df["source"].dropna().unique()) if "source" in df else [])
        niche_filter = f2.multiselect("Filter by niche", sorted(df["niche"].dropna().unique()) if "niche" in df else [])
        view = df
        if src_filter:
            view = view[view["source"].isin(src_filter)]
        if niche_filter:
            view = view[view["niche"].isin(niche_filter)]

        st.dataframe(view, use_container_width=True, height=520)
        st.download_button(
            "Download index as CSV",
            data=view.to_csv(index=False).encode("utf-8"),
            file_name="pdf-harvester-index.csv",
            mime="text/csv",
        )

else:
    st.title("Help")
    st.markdown(
        """
### What this does
Searches every selected source for each niche, downloads PDFs that pass
magic-byte validation, deduplicates by SHA-256, and stores them under
`{niche}/{source}/{sha[:2]}/{sha}.pdf`.

### Running locally
```bash
pip install -e .
streamlit run app.py
```

### Sources
All wired-in sources are legal open access: arXiv, Europe PMC, OpenAlex, DOAJ,
Internet Archive, Project Gutenberg, CORE (needs a free key), PMC OA subset.
Shadow libraries (LibGen, Anna's Archive, Sci-Hub) are deliberately not
included - see the README section "A deliberate omission."

### Storage
The `pdf-harvester` Cloudflare R2 bucket is already created. Any other
S3-compatible bucket works too: Backblaze B2, AWS S3, or MinIO. Local folder
mode just writes to disk.
"""
    )

st.sidebar.markdown("---")
st.sidebar.caption(f"Config: {CONFIG_PATH.relative_to(ROOT)}")
