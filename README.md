# pdf-harvester

Harvest open-access PDFs by niche, deduplicate by content hash, and sync to
Cloudflare R2 (or any S3-compatible storage). Comes with a Streamlit GUI and
a free GitHub Actions cron for daily runs.

## Cloud storage: already provisioned

A Cloudflare R2 bucket named `pdf-harvester` has been created in your
Cloudflare account (id `9f6bf22c2740748b5bea7b4981e5535c`), region hint
`wnam` (Western North America). Endpoint:

```
https://9f6bf22c2740748b5bea7b4981e5535c.r2.cloudflarestorage.com
```

One manual step remains, and it has to be manual: generate an **R2 API
token** (Access Key ID + Secret Access Key) from the Cloudflare dashboard
under **R2 > Manage R2 API Tokens > Create API Token**, scoped to the
`pdf-harvester` bucket with Object Read & Write permission. That's a
separate, bucket-scoped secret from your main Cloudflare account credentials,
and it's the part no automation should generate or move on your behalf.
Once you have it, add these two repository secrets under **Settings ->
Secrets and variables -> Actions**:

- `R2_ACCESS_KEY_ID`
- `R2_SECRET_ACCESS_KEY`
- `CORE_API_KEY` (optional, free at core.ac.uk)

The GitHub Actions workflow already points at the bucket and endpoint above.

## A deliberate omission

An earlier draft of this plan included connectors for LibGen, Anna's Archive,
and Sci-Hub. Those are shadow libraries - they host copyrighted books and
papers without the rights holders' permission. This repo doesn't ship working
scrapers for them. That's not about who's likely to get caught; downloading
copyrighted material at scale from those sites is infringement regardless of
whether you resell anything. The `Source` interface below is intentionally
pluggable, so if you've checked your local law and still want one, wiring it
in yourself is a ~30 line subclass - see "Adding your own source."

## Sources (wired in, all legal open access)
- **arXiv** - physics/math/CS/etc. preprints, no key needed
- **Europe PMC** - biomedical/life sciences, open-access subset
- **OpenAlex** - cross-discipline scholarly index, no key needed
- **DOAJ** - Directory of Open Access Journals
- **Internet Archive** - public-domain and openly licensed texts
- **Project Gutenberg** (via Gutendex) - public-domain books
- **CORE** - needs a free API key from core.ac.uk (optional, off by default)
- **PMC OA subset** - slower, off by default

## Quick start (local)

```bash
pip install -e .
pdf-harvester --config config/niches.yaml --local-dir ./out --per-niche 5 -v
```

## GUI

```bash
pip install -e .
streamlit run app.py
```

Opens at http://localhost:8501 with four pages: run a harvest with a live
log, edit niches/sources, configure storage, and browse the downloaded
library index.

## Running against the R2 bucket

```bash
export AWS_ACCESS_KEY_ID=<your R2 access key id>
export AWS_SECRET_ACCESS_KEY=<your R2 secret access key>
pdf-harvester \
  --bucket pdf-harvester \
  --endpoint https://9f6bf22c2740748b5bea7b4981e5535c.r2.cloudflarestorage.com \
  --region auto
```

Files land under `{niche}/{source}/{sha[:2]}/{sha}.pdf`. A `_manifest.json`
in the bucket records every file with title, DOI, landing page, license, and
niche, so the index can be rebuilt without re-downloading.

## Running on a timer for free

`.github/workflows/harvest.yml` runs daily at 06:00 UTC once the two R2
secrets above are added. Trigger a run from the **Actions** tab, or let the
cron fire on its own - no server, no paid tier.

## Adding your own source

```python
from pdf_harvester.sources.base import Source, PaperResult

class MySource(Source):
    name = "mysource"
    def search(self, query, limit, client):
        # yield PaperResult(source=self.name, title=..., pdf_url=...)
        ...
```

Register it in `pdf_harvester/sources/__init__.py`'s `REGISTRY` dict, add its
name to `config/niches.yaml`, and it's picked up automatically by both the
CLI and the GUI.

## Notes

- Downloads are validated by magic bytes (`%PDF-`) before being stored, so
  HTML error pages and paywall redirects are rejected rather than saved as
  fake PDFs.
- Deduplication is by SHA-256 across the whole archive.
