"""Shared HTTP, image caching, path, and formatting utilities for data pipeline."""
from __future__ import annotations

import datetime as dt
import hashlib
import io
import json
import re
import tempfile
from pathlib import Path
from typing import Optional
from urllib.parse import urljoin, urlparse

import httpx
from PIL import Image, ImageOps

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
WEEKLY_DIR = DATA_DIR / "weekly-picks"
INBOX_DIR = ROOT_DIR / "inbox"
PUBLIC_DIR = ROOT_DIR / "public"
CACHE_DIR = PUBLIC_DIR / "cache"
SCHEMAS_DIR = ROOT_DIR / "schemas"

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9,zh-CN;q=0.8",
}

WIKIMEDIA_HEADERS = {
    "User-Agent": "PhotographyCourseLearningBot/1.0 (personal non-commercial study; Python httpx)",
    "Accept-Language": "en-US,en;q=0.9",
}


def utc_now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def today_iso() -> str:
    return dt.date.today().isoformat()


def utc_now_iso() -> str:
    return utc_now().strftime("%Y-%m-%dT%H:%M:%SZ")


def current_iso_week(ref_date: Optional[dt.date] = None) -> tuple[int, int, str]:
    d = ref_date or dt.date.today()
    iso = d.isocalendar()
    return iso.year, iso.week, f"{iso.year}-W{iso.week:02d}"


def clean_text(raw: str) -> str:
    return re.sub(r"\s+", " ", (raw or "").replace("\xa0", " ")).strip()


RSS_TRAILER = re.compile(
    r"\s*(?:The post\s+.*?\bappeared first(?:\s+on)?\b|"
    r"(?:Read more|Continue reading|Originally published on)\b).*\Z",
    re.IGNORECASE,
)


def clean_summary(raw: str) -> str:
    return RSS_TRAILER.sub("", clean_text(raw)).rstrip(" …")


def slugify(text: str, max_len: int = 48) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "-", text.lower()).strip("-")
    if not s:
        s = hashlib.sha1(text.encode("utf-8")).hexdigest()[:10]
    return s[:max_len].strip("-")


def make_client(timeout: float = 15.0, headers: Optional[dict[str, str]] = None) -> httpx.Client:
    merged = dict(DEFAULT_HEADERS)
    if headers:
        merged.update(headers)
    return httpx.Client(timeout=timeout, follow_redirects=True, headers=merged)


def write_json_atomic(path: Path, payload: object) -> None:
    write_bytes_atomic(path, (json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode())


def write_bytes_atomic(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        tmp = Path(handle.name)
        try:
            handle.write(content)
            handle.close()
            tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)


def _normalize_image_bytes(raw_bytes: bytes, max_edge: int = 1600) -> tuple[bytes, str, int, int]:
    """Verify image integrity via Pillow, normalize to JPEG/WebP, cap huge dimensions."""
    with Image.open(io.BytesIO(raw_bytes)) as img:
        img.load()
        img = ImageOps.exif_transpose(img)
        w, h = img.size
        if w < 120 or h < 120:
            raise ValueError(f"Image too small ({w}x{h}), likely icon/tracker pixel.")
        # Resize very large images to keep local cache crisp and fast for desktop gallery
        if max(w, h) > max_edge:
            img.thumbnail((max_edge, max_edge), Image.Resampling.LANCZOS)
            w, h = img.size
        if img.mode not in ("RGB", "L"):
            img = img.convert("RGB")
        elif img.mode == "L":
            img = img.convert("RGB")
        buf = io.BytesIO()
        # Standardize to JPEG for universal browser + Astro compatibility
        img.save(buf, format="JPEG", quality=86, optimize=True)
        return buf.getvalue(), ".jpg", w, h


def cache_remote_image(
    client: httpx.Client,
    url: str,
    dest_dir: Path,
    stem: str,
    web_prefix: str,
    referer: Optional[str] = None,
    max_edge: int = 1600,
    return_source_size: bool = False,
    versioned: bool = False,
) -> tuple[str, int, int]:
    """Download, verify, and cache a remote image into public/cache/...

    Returns (web_path, width, height), where web_path starts with '/cache/...'.
    """
    dest_dir.mkdir(parents=True, exist_ok=True)
    headers = {}
    if referer:
        headers["Referer"] = referer
    resp = client.get(url, headers=headers)
    resp.raise_for_status()
    ct = resp.headers.get("content-type", "").lower()
    if "text/html" in ct:
        raise ValueError(f"Expected image bytes from {url}, got HTML ({ct}).")
    norm_bytes, ext, w, h = _normalize_image_bytes(resp.content, max_edge=max_edge)
    suffix = f"-{hashlib.sha256(norm_bytes).hexdigest()[:12]}" if versioned else ""
    out_file = dest_dir / f"{stem}{suffix}{ext}"
    write_bytes_atomic(out_file, norm_bytes)
    if return_source_size:
        with Image.open(io.BytesIO(resp.content)) as original:
            w, h = original.size
            if original.getexif().get(274) in (5, 6, 7, 8):
                w, h = h, w
    web_path = f"{web_prefix.rstrip('/')}/{out_file.name}"
    return web_path, w, h


def cache_local_image(
    src_path: Path,
    dest_dir: Path,
    stem: str,
    web_prefix: str,
    max_edge: int = 1600,
) -> tuple[str, int, int]:
    """Verify and copy a local inbox image into public/cache/..."""
    if not src_path.is_file():
        raise FileNotFoundError(f"Local image not found: {src_path}")
    dest_dir.mkdir(parents=True, exist_ok=True)
    raw = src_path.read_bytes()
    norm_bytes, ext, w, h = _normalize_image_bytes(raw, max_edge=max_edge)
    out_file = dest_dir / f"{stem}{ext}"
    out_file.write_bytes(norm_bytes)
    web_path = f"{web_prefix.rstrip('/')}/{out_file.name}"
    return web_path, w, h


def absolute_url(base: str, maybe_relative: str) -> str:
    return urljoin(base, (maybe_relative or "").strip())


def extract_domain(url: str) -> str:
    return urlparse(url).netloc.lower()
