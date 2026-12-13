"""Fetch weekly curated photography series (5 fixed + 1 rotating slot) & cache images locally.

Dual-track pipeline (TRIT-30 / TRIT-74 locked baseline):
- Track 1 (Priority): Consumes `status == "ready"` entries from `inbox/weekly-submissions.json`
  (Xiaohongshu / Douyin / manual local photo series).
- Track 2 (Auto-fill): Automatically fills any remaining groups from public curated sources:
  1) World Press Photo 2026 collection (photojournalism priority)
  2) Editorial photo-essay RSS feeds (Feature Shoot, This Is Colossal, IGNANT, Fubiz)
  3) Tuchong Public Tag Weekly API (Chinese photography community multi-image series)
  4) Wikimedia Commons API (guaranteed thematic public curated fallback for all 5+7 themes)

Slot 6 rotation:
- Automatically computed via `iso_week % 7` across the 7 locked themes:
  0: creative, 1: architecture, 2: wildlife, 3: sport, 4: film, 5: aerial, 6: macro
- Supports manual override via CLI `--sixth-theme <slug>` or `inbox/weekly-submissions.json`.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Optional
from urllib.parse import quote

from lxml import etree, html

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import (
    CACHE_DIR,
    INBOX_DIR,
    ROOT_DIR,
    WEEKLY_DIR,
    WIKIMEDIA_HEADERS,
    absolute_url,
    cache_local_image,
    cache_remote_image,
    clean_text,
    current_iso_week,
    make_client,
    today_iso,
    utc_now_iso,
    write_json_atomic,
)
from contracts import (
    CATEGORY_MVP_LESSONS,
    FIXED_GROUPS,
    FiveDimCritique,
    InboxSubmissionsFile,
    MISSING_VALUE,
    ROTATION_BY_SLUG,
    ROTATION_POOL,
    RotationMeta,
    RotationPoolEntry,
    SeriesPhoto,
    SourceStatusEntry,
    WEEK_ID_RE,
    WeeklyGroupSeries,
    WeeklyPicksIndex,
    WeeklyPicksIndexEntry,
    WeeklyPicksSnapshot,
    get_rotation_theme,
)

FEATURESHOOT_RSS = "https://www.featureshoot.com/feed/"
COLOSSAL_RSS = "https://www.thisiscolossal.com/category/photography/feed/"
IGNANT_RSS = "https://www.ignant.com/category/photography/feed/"
FUBIZ_RSS = "https://www.fubiz.net/en/category/photography/feed/"
WPP_INDEX_URL = "https://www.worldpressphoto.org/collection/photo-contest"
WIKIMEDIA_API_URL = "https://commons.wikimedia.org/w/api.php"

# Thematic keywords for matching curated RSS photo essays
ESSAY_KEYWORDS: dict[str, list[str]] = {
    "landscape": ["landscape", "northern lights", "aurora", "mountain", "desert", "ocean", "glacier", "forest", "wilderness"],
    "portrait": ["portrait", "portraits", "body", "bodies", "faces", "people", "human", "identity"],
    "still_life": ["still life", "still-life", "object", "botanical", "ceramic", "tabletop", "floral", "flowers", "food"],
    "street": ["street", "urban", "subway", "city", "commuter", "sidewalk", "tokyo", "new york", "paris", "metro"],
    "photojournalism": ["documentary", "inequality", "journalism", "protest", "water", "war", "migration", "community"],
    "creative": ["surreal", "conceptual", "abstract", "minimal", "fine art", "experimental", "double exposure", "dream"],
    "architecture": ["architecture", "building", "brutalist", "interior", "bridge", "geometric", "facade", "house", "concrete"],
    "wildlife": ["wildlife", "bird", "animal", "marine", "insect", "mammal", "nature"],
    "sport": ["sport", "skate", "surf", "dance", "motion", "athlete", "running"],
    "film": ["film", "analog", "35mm", "medium format", "polaroid", "darkroom"],
    "aerial": ["aerial", "drone", "bird's eye", "top-down", "from above"],
    "macro": ["macro", "micro", "close-up", "snowflake", "pollen", "insect"],
}

# Tuchong Chinese public tag names
TUCHONG_TAGS: dict[str, list[str]] = {
    "landscape": ["风光"],
    "portrait": ["人像"],
    "still_life": ["静物"],
    "street": ["街头", "人文"],
    "photojournalism": ["纪实"],
    "creative": ["创意", "极简"],
    "architecture": ["建筑", "城市"],
    "wildlife": ["生态", "自然"],
    "sport": ["运动"],
    "film": ["胶片"],
    "aerial": ["航拍"],
    "macro": ["微距"],
}

# Wikimedia Commons concise search queries for guaranteed thematic fallback (zero 429 with proper UA)
WIKIMEDIA_QUERIES: dict[str, str] = {
    "landscape": "filetype:bitmap mountain landscape",
    "portrait": "filetype:bitmap portrait photography",
    "still_life": "filetype:bitmap still life",
    "street": "filetype:bitmap street photography",
    "photojournalism": "filetype:bitmap documentary photography",
    "creative": "filetype:bitmap abstract fine art",
    "architecture": "filetype:bitmap architecture facade",
    "wildlife": "filetype:bitmap wildlife bird",
    "sport": "filetype:bitmap sports action",
    "film": "filetype:bitmap analog film",
    "aerial": "filetype:bitmap aerial landscape",
    "macro": "filetype:bitmap macro insect",
}

DEFAULT_CRITIQUE_NOTE = (
    "未配置多模态视觉大模型 API Key（VISION_API_KEY / OPENAI_API_KEY / OPENROUTER_API_KEY / DASHSCOPE_API_KEY），"
    "当前快照仅保留真实采集组图与元数据，五维评析显式标记「未获取」而不造假。配置 Key 后运行 scripts/analyze_series.py 即可补全。"
)


def _pending_critique() -> FiveDimCritique:
    return FiveDimCritique(
        narrative_and_theme=MISSING_VALUE,
        camera_and_composition=MISSING_VALUE,
        lighting_and_tone=MISSING_VALUE,
        exposure_and_prep_logic=MISSING_VALUE,
        post_and_takeaway=MISSING_VALUE,
        actionable_tip_for_beginner=MISSING_VALUE,
    )


def _parse_week_id(week_id: str) -> tuple[int, int]:
    if not WEEK_ID_RE.match(week_id):
        raise ValueError(f"Invalid --week '{week_id}', expected YYYY-Wxx (e.g. 2026-W50).")
    yr_s, wk_s = week_id.split("-W")
    return int(yr_s), int(wk_s)


def _load_inbox(inbox_path: Path) -> Optional[InboxSubmissionsFile]:
    if not inbox_path.is_file():
        return None
    raw = json.loads(inbox_path.read_text(encoding="utf-8"))
    return InboxSubmissionsFile.model_validate(raw)


def _fetch_rss_essays(client, feed_url: str, platform_name: str) -> tuple[list[dict[str, Any]], SourceStatusEntry]:
    essays: list[dict[str, Any]] = []
    try:
        r = client.get(feed_url)
        r.raise_for_status()
        root = etree.fromstring(r.content)
        for it in root.xpath("//item"):
            title = clean_text(it.findtext("title") or "")
            link = clean_text(it.findtext("link") or "")
            creator = ""
            content_html = ""
            desc_html = it.findtext("description") or ""
            for child in it:
                tag = child.tag.lower()
                if tag.endswith("creator") and child.text:
                    creator = clean_text(child.text)
                elif tag.endswith("encoded") and child.text:
                    content_html += child.text
            cats = [clean_text(c.text or "") for c in it.findall("category") if c.text]
            html_blob = content_html or desc_html
            summary = clean_text(re.sub(r"<[^>]+>", " ", desc_html))[:260] or MISSING_VALUE

            raw_imgs = re.findall(r'https?://[^\s"\'<>]+\.(?:jpg|jpeg|png|webp)', html_blob, re.I)
            clean_imgs: list[str] = []
            for u in raw_imgs:
                ul = u.lower()
                if any(bad in ul for bad in ["avatar", "logo", "icon", "gravatar", "150x150", "100x100", "300x", "sponsor", "banner"]):
                    continue
                if u not in clean_imgs:
                    clean_imgs.append(u)

            if title and link and len(clean_imgs) >= 3:
                essays.append(
                    {
                        "platform": platform_name,
                        "source": platform_name,
                        "title": title,
                        "source_url": link,
                        "photographer": creator or MISSING_VALUE,
                        "summary": summary,
                        "categories_text": " ".join(cats + [title, summary]).lower(),
                        "images": clean_imgs,
                    }
                )
        return essays, SourceStatusEntry(
            source_key=re.sub(r"[^a-z0-9]+", "_", platform_name.lower()).strip("_"),
            source_name=f"{platform_name} RSS",
            status="ok" if essays else "partial",
            fetched_count=len(essays),
            source_url=feed_url,
            note=f"解析到 {len(essays)} 篇多图摄影专题",
        )
    except Exception as e:
        return [], SourceStatusEntry(
            source_key=re.sub(r"[^a-z0-9]+", "_", platform_name.lower()).strip("_"),
            source_name=f"{platform_name} RSS",
            status="unavailable",
            fetched_count=0,
            source_url=feed_url,
            note=f"抓取失败：{type(e).__name__}: {str(e)[:100]}",
        )


def _fetch_wpp_story_series(client) -> Optional[dict[str, Any]]:
    try:
        r = client.get(WPP_INDEX_URL)
        r.raise_for_status()
        doc = html.fromstring(r.text)
        hrefs = doc.xpath("//a[contains(@href, '/collection/photo-contest/2026/')]/@href")
        unique = list(dict.fromkeys(absolute_url(WPP_INDEX_URL, h) for h in hrefs if re.search(r"/2026/[^/]+/1/?$", h)))

        multi_imgs: list[tuple[str, str, str]] = []
        photographers: list[str] = []
        for url in unique[:8]:
            if len(multi_imgs) >= 4:
                break
            try:
                dr = client.get(url)
                dr.raise_for_status()
                ddoc = html.fromstring(dr.text)
                imgs = [absolute_url(url, s) for s in ddoc.xpath("//img/@src") if "/getmedia/" in s]
                if not imgs:
                    continue
                t = clean_text(" ".join(ddoc.xpath("//h1//text()"))) or "WPP 2026 Winner"
                p = clean_text(" ".join(ddoc.xpath("//*[contains(@class,'photographer-name')]//text()"))) or MISSING_VALUE
                c = clean_text(" ".join(ddoc.xpath("//h2[contains(@class,'split-text__title')]//text()"))) or MISSING_VALUE
                multi_imgs.append((imgs[0], t, c))
                if p != MISSING_VALUE and p not in photographers:
                    photographers.append(p)
            except Exception:
                continue
        if len(multi_imgs) >= 3:
            return {
                "platform": "World Press Photo",
                "source": "World Press Photo",
                "title": "World Press Photo 2026 新闻纪实获奖组图选辑",
                "source_url": WPP_INDEX_URL,
                "photographer": " / ".join(photographers) if photographers else MISSING_VALUE,
                "summary": "精选自 World Press Photo 2026 官方获奖作品集的新闻纪实组图样本。",
                "rich_images": multi_imgs,
            }
    except Exception as e:
        print(f"[fetch_weekly] WPP story error: {e}", file=sys.stderr)
    return None


def _fetch_tuchong_series(client, group_slug: str, label_zh: str) -> Optional[dict[str, Any]]:
    tags = TUCHONG_TAGS.get(group_slug, [])
    for tag in tags:
        api_url = f"https://tuchong.com/rest/tags/{quote(tag)}/posts?page=1&count=8&order=weekly"
        try:
            r = client.get(api_url)
            r.raise_for_status()
            data = r.json()
            posts = data.get("postList") or []
            for post in posts:
                imgs = post.get("images") or []
                if len(imgs) < 3:
                    continue
                rich_images: list[tuple[str, str, str]] = []
                for im in imgs[:6]:
                    uid = im.get("user_id") or post.get("author_id")
                    iid = im.get("img_id_str") or im.get("img_id")
                    if not uid or not iid:
                        continue
                    img_url = f"https://photo.tuchong.com/{uid}/f/{iid}.jpg"
                    im_title = clean_text(str(im.get("title") or "")) or f"{post.get('title') or label_zh} #{len(rich_images) + 1}"
                    im_cap = clean_text(str(im.get("excerpt") or "")) or MISSING_VALUE
                    rich_images.append((img_url, im_title[:100], im_cap[:200]))
                if len(rich_images) >= 3:
                    title = clean_text(str(post.get("title") or "")) or f"图虫本周 {label_zh} 精选组图"
                    post_url = clean_text(str(post.get("url") or "")) or f"https://tuchong.com/tags/{quote(tag)}/"
                    excerpt = clean_text(str(post.get("excerpt") or ""))[:240] or f"采集自图虫公开标签「{tag}」本周精选组图。"
                    author_id = str(post.get("author_id") or "")
                    photographer = f"图虫摄影师 (ID:{author_id})" if author_id else MISSING_VALUE
                    return {
                        "platform": "图虫摄影社区",
                        "source": "图虫公开标签周榜",
                        "title": title,
                        "source_url": post_url,
                        "photographer": photographer,
                        "summary": excerpt,
                        "rich_images": rich_images,
                    }
        except Exception as e:
            print(f"[fetch_weekly] Tuchong tag '{tag}' error: {e}", file=sys.stderr)
    return None


def _fetch_wikimedia_series(group_slug: str, label_zh: str, label_en: str, count: int = 5) -> Optional[dict[str, Any]]:
    query = WIKIMEDIA_QUERIES.get(group_slug, f"filetype:bitmap {label_en} photography")
    try:
        with make_client(timeout=15.0, headers=WIKIMEDIA_HEADERS) as wc:
            r = wc.get(
                WIKIMEDIA_API_URL,
                params={
                    "action": "query",
                    "format": "json",
                    "generator": "search",
                    "gsrsearch": query,
                    "gsrnamespace": 6,
                    "gsrlimit": count + 6,
                    "prop": "imageinfo",
                    "iiprop": "url|extmetadata|size",
                    "iiurlwidth": 1200,
                },
            )
            r.raise_for_status()
            pages = list((r.json().get("query") or {}).get("pages", {}).values())
            rich_images: list[tuple[str, str, str]] = []
            artists: list[str] = []
            for p in pages:
                if len(rich_images) >= count + 2:
                    break
                ii_list = p.get("imageinfo") or []
                if not ii_list:
                    continue
                ii = ii_list[0]
                thumb = ii.get("thumburl") or ii.get("url") or ""
                if not thumb or not re.search(r"\.(?:jpg|jpeg|png|webp)$", thumb.split("?")[0], re.I):
                    continue
                meta = ii.get("extmetadata") or {}
                raw_artist = (meta.get("Artist") or {}).get("value") or ""
                artist = clean_text(re.sub(r"<[^>]+>", " ", raw_artist))[:60] or MISSING_VALUE
                raw_desc = (meta.get("ImageDescription") or {}).get("value") or ""
                desc = clean_text(re.sub(r"<[^>]+>", " ", raw_desc))[:200] or MISSING_VALUE
                title = clean_text(str(p.get("title") or "").replace("File:", "").rsplit(".", 1)[0])[:90]
                if not title:
                    title = f"{label_en} Frame #{len(rich_images) + 1}"
                rich_images.append((thumb, title, desc))
                if artist != MISSING_VALUE and artist not in artists:
                    artists.append(artist)

            if len(rich_images) >= 3:
                return {
                    "platform": "Wikimedia Commons",
                    "source": "Wikimedia Commons API",
                    "title": f"Wikimedia Commons 公开精选 · {label_zh}（{label_en}）组图",
                    "source_url": f"https://commons.wikimedia.org/w/index.php?search={quote(query)}",
                    "photographer": " / ".join(artists[:3]) if artists else MISSING_VALUE,
                    "summary": f"自动采集自 Wikimedia Commons 公开视觉图库的 {label_zh} 题材开源许可作品选辑。",
                    "rich_images": rich_images,
                    "use_wikimedia_headers": True,
                }
    except Exception as e:
        print(f"[fetch_weekly] Wikimedia error for {group_slug}: {e}", file=sys.stderr)
    return None


def _build_group_from_inbox(
    slot: int,
    is_rotating: bool,
    group_meta: dict[str, str],
    sub,
    week_id: str,
    as_of: str,
) -> WeeklyGroupSeries:
    slug = group_meta["slug"]
    dest_dir = CACHE_DIR / "weekly" / week_id / slug
    web_prefix = f"/cache/weekly/{week_id}/{slug}"
    photos: list[SeriesPhoto] = []

    for idx, rel_img in enumerate(sub.local_images[:9], start=1):
        src_path = (ROOT_DIR / rel_img).resolve()
        local_web, w, h = cache_local_image(src_path, dest_dir, f"{idx:02d}", web_prefix)
        photos.append(
            SeriesPhoto(
                index=idx,
                title=f"{sub.series_title} #{idx:02d}",
                caption=sub.notes.strip() if (idx == 1 and sub.notes.strip()) else MISSING_VALUE,
                original_url=rel_img.replace("\\", "/"),
                local_image=local_web,
                width=w,
                height=h,
                exif=MISSING_VALUE,
            )
        )

    return WeeklyGroupSeries(
        slot=slot,
        is_rotating_slot=is_rotating,
        group_slug=slug,
        group_label_zh=group_meta["label_zh"],
        group_label_en=group_meta["label_en"],
        track="inbox_manual",
        series_id=f"{week_id}-{slug}",
        series_title=sub.series_title,
        photographer=sub.photographer,
        platform=sub.platform,
        summary=sub.notes.strip() or f"由人工轻投喂队列（{sub.platform}）导入的本周 {group_meta['label_zh']} 精选组图。",
        photos=photos,
        critique_status="pending_vision_api",
        critique_model=MISSING_VALUE,
        critique_generated_at=MISSING_VALUE,
        critique_note=DEFAULT_CRITIQUE_NOTE,
        critique=_pending_critique(),
        related_lesson_ids=list(CATEGORY_MVP_LESSONS.get(slug, ["0-1", "1-1", "2-1"])),
        source=f"人工投喂 ({sub.platform})",
        source_url=sub.source_url,
        as_of=as_of,
    )


def _cache_series_photos(
    client,
    candidate: dict[str, Any],
    week_id: str,
    slug: str,
    max_photos: int = 4,
) -> list[SeriesPhoto]:
    dest_dir = CACHE_DIR / "weekly" / week_id / slug
    web_prefix = f"/cache/weekly/{week_id}/{slug}"
    photos: list[SeriesPhoto] = []

    use_wiki = bool(candidate.get("use_wikimedia_headers"))
    dl_client = make_client(timeout=15.0, headers=WIKIMEDIA_HEADERS) if use_wiki else client
    try:
        if "rich_images" in candidate:
            for orig_url, title, cap in candidate["rich_images"]:
                if len(photos) >= max_photos:
                    break
                idx = len(photos) + 1
                try:
                    local_web, w, h = cache_remote_image(
                        dl_client,
                        orig_url,
                        dest_dir,
                        f"{idx:02d}",
                        web_prefix,
                        referer=None if use_wiki else candidate["source_url"],
                    )
                    photos.append(
                        SeriesPhoto(
                            index=idx,
                            title=title or f"Frame #{idx:02d}",
                            caption=cap or MISSING_VALUE,
                            original_url=orig_url,
                            local_image=local_web,
                            width=w,
                            height=h,
                            exif=MISSING_VALUE,
                        )
                    )
                except Exception as e:
                    print(f"[fetch_weekly] Skip image {orig_url}: {e}", file=sys.stderr)
        else:
            for orig_url in candidate.get("images", []):
                if len(photos) >= max_photos:
                    break
                idx = len(photos) + 1
                try:
                    local_web, w, h = cache_remote_image(
                        dl_client, orig_url, dest_dir, f"{idx:02d}", web_prefix, referer=candidate["source_url"]
                    )
                    photos.append(
                        SeriesPhoto(
                            index=idx,
                            title=f"{candidate['title'][:60]} #{idx:02d}",
                            caption=MISSING_VALUE,
                            original_url=orig_url,
                            local_image=local_web,
                            width=w,
                            height=h,
                            exif=MISSING_VALUE,
                        )
                    )
                except Exception as e:
                    print(f"[fetch_weekly] Skip essay image {orig_url}: {e}", file=sys.stderr)
    finally:
        if use_wiki:
            dl_client.close()

    return photos


def _update_weekly_index(weekly_dir: Path, as_of: str, generated_at: str) -> None:
    entries: list[WeeklyPicksIndexEntry] = []
    for f in sorted(weekly_dir.glob("20*-W*.json"), reverse=True):
        snap = WeeklyPicksSnapshot.model_validate(json.loads(f.read_text(encoding="utf-8")))
        completed = sum(1 for g in snap.groups if g.critique_status == "completed")
        entries.append(
            WeeklyPicksIndexEntry(
                week_id=snap.week_id,
                file=f.name,
                as_of=snap.as_of,
                slot6_slug=snap.rotation.active_slot6_slug,
                slot6_label_zh=snap.rotation.active_slot6_label_zh,
                completed_critiques=completed,
                total_groups=len(snap.groups),
            )
        )
    idx = WeeklyPicksIndex(
        as_of=as_of,
        generated_at=generated_at,
        latest_week=entries[0].week_id,
        weeks=entries,
    )
    write_json_atomic(weekly_dir / "index.json", idx.model_dump())


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch weekly 5+1 photography series into data/weekly-picks/YYYY-Wxx.json")
    parser.add_argument("--week", type=str, default=None, help="Target ISO week (YYYY-Wxx), defaults to current ISO week")
    parser.add_argument("--sixth-theme", type=str, default=None, help="Manual override for slot 6 theme slug")
    parser.add_argument("--override-reason", type=str, default=None, help="Optional reason when overriding slot 6")
    parser.add_argument("--inbox", type=Path, default=INBOX_DIR / "weekly-submissions.json")
    parser.add_argument("--photos-per-group", type=int, default=4, help="Target photos per series (3..9)")
    args = parser.parse_args()

    if not (3 <= args.photos_per_group <= 9):
        print("ERROR: --photos-per-group must be between 3 and 9.", file=sys.stderr)
        return 2

    as_of = today_iso()
    generated_at = utc_now_iso()
    if args.week:
        iso_year, iso_week = _parse_week_id(args.week)
        week_id = args.week
    else:
        iso_year, iso_week, week_id = current_iso_week()

    inbox = _load_inbox(args.inbox)
    override_slug = args.sixth_theme or (inbox.sixth_theme_override if inbox and inbox.week_id == week_id else None)
    override_reason = args.override_reason or (inbox.override_reason if inbox and inbox.week_id == week_id else None)

    rot_calc = get_rotation_theme(iso_week, override_slug=override_slug)
    active_slot6_meta = ROTATION_BY_SLUG[str(rot_calc["active_slot6_slug"])]

    rotation_meta = RotationMeta(
        formula="iso_week % 7",
        rotation_index=int(rot_calc["rotation_index"]),
        default_slot6_slug=str(rot_calc["default_slot6_slug"]),
        default_slot6_label_zh=str(rot_calc["default_slot6_label_zh"]),
        active_slot6_slug=str(rot_calc["active_slot6_slug"]),
        active_slot6_label_zh=str(rot_calc["active_slot6_label_zh"]),
        overridden=bool(rot_calc["overridden"]),
        override_reason=override_reason if rot_calc["overridden"] else None,
        pool=[RotationPoolEntry(**item) for item in ROTATION_POOL],
    )

    target_slots: list[tuple[int, bool, dict[str, str]]] = []
    for i, g in enumerate(FIXED_GROUPS, start=1):
        target_slots.append((i, False, g))
    target_slots.append(
        (
            6,
            True,
            {
                "slug": str(active_slot6_meta["slug"]),
                "label_zh": str(active_slot6_meta["label_zh"]),
                "label_en": str(active_slot6_meta["label_en"]),
            },
        )
    )

    inbox_ready: dict[str, Any] = {}
    if inbox and inbox.week_id == week_id:
        for sub in inbox.submissions:
            if sub.status == "ready" and sub.group_slug not in inbox_ready:
                inbox_ready[sub.group_slug] = sub

    inbox_used_count = 0
    wpp_used_count = 0
    tuchong_used_count = 0
    wiki_used_count = 0

    with make_client(timeout=15.0) as client:
        fs_essays, fs_st = _fetch_rss_essays(client, FEATURESHOOT_RSS, "Feature Shoot")
        col_essays, col_st = _fetch_rss_essays(client, COLOSSAL_RSS, "This Is Colossal")
        ig_essays, ig_st = _fetch_rss_essays(client, IGNANT_RSS, "IGNANT")
        fub_essays, fub_st = _fetch_rss_essays(client, FUBIZ_RSS, "Fubiz")
        all_essays = fs_essays + col_essays + ig_essays + fub_essays
        used_essay_urls: set[str] = set()

        groups: list[WeeklyGroupSeries] = []
        for slot, is_rot, gmeta in target_slots:
            slug = gmeta["slug"]

            # Track 1: Inbox priority
            if slug in inbox_ready:
                grp = _build_group_from_inbox(slot, is_rot, gmeta, inbox_ready[slug], week_id, as_of)
                groups.append(grp)
                inbox_used_count += 1
                print(f"  [slot {slot} {slug}] Track 1 (inbox_manual): {grp.series_title} ({len(grp.photos)} photos)", flush=True)
                continue

            # Track 2: Public auto-fill cascade
            chosen_candidate: Optional[dict[str, Any]] = None
            cached_photos: list[SeriesPhoto] = []

            # 2a) Photojournalism -> WPP 2026 priority
            if slug == "photojournalism":
                wpp_cand = _fetch_wpp_story_series(client)
                if wpp_cand:
                    cached_photos = _cache_series_photos(client, wpp_cand, week_id, slug, max_photos=args.photos_per_group)
                    if len(cached_photos) >= 3:
                        chosen_candidate = wpp_cand
                        wpp_used_count += 1

            # 2b) Curated editorial photo essays (Feature Shoot / Colossal / IGNANT / Fubiz)
            if chosen_candidate is None:
                kws = ESSAY_KEYWORDS.get(slug, [])
                for essay in all_essays:
                    if essay["source_url"] in used_essay_urls:
                        continue
                    if any(kw in essay["categories_text"] for kw in kws):
                        photos_try = _cache_series_photos(client, essay, week_id, slug, max_photos=args.photos_per_group)
                        if len(photos_try) >= 3:
                            chosen_candidate = essay
                            cached_photos = photos_try
                            used_essay_urls.add(essay["source_url"])
                            break

            # 2c) Tuchong Chinese photography community weekly tag series
            if chosen_candidate is None:
                tc_cand = _fetch_tuchong_series(client, slug, gmeta["label_zh"])
                if tc_cand:
                    photos_try = _cache_series_photos(client, tc_cand, week_id, slug, max_photos=args.photos_per_group)
                    if len(photos_try) >= 3:
                        chosen_candidate = tc_cand
                        cached_photos = photos_try
                        tuchong_used_count += 1

            # 2d) Wikimedia Commons public curated fallback (zero 429)
            if chosen_candidate is None:
                wk_cand = _fetch_wikimedia_series(slug, gmeta["label_zh"], gmeta["label_en"], count=args.photos_per_group)
                if wk_cand:
                    photos_try = _cache_series_photos(client, wk_cand, week_id, slug, max_photos=args.photos_per_group)
                    if len(photos_try) >= 3:
                        chosen_candidate = wk_cand
                        cached_photos = photos_try
                        wiki_used_count += 1

            if chosen_candidate is None or len(cached_photos) < 3:
                print(f"ERROR: Could not assemble >=3 cached photos for slot {slot} ({slug}).", file=sys.stderr)
                return 1

            grp = WeeklyGroupSeries(
                slot=slot,
                is_rotating_slot=is_rot,
                group_slug=slug,
                group_label_zh=gmeta["label_zh"],
                group_label_en=gmeta["label_en"],
                track="public_auto",
                series_id=f"{week_id}-{slug}",
                series_title=chosen_candidate["title"],
                photographer=chosen_candidate["photographer"],
                platform=chosen_candidate["platform"],
                summary=chosen_candidate["summary"],
                photos=cached_photos,
                critique_status="pending_vision_api",
                critique_model=MISSING_VALUE,
                critique_generated_at=MISSING_VALUE,
                critique_note=DEFAULT_CRITIQUE_NOTE,
                critique=_pending_critique(),
                related_lesson_ids=list(CATEGORY_MVP_LESSONS.get(slug, ["0-1", "1-1", "2-1"])),
                source=chosen_candidate["source"],
                source_url=chosen_candidate["source_url"],
                as_of=as_of,
            )
            groups.append(grp)
            print(f"  [slot {slot} {slug}] Track 2 ({grp.source}): {grp.series_title[:55]} ({len(grp.photos)} photos)", flush=True)

    source_statuses: list[SourceStatusEntry] = [
        SourceStatusEntry(
            source_key="inbox_manual",
            source_name="人工轻投喂队列 (小红书/抖音 inbox)",
            status="ok" if inbox_used_count > 0 else "partial",
            fetched_count=inbox_used_count,
            source_url="https://www.xiaohongshu.com/",
            note=(
                f"本周消费 {inbox_used_count} 组人工投喂"
                if inbox_used_count > 0
                else "本周 inbox 无 status='ready' 投喂条目，全部由公开源轨道自动补齐"
            ),
        ),
        fs_st,
        col_st,
        ig_st,
        fub_st,
        SourceStatusEntry(
            source_key="wpp_weekly",
            source_name="World Press Photo 2026 (新闻纪实源)",
            status="ok" if wpp_used_count > 0 else "partial",
            fetched_count=wpp_used_count,
            source_url=WPP_INDEX_URL,
            note="",
        ),
        SourceStatusEntry(
            source_key="tuchong_weekly",
            source_name="图虫公开标签周榜 (中文社区组图源)",
            status="ok" if tuchong_used_count > 0 else "partial",
            fetched_count=tuchong_used_count,
            source_url="https://tuchong.com/",
            note=f"为 {tuchong_used_count} 个组别提供真实中文摄影组图" if tuchong_used_count else "本周未触发",
        ),
        SourceStatusEntry(
            source_key="wikimedia_commons",
            source_name="Wikimedia Commons API (公开精选保底源)",
            status="ok" if wiki_used_count > 0 else "partial",
            fetched_count=wiki_used_count,
            source_url=WIKIMEDIA_API_URL,
            note=f"为 {wiki_used_count} 个组别补齐公开图库组图" if wiki_used_count else "本周未触发保底源",
        ),
    ]

    snapshot = WeeklyPicksSnapshot(
        week_id=week_id,
        iso_year=iso_year,
        iso_week=iso_week,
        as_of=as_of,
        generated_at=generated_at,
        copyright_notice="仅限个人私有学习与组图评析使用（D1=B），图片版权归原作者及原发布平台所有。",
        rotation=rotation_meta,
        source_status=source_statuses,
        groups=groups,
    )

    out_file = WEEKLY_DIR / f"{week_id}.json"
    write_json_atomic(out_file, snapshot.model_dump())
    _update_weekly_index(WEEKLY_DIR, as_of, generated_at)
    print(
        f"[fetch_weekly] OK: wrote {out_file} (slot6={rotation_meta.active_slot6_slug} "
        f"[week {iso_week} % 7 = {rotation_meta.rotation_index}, overridden={rotation_meta.overridden}])",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
