"""Publish the reviewed, bilingual selection of official award entries."""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

from award_sources import AWARD_SOURCES
from common import DATA_DIR, PUBLIC_DIR, clean_summary, make_client, today_iso, utc_now_iso, write_json_atomic
from contracts import AwardItem, AwardsAvailableFilters, AwardsSnapshot, CATEGORY_MVP_LESSONS, MISSING_VALUE, SourceStatusEntry
from source_quality import LOW_QUALITY, MIN_EDGE, cache_reviewed, check_evidence, require_bilingual, sha256

MANIFEST = DATA_DIR / "sources" / "awards.json"


def reuse_reviewed_cache(previous, entry):
    if (not previous or not previous.quality or not previous.width or not previous.height
            or max(previous.width, previous.height) < MIN_EDGE
            or previous.cover_url != entry["cover_url"] or previous.source_url != entry["source_url"]
            or previous.quality.image_sha256 != entry["image_sha256"]):
        return None
    local = (PUBLIC_DIR / previous.local_image.lstrip("/")).resolve()
    if not local.is_relative_to((PUBLIC_DIR / "cache" / "awards").resolve()) or not local.is_file():
        return None
    if sha256(local.read_bytes()) != previous.quality.cache_sha256:
        return None
    quality = previous.quality.model_copy(update={
        "evidence_label": entry["award_level"], "reviewed_as_of": entry["reviewed_as_of"],
    })
    return previous.local_image, previous.width, previous.height, quality


def publish_item(client, entry, as_of, previous=None) -> AwardItem:
    source = AWARD_SOURCES[entry["contest_key"]]
    url = entry["source_url"]
    if not source.accepts(url):
        raise ValueError("Entry is outside the official award archive")
    text = {key: clean_summary(entry[key]) for key in ("title_zh", "title_en", "summary_zh", "summary_en")}
    if any(LOW_QUALITY.search(value) for value in text.values()):
        raise ValueError("Rejected by the editorial text filter")
    check_evidence(source.priority, url, entry["award_level"])
    local, width, height, review = reuse_reviewed_cache(previous, entry) or cache_reviewed(
        client, entry["cover_url"], url, entry["id"], "awards", entry["image_sha256"],
        source.priority, entry["reviewed_as_of"], evidence_label=entry["award_level"],
    )
    category = entry["category"]
    item = AwardItem(
        id=entry["id"], contest_key=entry["contest_key"], contest_name=source.name, contest_name_zh=source.name_zh,
        year=entry["year"], category=category, category_raw=entry.get("category_raw", entry["award_level"]),
        tags=[category, source.name_zh, str(entry["year"])], award_level=entry["award_level"],
        title=text["title_en"], photographer=entry["photographer"], country=entry.get("country", MISSING_VALUE),
        official_caption=text["summary_en"], **text, analysis_status="pending_vision_api",
        related_lesson_ids=CATEGORY_MVP_LESSONS.get(category, ["0-1", "2-1", "3-1"]),
        cover_url=entry["cover_url"], local_image=local, width=width, height=height,
        image_width=width, image_height=height, official_url=url, source=source.name, source_url=url,
        source_priority=source.priority, quality=review, as_of=as_of,
    )
    require_bilingual(item)
    return item


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=MANIFEST)
    parser.add_argument("--years", help="Explicit inclusive award-year range, e.g. 2022-2026")
    parser.add_argument("--output", type=Path, default=DATA_DIR / "awards.json")
    parser.add_argument("--refresh-images", action="store_true", help="Re-download and verify reviewed source bytes")
    args = parser.parse_args()
    given = re.fullmatch(r"(20\d{2})-(20\d{2})", args.years) if args.years else None
    if args.years and (not given or given[1] > given[2]):
        parser.error("--years must be an ascending YYYY-YYYY range")
    as_of = today_iso()
    start, end = map(int, given.groups()) if given else (2016, int(as_of[:4]))
    if end > int(as_of[:4]):
        parser.error("--years must not include future editions")
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    entries = [e for e in manifest["entries"] if start <= e["year"] <= end
               and e["year"] >= AWARD_SOURCES[e["contest_key"]].first_year]
    if len({entry["id"] for entry in entries}) != len(entries):
        parser.error("Duplicate candidate IDs")
    previous = {}
    if args.output.is_file() and not args.refresh_images:
        try:
            old = AwardsSnapshot.model_validate_json(args.output.read_text(encoding="utf-8"))
            previous = {item.id: item for item in old.items}
        except ValueError:
            print("Previous snapshot incompatible; rebuilding its cache.", file=sys.stderr)
    with make_client(timeout=25) as client, ThreadPoolExecutor(max_workers=8) as pool:
        futures = [pool.submit(publish_item, client, entry, as_of, previous.get(entry["id"])) for entry in entries]
        items = []
        failures = defaultdict(Counter)
        for entry, future in zip(entries, futures):
            try:
                items.append(future.result())
            except (httpx.HTTPError, OSError, ValueError) as exc:
                code = f"HTTP {exc.response.status_code}" if isinstance(exc, httpx.HTTPStatusError) else type(exc).__name__
                failures[entry["contest_key"]][code] += 1
                print(f'{entry["id"]}: {code}', file=sys.stderr)
    if not items or failures:
        print("Award refresh incomplete. Existing snapshot retained.", file=sys.stderr)
        return 1
    items.sort(key=lambda item: (item.source_priority, -item.year, item.contest_key, item.id))
    counts = Counter(i.contest_key for i in items)
    status = [
        SourceStatusEntry(
            source_key=key, source_name=source.name, source_url=source.archive,
            status="ok" if counts[key] else "unavailable", fetched_count=counts[key],
            note=manifest.get("unavailable", {}).get(key, "所选年份暂无已审核作品") if not counts[key] else "",
        )
        for key, source in AWARD_SOURCES.items()
    ]
    payload = AwardsSnapshot(
        as_of=as_of, generated_at=utc_now_iso(), source_status=status,
        copyright_notice="预览图仅限个人私有学习，作品及文字版权归原权利人所有。",
        available_filters=AwardsAvailableFilters(
            contests=sorted({i.contest_name for i in items}), categories=sorted({i.category for i in items}),
            years=sorted({i.year for i in items}, reverse=True),
        ),
        items=items,
    )
    write_json_atomic(args.output, payload.model_dump())
    print(f"{len(items)} works across {len(counts)} award groups: {dict(counts)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
