from __future__ import annotations
import hashlib
from pathlib import Path
import httpx

PDF_MAGIC = b"%PDF-"
MAX_BYTES = 120 * 1024 * 1024


def _looks_like_pdf(data: bytes) -> bool:
    head = data[:1024].lstrip(b"\xef\xbb\xbf \r\n\t")
    return head.startswith(PDF_MAGIC)


def download_pdf(client: httpx.Client, url: str, dest: Path) -> tuple[bool, str]:
    """Download a URL to dest if it is a real PDF. Returns (ok, sha256_or_reason)."""
    try:
        with client.stream("GET", url, follow_redirects=True, timeout=60) as r:
            r.raise_for_status()
            buf = bytearray()
            for chunk in r.iter_bytes():
                buf.extend(chunk)
                if len(buf) > MAX_BYTES:
                    return False, "too_large"
            data = bytes(buf)
    except Exception as e:
        return False, f"http_error:{type(e).__name__}"

    if not _looks_like_pdf(data):
        return False, "not_pdf"

    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    return True, hashlib.sha256(data).hexdigest()
