"""Publish reviewed external articles and courses with a local cover."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import httpx
from PIL import Image

from common import CACHE_DIR, DATA_DIR, clean_summary, cache_remote_image, make_client, today_iso, utc_now_iso, write_json_atomic
from contracts import ColumnItem, ColumnsSnapshot, SourceStatusEntry
from source_quality import public_url, require_bilingual


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=DATA_DIR / "sources" / "columns.json")
    parser.add_argument("--output", type=Path, default=DATA_DIR / "columns.json")
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    as_of = today_iso()
    items = []
    seen = set()
    with make_client(timeout=20) as client:
        for entry in manifest["entries"]:
            article, cover_url, ident = entry["original_url"], entry["cover_url"], entry["id"]
            try:
                public_url(article)
                public_url(cover_url)
                if article in seen:
                    raise ValueError("Duplicate article")
                item = ColumnItem(
                    **{**entry, "summary_en": clean_summary(entry["summary_en"])},
                    cover=f"/cache/columns/{ident}.jpg", source_url=article, as_of=as_of,
                )
                require_bilingual(item)
                cover, width, height = cache_remote_image(
                    client, cover_url, CACHE_DIR / "columns", item.id, "/cache/columns",
                    referer=article, return_source_size=True, versioned=True,
                )
                items.append(item.model_copy(update={"cover": cover, "width": width, "height": height}))
                seen.add(article)
            except (httpx.HTTPError, OSError, ValueError, Image.DecompressionBombError) as exc:
                print(f"{ident}: {type(exc).__name__}; existing snapshot retained", file=sys.stderr)
                return 1
    statuses = []
    for source in sorted({item.source for item in items}):
        subset = [item for item in items if item.source == source]
        statuses.append(SourceStatusEntry(
            source_key=subset[0].id, source_name=source, status="ok", fetched_count=len(subset),
            source_url=subset[0].original_url,
        ))
    statuses.extend(SourceStatusEntry(**entry) for entry in manifest.get("unavailable", []))
    snapshot = ColumnsSnapshot(
        as_of=as_of, generated_at=utc_now_iso(), items=items, source_status=statuses,
        copyright_notice="本站提供策展摘要和原文链接，封面预览仅供个人私有学习。",
    )
    write_json_atomic(args.output, snapshot.model_dump())
    print(f"{len(items)} bilingual external articles or courses")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
