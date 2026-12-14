"""Select weekly photography by P1 > P2 > P3 > P4, with a five-plus-one rotation."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

import httpx

from award_sources import AWARD_SOURCES
from common import DATA_DIR, INBOX_DIR, PUBLIC_DIR, WEEKLY_DIR, clean_summary, current_iso_week, make_client
from common import today_iso, utc_now_iso, write_bytes_atomic, write_json_atomic
from contracts import (
    CATEGORY_MVP_LESSONS, FIXED_GROUPS, ROTATION_BY_SLUG, ROTATION_POOL, AwardsSnapshot,
    FiveDimCritique, InboxSubmissionsFile, MISSING_VALUE, RotationMeta, SourceStatusEntry,
    WeeklyGroupSeries, WeeklyPicksIndex, WeeklyPicksIndexEntry, WeeklyPicksSnapshot,
    get_rotation_theme,
)
from source_quality import LOW_QUALITY, MIN_EDGE, cache_reviewed, check_evidence, require_bilingual, sha256

THEMES = {
    "landscape": "风光", "portrait": "人像", "still_life": "静物与商业", "street": "街头",
    "photojournalism": "新闻与纪实", "creative": "创意与观念", "architecture": "建筑与空间",
    "wildlife": "自然与生态", "sport": "体育与动感", "film": "胶片", "aerial": "航拍", "macro": "微距",
}


def load_json(path: Path, default=None):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else default


def build_index(snapshots: list[WeeklyPicksSnapshot], as_of: str, generated_at: str) -> WeeklyPicksIndex:
    entries = [
        WeeklyPicksIndexEntry(
            week_id=snap.week_id, file=f"{snap.week_id}.json", as_of=snap.as_of,
            slot6_slug=snap.rotation.active_slot6_slug, slot6_label_zh=snap.rotation.active_slot6_label_zh,
            completed_critiques=sum(g.critique_status == "completed" for g in snap.groups),
            total_groups=len(snap.groups),
        )
        for snap in sorted(snapshots, key=lambda w: w.week_id, reverse=True)
    ]
    return WeeklyPicksIndex(as_of=as_of, generated_at=generated_at, latest_week=entries[0].week_id, weeks=entries)


def award_photo(award, directory: str, index: int) -> dict:
    if not award.quality or max(award.width or 0, award.height or 0) < MIN_EDGE:
        raise ValueError("Award lacks a reviewed image")
    require_bilingual(award)
    source = AWARD_SOURCES[award.contest_key]
    if award.source_priority != source.priority or not source.accepts(award.source_url):
        raise ValueError("Award source or tier no longer matches the registry")
    check_evidence(source.priority, award.source_url, award.award_level)
    path = (PUBLIC_DIR / award.local_image.lstrip("/")).resolve()
    path.relative_to((PUBLIC_DIR / "cache" / "awards").resolve())
    content = path.read_bytes()
    if sha256(content) != award.quality.cache_sha256:
        raise ValueError("Award cache hash differs from the review")
    name = f"{award.id}-{award.quality.cache_sha256[:12]}.jpg"
    local = f"/cache/{directory}/{name}"
    write_bytes_atomic(PUBLIC_DIR / local.lstrip("/"), content)
    return dict(
        index=index, title=award.title_en, title_zh=award.title_zh, title_en=award.title_en, caption=award.summary_zh,
        summary_zh=award.summary_zh, summary_en=award.summary_en,
        original_url=award.source_url, local_image=local, width=award.width, height=award.height,
        photographer=award.photographer, award_id=award.id, source_priority=award.source_priority, quality=award.quality,
    )


def community_photo(client, row: dict, directory: str, index: int) -> dict:
    priority = row["source_priority"]
    if priority not in ("P3", "P4"):
        raise ValueError("Community input is only eligible in P3/P4")
    title_zh, title_en, summary_zh, summary_en = map(
        clean_summary, (row["title_zh"], row["title_en"], row["summary_zh"], row["summary_en"]),
    )
    if any(not text or LOW_QUALITY.search(text) for text in (title_zh, title_en, summary_zh, summary_en)):
        raise ValueError("Missing bilingual copy or rejected editorial content")
    check_evidence(priority, row["source_url"], row["evidence"], row.get("likes"))
    local, width, height, quality = cache_reviewed(
        client, row["cover_url"], row["source_url"], row["id"], directory, row["image_sha256"],
        priority, row["reviewed_as_of"], evidence_label=row["evidence"], likes=row.get("likes"),
    )
    return dict(
        index=index, title=title_en, title_zh=title_zh, title_en=title_en, caption=summary_zh,
        summary_zh=summary_zh, summary_en=summary_en,
        original_url=row["source_url"], local_image=local, width=width, height=height,
        photographer=row["photographer"], source_priority=priority, quality=quality,
    )


def select_photos(client, awards, community, slug, directory, preferred, limit):
    order = {ident: i for i, ident in enumerate(preferred)}
    candidates = sorted(
        (a for a in awards if a.category == THEMES[slug] and a.source_priority),
        key=lambda a: (a.source_priority, order.get(a.id, len(order)), -a.year, a.id),
    )
    photos = []
    seen = set()
    for award in candidates:
        if len(photos) >= limit:
            break
        try:
            photo = award_photo(award, directory, len(photos) + 1)
        except (OSError, ValueError) as exc:
            print(f"{award.id}: {type(exc).__name__}", file=sys.stderr)
            continue
        digest = award.quality.image_sha256
        if digest not in seen:
            seen.add(digest)
            photos.append(photo)
    matching_community = [row for row in community if row.get("group_slug") == slug]
    for row in sorted(matching_community, key=lambda r: (r.get("source_priority", "P5"), -(r.get("likes") or 0), r.get("id", ""))):
        if len(photos) >= limit:
            break
        if row.get("image_sha256") in seen:
            continue
        try:
            photos.append(community_photo(client, row, directory, len(photos) + 1))
            seen.add(row["image_sha256"])
        except (httpx.HTTPError, OSError, ValueError, KeyError) as exc:
            print(f"{slug} community candidate skipped: {type(exc).__name__}", file=sys.stderr)
    return photos


def build_group(slot, meta, photos, editorial, as_of, previous=None):
    slug, zh, en = meta["slug"], meta["label_zh"], meta["label_en"]
    exact = [p.get("award_id") for p in photos] == editorial.get("award_ids")
    copy = editorial if exact else {
        "title_zh": f"{zh}｜摄影精选", "title_en": f"{en}: curated photography",
        "summary_zh": f"从{zh}题材的作品中比较摄影师使用机位、光线和画面层次的方式。",
        "summary_en": f"Compare viewpoint, light and visual layers across this selection of {en.lower()} photographs.",
    }
    critique = copy.get("critique")
    saved_critique = (
        previous and previous.critique_status == "completed"
        and [p.quality.image_sha256 if p.quality else None for p in previous.photos]
        == [p["quality"].image_sha256 for p in photos]
    )
    group = WeeklyGroupSeries(
        slot=slot, is_rotating_slot=slot == 6, group_slug=slug, group_label_zh=zh, group_label_en=en,
        track="public_auto", series_id=f"{slug}-{photos[0]['quality'].image_sha256[:12]}",
        series_title=copy["title_en"], photographer="多位摄影师 · 见单图署名",
        platform="摄影学习站策展", summary=copy["summary_en"], title_en=copy["title_en"], title_zh=copy["title_zh"],
        summary_en=copy["summary_en"], summary_zh=copy["summary_zh"], photos=photos,
        source_priority=photos[0]["source_priority"], critique_status="completed" if critique else "pending_vision_api",
        critique_model="人工策展评析" if critique else MISSING_VALUE,
        critique_generated_at=copy["critique_generated_at"] if critique else MISSING_VALUE,
        critique_note="比较多位摄影师的作品。未披露的拍摄参数仅作为练习建议。" if critique else MISSING_VALUE,
        critique=critique or {name: MISSING_VALUE for name in FiveDimCritique.model_fields},
        related_lesson_ids=CATEGORY_MVP_LESSONS[slug], source="摄影学习站策展",
        source_url=photos[0]["original_url"], as_of=as_of,
    )
    if saved_critique and not critique:
        for field in ("critique", "critique_status", "critique_model", "critique_generated_at", "critique_note", "related_lesson_ids"):
            setattr(group, field, getattr(previous, field))
    require_bilingual(group)
    return group


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--week", type=str, help="Target ISO week (YYYY-Wxx); defaults to current ISO week")
    parser.add_argument("--sixth-theme", choices=list(ROTATION_BY_SLUG))
    parser.add_argument("--override-reason")
    parser.add_argument("--inbox", type=Path, default=INBOX_DIR / "weekly-submissions.json",
                        help="Existing inbox supplies the optional rotation override only")
    parser.add_argument("--community", type=Path, default=INBOX_DIR / "reviewed-weekly-images.json")
    parser.add_argument("--photos-per-group", type=int, choices=range(3, 10), default=4)
    args = parser.parse_args()

    week = args.week or current_iso_week()[2]
    try:
        year, week_num, weekday = week.split("-W")[0], week.split("-W")[-1], 1
        if week != f"{int(year):04d}-W{int(week_num):02d}":
            raise ValueError
        dt.date.fromisocalendar(int(year), int(week_num), weekday)
    except ValueError:
        parser.error("--week must be an existing ISO week in YYYY-Wxx format")
    as_of, generated_at = today_iso(), utc_now_iso()
    inbox_data = load_json(args.inbox)
    inbox = InboxSubmissionsFile.model_validate(inbox_data) if inbox_data else None
    current_inbox = inbox if inbox and inbox.week_id == week else None
    override = args.sixth_theme or (current_inbox.sixth_theme_override if current_inbox else None)
    rotation = RotationMeta(
        **get_rotation_theme(int(week_num), override),
        override_reason=args.override_reason or (current_inbox.override_reason if current_inbox else None),
        pool=ROTATION_POOL,
    )
    awards = AwardsSnapshot.model_validate(load_json(DATA_DIR / "awards.json")).items
    community = load_json(args.community, [])
    editorial = load_json(DATA_DIR / "sources" / "weekly.json", {}).get(week, {})
    existing = load_json(WEEKLY_DIR / f"{week}.json")
    previous_groups = {}
    if existing:
        previous_groups = {g.group_slug: g for g in WeeklyPicksSnapshot.model_validate(existing).groups}
    groups = []
    with make_client(timeout=15) as client:
        for slot, meta in enumerate([*FIXED_GROUPS, ROTATION_BY_SLUG[rotation.active_slot6_slug]], 1):
            slug = meta["slug"]
            copy = editorial.get(slug, {})
            photos = select_photos(client, awards, community, slug, f"weekly/{week}/{slug}",
                                   copy.get("award_ids", []), args.photos_per_group)
            if len(photos) < 3:
                print(f"{slug}: only {len(photos)} eligible images; existing week retained", file=sys.stderr)
                return 1
            groups.append(build_group(slot, meta, photos, copy, as_of, previous_groups.get(slug)))

    snapshot = WeeklyPicksSnapshot(
        week_id=week, iso_year=int(year), iso_week=int(week_num), as_of=as_of, generated_at=generated_at,
        copyright_notice="仅限个人私有学习与评析，图片版权归原权利人所有。",
        rotation=rotation, groups=groups, source_status=[
            SourceStatusEntry(source_key="reviewed_awards", source_name="经审核获奖作品及精选",
                              status="ok", fetched_count=sum(len(g.photos) for g in groups),
                              source_url=groups[0].source_url),
        ],
    )
    other_weeks = [
        WeeklyPicksSnapshot.model_validate(load_json(path))
        for path in WEEKLY_DIR.glob("20*-W*.json") if path.stem != week
    ]
    index = build_index([*other_weeks, snapshot], as_of, generated_at)
    write_json_atomic(WEEKLY_DIR / f"{week}.json", snapshot.model_dump())
    write_json_atomic(WEEKLY_DIR / "index.json", index.model_dump())
    print(f"{week}: {len(groups)} groups, {sum(len(g.photos) for g in groups)} reviewed photos.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
