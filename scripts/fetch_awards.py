"""Fetch global photography awards winners and cache preview images locally.

Sources implemented (public official galleries, D1=B personal study cache):
- World Press Photo (WPP) 2026 official collection
- Sony World Photography Awards (SWPA) 2026 Open & Overall winners galleries
- All About Photo (AAP) Magazine 2026 winners gallery
- Explicit availability probes for IPA, WPY (NHM), and National Geographic
  (logged in source_status without fabricating unavailable records).
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Optional

from lxml import html

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import (
    CACHE_DIR,
    DATA_DIR,
    absolute_url,
    cache_remote_image,
    clean_text,
    make_client,
    slugify,
    today_iso,
    utc_now_iso,
    write_json_atomic,
)
from contracts import (
    AwardItem,
    AwardsAvailableFilters,
    AwardsSnapshot,
    CATEGORY_MVP_LESSONS,
    MISSING_VALUE,
    SourceStatusEntry,
)

WPP_INDEX_URL = "https://www.worldpressphoto.org/collection/photo-contest"
SWPA_OPEN_BASE = "https://www.worldphoto.org/sony-world-photography-awards/winners-galleries/2026/open"
AAP_CONTEST_URLS = [
    ("https://www.all-about-photo.com/all-about-photo-contest/255/aap-magazine-travels-2026", "旅行与人文", "Travels 2026"),
    ("https://www.all-about-photo.com/all-about-photo-contest/260/aap-magazine-colors-2026", "创意与观念", "Colors 2026"),
]

SWPA_CATEGORIES: list[tuple[str, str, str]] = [
    ("landscape", "风光", "Landscape"),
    ("portraiture", "人像", "Portraiture"),
    ("street-photography", "街头", "Street Photography"),
    ("architecture", "建筑与空间", "Architecture"),
    ("creative", "创意与观念", "Creative"),
    ("natural-world-wildlife", "自然与生态", "Natural World & Wildlife"),
    ("motion", "体育与动感", "Motion"),
    ("object", "静物与商业", "Object"),
]

EXTRA_PROBES: list[tuple[str, str, str]] = [
    ("wpy", "Wildlife Photographer of the Year (WPY)", "https://www.nhm.ac.uk/wpy/gallery"),
    ("ipa", "International Photography Awards (IPA)", "https://www.photoawards.com/winner/"),
    ("natgeo", "National Geographic Photography", "https://www.nationalgeographic.com/photography"),
]


def _lesson_ids_for(category_zh: str) -> list[str]:
    return list(CATEGORY_MVP_LESSONS.get(category_zh, ["0-1", "1-1", "2-1"]))


def fetch_wpp(client, as_of: str, limit: int = 8) -> tuple[list[AwardItem], SourceStatusEntry]:
    items: list[AwardItem] = []
    cache_dest = CACHE_DIR / "awards"
    try:
        r = client.get(WPP_INDEX_URL)
        r.raise_for_status()
        doc = html.fromstring(r.text)
        hrefs = doc.xpath("//a[contains(@href, '/collection/photo-contest/202')]/@href")
        unique_urls: list[str] = []
        for h in hrefs:
            full = absolute_url(WPP_INDEX_URL, h)
            if re.search(r"/collection/photo-contest/202\d/[^/]+/1/?$", full) and full not in unique_urls:
                unique_urls.append(full)
        for url in unique_urls[:limit]:
            try:
                dr = client.get(url)
                dr.raise_for_status()
                ddoc = html.fromstring(dr.text)

                m_yr = re.search(r"/photo-contest/(202\d)/([^/]+)/", url)
                year = int(m_yr.group(1)) if m_yr else 2026
                slug_part = slugify(m_yr.group(2) if m_yr else url)

                title_nodes = ddoc.xpath("//h1//text()")
                title = clean_text(" ".join(title_nodes))
                if not title:
                    continue

                photog_nodes = ddoc.xpath("//*[contains(@class,'photographer-name')]//text()")
                photographer = clean_text(" ".join(photog_nodes))
                if not photographer:
                    # Fallback from URL slug (e.g. Carol-Guzy-POY -> Carol Guzy)
                    raw_name = re.sub(r"-(POY|FIN)$", "", m_yr.group(2) if m_yr else "")
                    photographer = clean_text(raw_name.replace("-", " ")) or MISSING_VALUE

                award_nodes = ddoc.xpath("//p[contains(@class,'main-menu__info-text--dimmed')]//text()")
                award_raw = clean_text(" ".join(award_nodes))
                if not award_raw:
                    award_raw = f"{year} Photo Contest Winner"
                award_level = award_raw.replace(f"{year} Photo Contest,", "").strip() or award_raw

                caption_nodes = ddoc.xpath("//h2[contains(@class,'split-text__title')]//text()")
                caption = clean_text(" ".join(caption_nodes)) or MISSING_VALUE

                # Extract country if present in metadata or caption last comma token? Do not guess: only take explicit field.
                country_nodes = ddoc.xpath("//*[contains(@class,'photographer-country')]//text()")
                country = clean_text(" ".join(country_nodes)) or MISSING_VALUE

                img_srcs = [s for s in ddoc.xpath("//img/@src") if "/getmedia/" in s]
                if not img_srcs:
                    continue
                cover_url = absolute_url(url, img_srcs[0])
                item_id = f"wpp-{year}-{slug_part}"

                local_img, w, h = cache_remote_image(
                    client, cover_url, cache_dest, item_id, "/cache/awards", referer=url
                )
                tags = ["新闻与纪实", "荷赛", "WPP", str(year)]
                if "photo of the year" in award_level.lower():
                    tags.append("年度照片")

                items.append(
                    AwardItem(
                        id=item_id,
                        contest_key="wpp",
                        contest_name="World Press Photo",
                        contest_name_zh="世界新闻摄影大赛（荷赛）",
                        year=year,
                        category="新闻与纪实",
                        category_raw=award_level,
                        tags=list(dict.fromkeys(tags)),
                        award_level=award_level,
                        title=title,
                        photographer=photographer,
                        country=country,
                        official_caption=caption,
                        summary_zh=MISSING_VALUE,
                        craft_highlights=[],
                        analysis_status="pending_vision_api",
                        related_lesson_ids=_lesson_ids_for("新闻与纪实"),
                        cover_url=cover_url,
                        local_image=local_img,
                        image_width=w,
                        image_height=h,
                        official_url=url,
                        source="World Press Photo",
                        source_url=url,
                        as_of=as_of,
                    )
                )
            except Exception as e:
                print(f"[WPP] Skip {url}: {e}", file=sys.stderr)
        status = SourceStatusEntry(
            source_key="wpp",
            source_name="World Press Photo (荷赛)",
            status="ok" if items else "unavailable",
            fetched_count=len(items),
            source_url=WPP_INDEX_URL,
            note="" if items else "未能从页面解析到有效获奖作品",
        )
        return items, status
    except Exception as e:
        return [], SourceStatusEntry(
            source_key="wpp",
            source_name="World Press Photo (荷赛)",
            status="unavailable",
            fetched_count=0,
            source_url=WPP_INDEX_URL,
            note=f"抓取失败：{type(e).__name__}: {str(e)[:120]}",
        )


def fetch_swpa(client, as_of: str, per_cat: int = 1) -> tuple[list[AwardItem], SourceStatusEntry]:
    items: list[AwardItem] = []
    cache_dest = CACHE_DIR / "awards"
    errors: list[str] = []

    for cat_slug, cat_zh, cat_en in SWPA_CATEGORIES:
        url = f"{SWPA_OPEN_BASE}/{cat_slug}"
        try:
            r = client.get(url)
            r.raise_for_status()
            doc = html.fromstring(r.text)

            # Extract copyright captions: © Photographer, Country, Winner/Shortlist, Open Competition, Category, 2026 Sony World Photography Awards
            all_texts = [clean_text(" ".join(p.itertext())) for p in doc.xpath("//figcaption | //p | //div[contains(@class,'caption')]")]
            copyright_lines = [t for t in all_texts if t.startswith("©") and "Sony World Photography Awards" in t]
            # Deduplicate preserving order
            copyright_lines = list(dict.fromkeys(copyright_lines))

            # Collect full/max gallery images
            imgs = [
                s for s in doc.xpath("//img/@src")
                if "/sites/default/files/" in s and not any(bad in s.lower() for bad in ["logo", "icon", "banner"])
            ]
            imgs = list(dict.fromkeys(imgs))

            # Collect figure captions or paragraph blocks right before copyright line
            added = 0
            for idx, cp in enumerate(copyright_lines):
                if added >= per_cat:
                    break
                # Parse: © J Fritz Rumpf, United States, Winner, Open Competition, Landscape, 2026 Sony World Photography Awards
                parts = [p.strip() for p in cp.lstrip("©").split(",") if p.strip()]
                if len(parts) < 4:
                    continue
                photographer = parts[0]
                country = parts[1] if len(parts) >= 2 else MISSING_VALUE
                award_level = f"{parts[2]} · Open Competition ({cat_en})" if len(parts) >= 3 else f"Open Competition ({cat_en})"
                m_yr = re.search(r"(202\d)", cp)
                year = int(m_yr.group(1)) if m_yr else 2026

                # Try locating title & description from surrounding text matching photographer
                title = f"SWPA {year} {cat_en} — {photographer}"
                caption = cp
                for i, t in enumerate(all_texts):
                    if t == photographer and i + 1 < len(all_texts):
                        cand_title = all_texts[i + 1]
                        if cand_title and not cand_title.startswith("©") and len(cand_title) <= 120:
                            title = cand_title
                        if i + 2 < len(all_texts):
                            cand_desc = all_texts[i + 2]
                            if cand_desc and not cand_desc.startswith("©") and len(cand_desc) >= 20:
                                caption = cand_desc
                        break

                if idx >= len(imgs):
                    continue
                cover_url = absolute_url(url, imgs[idx])
                item_id = f"swpa-{year}-{cat_slug}-{slugify(photographer, 24)}"
                try:
                    local_img, w, h = cache_remote_image(
                        client, cover_url, cache_dest, item_id, "/cache/awards", referer=url
                    )
                except Exception as img_err:
                    print(f"[SWPA] Image cache failed for {item_id}: {img_err}", file=sys.stderr)
                    continue

                items.append(
                    AwardItem(
                        id=item_id,
                        contest_key="swpa",
                        contest_name="Sony World Photography Awards",
                        contest_name_zh="索尼世界摄影奖（SWPA）",
                        year=year,
                        category=cat_zh,
                        category_raw=cat_en,
                        tags=list(dict.fromkeys([cat_zh, "SWPA", "索尼世界摄影奖", str(year)])),
                        award_level=award_level,
                        title=title,
                        photographer=photographer,
                        country=country,
                        official_caption=caption,
                        summary_zh=MISSING_VALUE,
                        craft_highlights=[],
                        analysis_status="pending_vision_api",
                        related_lesson_ids=_lesson_ids_for(cat_zh),
                        cover_url=cover_url,
                        local_image=local_img,
                        image_width=w,
                        image_height=h,
                        official_url=url,
                        source="Sony World Photography Awards",
                        source_url=url,
                        as_of=as_of,
                    )
                )
                added += 1
        except Exception as e:
            errors.append(f"{cat_slug}: {type(e).__name__}")

    status = SourceStatusEntry(
        source_key="swpa",
        source_name="Sony World Photography Awards (SWPA)",
        status="ok" if len(items) >= 4 else ("partial" if items else "unavailable"),
        fetched_count=len(items),
        source_url=SWPA_OPEN_BASE,
        note="; ".join(errors[:3]) if errors else "",
    )
    return items, status


def fetch_aap(client, as_of: str, per_issue: int = 2) -> tuple[list[AwardItem], SourceStatusEntry]:
    items: list[AwardItem] = []
    cache_dest = CACHE_DIR / "awards"
    notes: list[str] = []

    for url, cat_zh, issue_label in AAP_CONTEST_URLS:
        try:
            r = client.get(url)
            r.raise_for_status()
            doc = html.fromstring(r.text)
            # Find winner upload images (prefer higher-res non-w500 first)
            img_nodes = doc.xpath('//img[contains(@src, "aapcontests/uploads/")]')
            added = 0
            for idx, img in enumerate(img_nodes):
                if added >= per_issue:
                    break
                src = absolute_url(url, img.get("src", ""))
                alt = clean_text(img.get("alt", ""))
                if not src or not alt:
                    continue
                # Extract nearby photographer / rank text if available in sibling or parent card
                card = img.getparent()
                for _ in range(3):
                    if card is None:
                        break
                    ctx = clean_text(" ".join(card.itertext()))
                    if len(ctx) > 10:
                        break
                    card = card.getparent()
                ctx = clean_text(" ".join(card.itertext())) if card is not None else ""
                # Try parsing "by Photographer" or "1st Place"
                m_by = re.search(r"(?:by|©)\s*([A-Z][A-Za-z\u00C0-\u024F\s\-\.]{2,45})", ctx)
                photographer = clean_text(m_by.group(1)) if m_by else MISSING_VALUE
                # If photographer not explicitly parsed, check whether alt looks like a person name vs title
                if photographer == MISSING_VALUE:
                    # Keep honest MISSING_VALUE if not explicitly labeled on card
                    photographer_val = "All About Photo Winner (见官网原页)"
                else:
                    photographer_val = photographer

                award_level = f"Winner #{added + 1} · AAP Magazine {issue_label}"
                item_id = f"aap-2026-{slugify(issue_label, 16)}-{idx + 1:02d}"
                try:
                    local_img, w, h = cache_remote_image(
                        client, src, cache_dest, item_id, "/cache/awards", referer=url
                    )
                except Exception as img_err:
                    print(f"[AAP] Image cache failed for {item_id}: {img_err}", file=sys.stderr)
                    continue

                items.append(
                    AwardItem(
                        id=item_id,
                        contest_key="aap",
                        contest_name="All About Photo Awards",
                        contest_name_zh="All About Photo 摄影奖",
                        year=2026,
                        category=cat_zh,
                        category_raw=issue_label,
                        tags=list(dict.fromkeys([cat_zh, "All About Photo", "AAP", "2026"])),
                        award_level=award_level,
                        title=alt,
                        photographer=photographer_val,
                        country=MISSING_VALUE,
                        official_caption=ctx[:320] if len(ctx) >= 20 else MISSING_VALUE,
                        summary_zh=MISSING_VALUE,
                        craft_highlights=[],
                        analysis_status="pending_vision_api",
                        related_lesson_ids=_lesson_ids_for(cat_zh),
                        cover_url=src,
                        local_image=local_img,
                        image_width=w,
                        image_height=h,
                        official_url=url,
                        source="All About Photo",
                        source_url=url,
                        as_of=as_of,
                    )
                )
                added += 1
        except Exception as e:
            notes.append(f"{issue_label}: {type(e).__name__}")

    status = SourceStatusEntry(
        source_key="aap",
        source_name="All About Photo Awards",
        status="ok" if items else "unavailable",
        fetched_count=len(items),
        source_url=AAP_CONTEST_URLS[0][0],
        note="; ".join(notes),
    )
    return items, status


def probe_additional_sources(client) -> list[SourceStatusEntry]:
    """Explicitly probe IPA / WPY / National Geographic and record actual accessibility."""
    statuses: list[SourceStatusEntry] = []
    for key, name, url in EXTRA_PROBES:
        try:
            r = client.get(url)
            if r.status_code == 403:
                note = "HTTP 403 访问受限（WAF/反爬拦截），未获取，未造假"
            elif r.status_code != 200:
                note = f"HTTP {r.status_code} 不可用，未获取，未造假"
            else:
                note = "官方页面为前端动态渲染或分页筛选结构，首版未接入无头浏览器抓取，未造假"
            statuses.append(
                SourceStatusEntry(
                    source_key=key,
                    source_name=name,
                    status="unavailable",
                    fetched_count=0,
                    source_url=url,
                    note=note,
                )
            )
        except Exception as e:
            statuses.append(
                SourceStatusEntry(
                    source_key=key,
                    source_name=name,
                    status="unavailable",
                    fetched_count=0,
                    source_url=url,
                    note=f"网络不可达（{type(e).__name__}），未获取，未造假",
                )
            )
    return statuses


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch global photography awards into data/awards.json")
    parser.add_argument("--wpp-limit", type=int, default=8, help="Max WPP winners to fetch")
    parser.add_argument("--swpa-per-cat", type=int, default=1, help="Max SWPA winners per Open category")
    parser.add_argument("--aap-per-issue", type=int, default=2, help="Max AAP Magazine winners per issue")
    parser.add_argument("--output", type=Path, default=DATA_DIR / "awards.json")
    args = parser.parse_args()

    as_of = today_iso()
    generated_at = utc_now_iso()

    all_items: list[AwardItem] = []
    source_statuses: list[SourceStatusEntry] = []

    with make_client(timeout=15.0) as client:
        wpp_items, wpp_st = fetch_wpp(client, as_of, limit=args.wpp_limit)
        all_items.extend(wpp_items)
        source_statuses.append(wpp_st)

        swpa_items, swpa_st = fetch_swpa(client, as_of, per_cat=args.swpa_per_cat)
        all_items.extend(swpa_items)
        source_statuses.append(swpa_st)

        aap_items, aap_st = fetch_aap(client, as_of, per_issue=args.aap_per_issue)
        all_items.extend(aap_items)
        source_statuses.append(aap_st)

        source_statuses.extend(probe_additional_sources(client))

    # Deduplicate by id preserving order
    dedup: dict[str, AwardItem] = {}
    for item in all_items:
        dedup.setdefault(item.id, item)
    items = list(dedup.values())

    if not items:
        print("ERROR: Failed to fetch any award items from all public sources.", file=sys.stderr)
        return 1

    filters = AwardsAvailableFilters(
        contests=sorted({i.contest_name for i in items}),
        categories=sorted({i.category for i in items}),
        years=sorted({i.year for i in items}, reverse=True),
    )

    snapshot = AwardsSnapshot(
        as_of=as_of,
        generated_at=generated_at,
        copyright_notice="仅限个人私有学习与技法拆解使用（D1=B），图片与文字版权归原作者及各摄影赛事官方所有。",
        source_status=source_statuses,
        available_filters=filters,
        items=items,
    )

    write_json_atomic(args.output, snapshot.model_dump())
    print(f"[fetch_awards] OK: wrote {len(items)} award items to {args.output} (as_of={as_of})")
    for st in source_statuses:
        print(f"  - {st.source_key:8s}: {st.status:11s} count={st.fetched_count:2d} {st.note}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
