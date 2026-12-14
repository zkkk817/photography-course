"""Admission rules for publicly sourced photography."""
from __future__ import annotations

import hashlib
import io
import re
from urllib.parse import parse_qsl, urlsplit

from PIL import Image

from common import PUBLIC_DIR, _normalize_image_bytes, clean_summary, write_bytes_atomic
from contracts import ImageReview

MIN_EDGE = 1200
MIN_COMMUNITY_LIKES = 500
LOW_QUALITY = re.compile(
    r"自嘲|试镜|吐槽|试机|随手瞎拍|对焦失败|超级渣|带水印|"
    r"\b(?:lens test|test shots?|camera test|gear test|rant|with watermark)\b",
    re.I,
)
SECRET_QUERY = re.compile(r"token|secret|password|session|credential|api[-_]?key|signature|auth|^sig$", re.I)
COMMUNITY_PATHS = {
    "P3": {
        "500px.com": r"/(?:quests|contests)/[^/]+/(?:winners|results)(?:/.*)?",
        "tuchong.com": r"/(?:events|contest)/[^/]+/(?:winners|results)(?:/.*)?",
        "mipai.com": r"/(?:contest|events)/[^/]+/(?:winners|results)(?:/.*)?",
    },
    "P4": {
        "500px.com": r"/(?:editors|editors-choice)/.+",
        "tuchong.com": r"/(?:popular|featured)/.+",
        "1x.com": r"/photo/\d+(?:/.*)?",
    },
}
EVIDENCE_KIND = {
    "P1": "official_award",
    "P2": "official_award",
    "P3": "community_award",
    "P4": "community_popular",
}


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def public_url(value: str):
    url = urlsplit(value)
    if url.scheme not in {"https", "http"} or not url.hostname or url.username or url.password:
        raise ValueError("Expected a public HTTP(S) URL")
    if any(SECRET_QUERY.search(key) for key, _ in parse_qsl(url.query, keep_blank_values=True)):
        raise ValueError("Credential-like query parameter in public URL")
    return url


def require_bilingual(data) -> None:
    for field in ("title_zh", "title_en", "summary_zh", "summary_en"):
        value = getattr(data, field, None)
        if not value or value == "未获取" or value != clean_summary(value):
            raise ValueError(f"Missing or unclean bilingual field: {field}")
    for field in ("title_zh", "summary_zh"):
        if not re.search(r"[\u3400-\u9fff]", getattr(data, field)):
            raise ValueError(f"No Chinese text in {field}")
    for field in ("title_en", "summary_en"):
        if not re.search(r"[A-Za-z]", getattr(data, field)):
            raise ValueError(f"No English text in {field}")


def check_evidence(priority: str, url: str, rank: str, likes: int | None = None) -> None:
    parsed = public_url(url)
    if LOW_QUALITY.search(rank):
        raise ValueError("Test shoot, rant or watermarked image")
    if priority in COMMUNITY_PATHS:
        pattern = COMMUNITY_PATHS[priority].get(parsed.hostname.removeprefix("www."), "")
        if not pattern or not re.fullmatch(pattern, parsed.path):
            raise ValueError("Community evidence must link to a specific award or curated page")
        if priority == "P4" and (likes is None or likes < MIN_COMMUNITY_LIKES):
            raise ValueError(f"P4 requires at least {MIN_COMMUNITY_LIKES} documented likes")
    if priority != "P4" and not re.search(
        r"winner|award|prize|finalis[mt]|shortlist|classified|of the year|"
        r"photo contest,.+\b(?:singles|stories|long-term projects|open format)\b|"
        r"\b(?:first|second|third|honou?r|grand|newcomer|gold|silver|bronze|selection)\b|获奖|入选|入围",
        rank, re.I,
    ):
        raise ValueError("Missing documented award level")


def cache_reviewed(client, remote: str, evidence: str, stem: str, directory: str, image_sha: str,
                   priority: str, review_date: str, *, evidence_label: str,
                   likes: int | None = None) -> tuple[str, int, int, ImageReview]:
    public_url(remote)
    public_url(evidence)
    if re.fullmatch(r"[a-z0-9][a-z0-9-]{2,119}", stem) is None:
        raise ValueError("Invalid cache ID")
    # Only the exact bytes inspected by the editor can enter the gallery.
    response = client.get(remote, headers={"Referer": evidence})
    response.raise_for_status()
    raw = response.content
    if sha256(raw) != image_sha:
        raise ValueError("Source image changed or has no matching visual review")
    with Image.open(io.BytesIO(raw)) as im:
        orientation = im.getexif().get(274)
        width, height = im.size
        if orientation in (5, 6, 7, 8):
            width, height = height, width
    if max(width, height) < MIN_EDGE:
        raise ValueError(f"Source image is below {MIN_EDGE}px on the long edge")
    content, ext, _, _ = _normalize_image_bytes(raw)
    cache_sha = sha256(content)
    local = f"/cache/{directory}/{stem}-{cache_sha[:12]}{ext}"
    write_bytes_atomic(PUBLIC_DIR / local.lstrip("/"), content)
    return local, width, height, ImageReview(
        image_sha256=image_sha, cache_sha256=cache_sha, evidence_url=evidence,
        evidence_kind=EVIDENCE_KIND[priority], evidence_label=evidence_label, likes=likes, reviewed_as_of=review_date,
    )
