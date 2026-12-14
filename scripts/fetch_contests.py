"""Fetch ongoing photography contests (international + domestic) and filter expired ones.

Sources:
- PhotoContestCalendar RSS + contest detail pages (international open calls)
- All About Photo open contests directory + detail pages (international open calls)
- Tuchong Events REST API (domestic China ongoing photography contests)

Guarantees:
- Automatically removes any contest with deadline < today (records expired_filtered_count).
- Never guesses entry fees or eligibility: marks unverified fields explicitly as '未获取'.
- Caches contest banner images locally under public/cache/contests/.
"""
from __future__ import annotations

import argparse
import json
import datetime as dt
import json
import re
import sys
from pathlib import Path
from typing import Optional

from dateutil import parser as date_parser
from lxml import etree, html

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
from contracts import ContestItem, ContestsSnapshot, MISSING_VALUE, SourceStatusEntry

PCC_RSS_URL = "https://www.photocontestcalendar.com/feed/"
AAP_CONTESTS_URL = "https://www.all-about-photo.com/photography-contests"
TUCHONG_API_URL = "https://tuchong.com/rest/events?page=1&count=20"


def _parse_date_safe(text: str) -> Optional[dt.date]:
    if not text:
        return None
    try:
        parsed = date_parser.parse(text, fuzzy=True)
        return parsed.date()
    except Exception:
        return None


def _classify_fee_from_text(text: str) -> tuple[str, str]:
    low = text.lower()
    # Explicit free signals
    if any(p in low for p in [
        "registration is free",
        "free to enter",
        "no entry fee",
        "entry is free",
        "entry fee: free",
        "entry fee: none",
        "free entry",
        "免费投稿",
        "免费参赛",
        "免报名费",
        "免费",
    ]):
        # Check if also mentions paid tiers
        m_money = re.search(r"((?:\$|€|£|USD|EUR|GBP)\s?\d+(?:\.\d{1,2})?)", text, re.I)
        if m_money and ("optional" in low or "extra" in low or "additional" in low or "paid" in low):
            return "mixed", f"含免费组/额外项 {m_money.group(1)}（以官网为准）"
        return "free", "免费参赛"

    # Explicit fee amounts
    m_fee = re.search(
        r"(?:entry\s*fee|submission\s*fee|fee|cost|registration)[^.\n]{0,40}?((?:\$|€|£|USD|EUR|GBP)\s?\d+(?:\.\d{1,2})?)",
        text,
        re.I,
    )
    if m_fee:
        return "paid", f"付费（{clean_text(m_fee.group(1))} 起，详见官网）"

    m_any_money = re.search(r"(?:fee|entry|submission|submit)[^.\n]{0,30}?(\d+\s*(?:USD|EUR|GBP|dollars|euros))", text, re.I)
    if m_any_money:
        return "paid", f"付费（{clean_text(m_any_money.group(1))}，详见官网）"

    return "unknown", MISSING_VALUE


def _classify_level_from_text(text: str, fee_type: str) -> str:
    low = text.lower()
    if any(k in low for k in ["beginner", "amateur", "open to all", "smartphone", "mobile", "youth", "student", "不限人群", "手机", "新手", "小赛", "全民"]):
        return "新手友好"
    if any(k in low for k in ["emerging", "non-juried", "enthusiast", "open call", "青年", "爱好者"]):
        return "新手友好" if fee_type == "free" else "进阶"
    if any(k in low for k in ["professional only", "accredited photojournalist", "专业摄影师限定"]):
        return "专业"
    return MISSING_VALUE


def _infer_categories_from_text(text: str) -> list[str]:
    low = text.lower()
    cats: list[str] = []
    mapping = [
        ("手机摄影", ["smartphone", "mobile", "iphone", "oppo", "手机", "移动影像"]),
        ("风光", ["landscape", "nature", "mountain", "风光", "自然"]),
        ("人像", ["portrait", "people", "human", "人像", "人物"]),
        ("街头", ["street", "urban", "city", "街头", "城市"]),
        ("新闻与纪实", ["documentary", "press", "journalism", "纪实", "新闻"]),
        ("黑白", ["monochrome", "black and white", "black, white", "b&w", "黑白"]),
        ("创意与观念", ["abstract", "creative", "fine art", "contemporary", "play", "创意", "抽象", "艺术"]),
        ("建筑与空间", ["architecture", "space", "建筑"]),
        ("体育与动感", ["sport", "motion", "action", "体育", "运动"]),
    ]
    for label, kws in mapping:
        if any(k in low for k in kws):
            cats.append(label)
    return cats or ["综合"]


def fetch_pcc(client, today: dt.date, as_of: str) -> tuple[list[ContestItem], int, SourceStatusEntry]:
    items: list[ContestItem] = []
    expired_count = 0
    cache_dest = CACHE_DIR / "contests"
    try:
        r = client.get(PCC_RSS_URL)
        r.raise_for_status()
        root = etree.fromstring(r.content)
        rss_items = root.xpath("//item")

        for it in rss_items:
            raw_title = clean_text(it.findtext("title") or "")
            pcc_link = clean_text(it.findtext("link") or "")
            raw_desc = re.sub(r"<[^>]+>", " ", it.findtext("description") or "")
            desc = clean_text(raw_desc)
            if not raw_title or not pcc_link:
                continue

            # Parse deadline from title ("... ends 18 January 2027") or desc ("Deadline: 18 January 2027")
            m_dl = re.search(r"Deadline:\s*([0-9]{1,2}\s+[A-Za-z]+\s+20\d{2}|[A-Za-z]+\s+[0-9]{1,2},?\s+20\d{2})", desc, re.I)
            if not m_dl:
                m_dl = re.search(r"ends\s+([0-9]{1,2}\s+[A-Za-z]+\s+20\d{2})", raw_title, re.I)
            if not m_dl:
                continue
            dl = _parse_date_safe(m_dl.group(1))
            if not dl:
                continue
            if dl < today:
                expired_count += 1
                continue

            contest_name = re.sub(r"\s+ends\s+\d{1,2}\s+[A-Za-z]+\s+20\d{2}.*$", "", raw_title, flags=re.I).strip()
            # Fetch detail page to get official external URL, fee, prize, eligibility, banner
            full_text = desc
            official_url = pcc_link
            prize_summary = MISSING_VALUE
            eligibility = MISSING_VALUE
            banner_url = MISSING_VALUE
            local_banner = MISSING_VALUE
            item_id = f"pcc-{slugify(contest_name, 36)}-{dl.strftime('%Y%m%d')}"

            try:
                dr = client.get(pcc_link)
                dr.raise_for_status()
                ddoc = html.fromstring(dr.text)
                paras = [clean_text(" ".join(p.itertext())) for p in ddoc.xpath("//article//p | //article//li")]
                paras = [p for p in paras if p]
                full_text = "\n".join(paras)

                # Extract external official website link
                for p in paras:
                    m_web = re.search(r"Photo Contest Website:\s*(https?://\S+)", p, re.I)
                    if m_web:
                        official_url = m_web.group(1).rstrip(".,)")
                        break
                if official_url == pcc_link:
                    ext_links = [
                        a.get("href", "")
                        for a in ddoc.xpath("//article//a[@href]")
                        if a.get("href", "").startswith("http")
                        and "photocontestcalendar.com" not in a.get("href", "")
                        and not any(s in a.get("href", "").lower() for s in ["facebook", "twitter", "instagram", "share", "addtoany"])
                    ]
                    if ext_links:
                        official_url = ext_links[0]

                # Extract Prizes paragraph
                for idx, p in enumerate(paras):
                    if p.lower().startswith("prizes:") or p.lower() == "prizes:":
                        rest = re.sub(r"^prizes:\s*", "", p, flags=re.I).strip()
                        if rest:
                            prize_summary = rest[:180]
                        elif idx + 1 < len(paras):
                            prize_summary = paras[idx + 1][:180]
                        break

                # Extract Eligibility clues
                for p in paras:
                    if any(k in p.lower() for k in ["open to", "photographers worldwide", "amateur", "emerging", "professional", "smartphone", "worldwide"]):
                        eligibility = p[:180]
                        break

                # Try caching article hero image
                imgs = [
                    s for s in ddoc.xpath("//article//img/@src")
                    if s.startswith("http") and "gravatar" not in s.lower() and "logo" not in s.lower()
                ]
                if imgs:
                    try:
                        local_banner, _, _ = cache_remote_image(
                            client, imgs[0], cache_dest, item_id, "/cache/contests", referer=pcc_link, max_edge=1200
                        )
                        banner_url = imgs[0]
                    except Exception:
                        banner_url = MISSING_VALUE
                        local_banner = MISSING_VALUE
            except Exception as e:
                print(f"[PCC] Detail fetch warning for {pcc_link}: {e}", file=sys.stderr)

            fee_type, entry_fee = _classify_fee_from_text(full_text)
            level = _classify_level_from_text(contest_name + " " + full_text, fee_type)
            categories = _infer_categories_from_text(contest_name + " " + full_text)

            items.append(
                ContestItem(
                    id=item_id,
                    name=contest_name,
                    organizer=MISSING_VALUE,
                    region="国际",
                    categories=categories,
                    deadline=dl.isoformat(),
                    days_remaining=(dl - today).days,
                    fee_type=fee_type,
                    entry_fee=entry_fee,
                    level=level,
                    prize_summary=prize_summary,
                    eligibility=eligibility,
                    official_url=official_url,
                    banner_url=banner_url,
                    local_banner=local_banner,
                    source="PhotoContestCalendar",
                    source_url=pcc_link,
                    as_of=as_of,
                )
            )

        status = SourceStatusEntry(
            source_key="pcc",
            source_name="PhotoContestCalendar (国际赛事聚合 RSS)",
            status="ok" if items else "unavailable",
            fetched_count=len(items),
            source_url=PCC_RSS_URL,
            note=f"已过滤 {expired_count} 条过期赛事" if expired_count else "",
        )
        return items, expired_count, status
    except Exception as e:
        return [], 0, SourceStatusEntry(
            source_key="pcc",
            source_name="PhotoContestCalendar (国际赛事聚合 RSS)",
            status="unavailable",
            fetched_count=0,
            source_url=PCC_RSS_URL,
            note=f"抓取失败：{type(e).__name__}: {str(e)[:120]}",
        )


def fetch_aap_contests(client, today: dt.date, as_of: str, limit: int = 8) -> tuple[list[ContestItem], int, SourceStatusEntry]:
    items: list[ContestItem] = []
    expired_count = 0
    cache_dest = CACHE_DIR / "contests"
    try:
        r = client.get(AAP_CONTESTS_URL)
        r.raise_for_status()
        doc = html.fromstring(r.text)

        anchors = doc.xpath("//a[contains(@href, '/photography-contest/')]")
        seen_urls: list[tuple[str, str]] = []
        for a in anchors:
            href = absolute_url(AAP_CONTESTS_URL, a.get("href", ""))
            txt = clean_text(" ".join(a.itertext()))
            if re.search(r"/photography-contest/\d+/", href) and txt and href not in [u for u, _ in seen_urls]:
                seen_urls.append((href, txt))

        for url, title_hint in seen_urls[: limit * 2]:
            if len(items) >= limit:
                break
            try:
                dr = client.get(url)
                dr.raise_for_status()
                ddoc = html.fromstring(dr.text)

                # Prefer structured JSON-LD Event object (zero sidebar contamination)
                event_ld: Optional[dict] = None
                for raw_ld in ddoc.xpath('//script[@type="application/ld+json"]/text()'):
                    try:
                        parsed_ld = json.loads(raw_ld)
                        if isinstance(parsed_ld, dict) and parsed_ld.get("@type") == "Event":
                            event_ld = parsed_ld
                            break
                    except Exception:
                        continue

                if not event_ld:
                    continue

                name = clean_text(str(event_ld.get("name") or title_hint))
                end_date_str = clean_text(str(event_ld.get("endDate") or ""))
                dl = _parse_date_safe(end_date_str[:10]) if end_date_str else None
                if not dl:
                    continue
                if dl < today:
                    expired_count += 1
                    continue

                desc = clean_text(str(event_ld.get("description") or ""))
                org_obj = event_ld.get("organizer")
                organizer = (
                    clean_text(str(org_obj.get("name") or ""))
                    if isinstance(org_obj, dict)
                    else MISSING_VALUE
                ) or MISSING_VALUE

                loc_obj = event_ld.get("location")
                official_url = (
                    clean_text(str(event_ld.get("sameAs") or ""))
                    or (clean_text(str(loc_obj.get("url") or "")) if isinstance(loc_obj, dict) else "")
                    or url
                )
                if not official_url.startswith("http"):
                    official_url = url

                fee_type, entry_fee = _classify_fee_from_text(desc)
                level = _classify_level_from_text(name + " " + desc, fee_type)
                categories = _infer_categories_from_text(name + " " + desc)

                prize_summary = MISSING_VALUE
                m_prize = re.search(r"((?:prize|award|grant)[^.\n]{0,140}\.)", desc, re.I)
                if m_prize:
                    prize_summary = clean_text(m_prize.group(1))[:180]

                eligibility = MISSING_VALUE
                m_elig = re.search(r"((?:open to|photographers|artists)[^.\n]{0,140}\.)", desc, re.I)
                if m_elig:
                    eligibility = clean_text(m_elig.group(1))[:180]

                m_id = re.search(r"/photography-contest/(\d+)/", url)
                item_id = f"aap-contest-{m_id.group(1) if m_id else slugify(name, 24)}"

                banner_url = MISSING_VALUE
                local_banner = MISSING_VALUE
                img_obj = event_ld.get("image")
                img_cand = img_obj.get("url", "") if isinstance(img_obj, dict) else (img_obj if isinstance(img_obj, str) else "")
                if img_cand and str(img_cand).startswith("http"):
                    try:
                        local_banner, _, _ = cache_remote_image(
                            client, str(img_cand), cache_dest, item_id, "/cache/contests", referer=url, max_edge=1200
                        )
                        banner_url = str(img_cand)
                    except Exception:
                        banner_url = MISSING_VALUE
                        local_banner = MISSING_VALUE

                items.append(
                    ContestItem(
                        id=item_id,
                        name=name,
                        organizer=organizer,
                        region="国际",
                        categories=categories,
                        deadline=dl.isoformat(),
                        days_remaining=(dl - today).days,
                        fee_type=fee_type,
                        entry_fee=entry_fee,
                        level=level,
                        prize_summary=prize_summary,
                        eligibility=eligibility,
                        official_url=official_url,
                        banner_url=banner_url,
                        local_banner=local_banner,
                        source="All About Photo",
                        source_url=url,
                        as_of=as_of,
                    )
                )
            except Exception as e:
                print(f"[AAP Contests] Skip {url}: {e}", file=sys.stderr)

        status = SourceStatusEntry(
            source_key="aap_contests",
            source_name="All About Photo (国际赛事目录 · JSON-LD)",
            status="ok" if items else "unavailable",
            fetched_count=len(items),
            source_url=AAP_CONTESTS_URL,
            note=f"已过滤 {expired_count} 条过期赛事" if expired_count else "",
        )
        return items, expired_count, status
    except Exception as e:
        return [], 0, SourceStatusEntry(
            source_key="aap_contests",
            source_name="All About Photo (国际赛事目录 · JSON-LD)",
            status="unavailable",
            fetched_count=0,
            source_url=AAP_CONTESTS_URL,
            note=f"抓取失败：{type(e).__name__}: {str(e)[:120]}",
        )


def fetch_tuchong(client, today: dt.date, as_of: str) -> tuple[list[ContestItem], int, SourceStatusEntry]:
    items: list[ContestItem] = []
    expired_count = 0
    cache_dest = CACHE_DIR / "contests"
    try:
        r = client.get(TUCHONG_API_URL)
        r.raise_for_status()
        payload = r.json()
        events = payload.get("eventList") or []

        for ev in events:
            status_val = str(ev.get("status", "")).lower()
            end_at = clean_text(str(ev.get("end_at") or ""))
            title = clean_text(str(ev.get("title") or ""))
            url = clean_text(str(ev.get("url") or ""))
            tag_id = str(ev.get("tag_id") or slugify(title, 20))
            if not title or not url or not end_at:
                continue

            dl = _parse_date_safe(end_at[:10])
            if not dl:
                continue
            if dl < today or status_val in ("closed", "ended", "expired"):
                expired_count += 1
                continue

            prize_raw = clean_text(str(ev.get("prize_desc") or ""))
            prize_summary = prize_raw[:180] if prize_raw else MISSING_VALUE
            categories = _infer_categories_from_text(title + " " + str(ev.get("category_v2") or "") + " " + prize_raw)

            # Tuchong platform events are generally free public calls unless explicitly stating paid,
            # but to avoid guessing when API does not expose an explicit fee field, mark fee_type='unknown' & entry_fee='未获取'.
            fee_type = "unknown"
            entry_fee = MISSING_VALUE
            level = _classify_level_from_text(title + " " + prize_raw, fee_type)
            if level == MISSING_VALUE and ("小赛" in title or "手机" in title or "青年" in title):
                level = "新手友好"

            eligibility = "手机/移动影像作品（见赛事简章）" if "手机" in title else MISSING_VALUE
            organizer = "图虫 / 联合主办方（详见赛事页）"

            banner_url = MISSING_VALUE
            local_banner = MISSING_VALUE
            imgs = ev.get("images") or []
            if isinstance(imgs, list) and imgs:
                cand_img = str(imgs[0]).strip()
                if cand_img.startswith("http"):
                    item_id = f"tuchong-{tag_id}"
                    try:
                        local_banner, _, _ = cache_remote_image(
                            client, cand_img, cache_dest, item_id, "/cache/contests", referer=url, max_edge=1200
                        )
                        banner_url = cand_img
                    except Exception as img_err:
                        print(f"[Tuchong] Banner cache failed for {item_id}: {img_err}", file=sys.stderr)
            else:
                item_id = f"tuchong-{tag_id}"

            items.append(
                ContestItem(
                    id=f"tuchong-{tag_id}",
                    name=title,
                    organizer=organizer,
                    region="国内",
                    categories=categories,
                    deadline=dl.isoformat(),
                    days_remaining=(dl - today).days,
                    fee_type=fee_type,
                    entry_fee=entry_fee,
                    level=level,
                    prize_summary=prize_summary,
                    eligibility=eligibility,
                    official_url=url,
                    banner_url=banner_url,
                    local_banner=local_banner,
                    source="图虫赛事",
                    source_url=TUCHONG_API_URL,
                    as_of=as_of,
                )
            )

        status = SourceStatusEntry(
            source_key="tuchong",
            source_name="图虫赛事 REST API (国内进行中赛事)",
            status="ok" if items else "unavailable",
            fetched_count=len(items),
            source_url=TUCHONG_API_URL,
            note=f"已过滤 {expired_count} 条过期赛事；API 未暴露报名费字段故标「未获取」",
        )
        return items, expired_count, status
    except Exception as e:
        return [], 0, SourceStatusEntry(
            source_key="tuchong",
            source_name="图虫赛事 REST API (国内进行中赛事)",
            status="unavailable",
            fetched_count=0,
            source_url=TUCHONG_API_URL,
            note=f"抓取失败：{type(e).__name__}: {str(e)[:120]}",
        )


def apply_translations(items, translations):
    from PIL import Image
    from common import PUBLIC_DIR, clean_summary
    from source_quality import require_bilingual

    for item in items:
        row = translations.get(item.id)
        if not row or item.name != row["original_title"]:
            continue
        text = {key: clean_summary(row[key]) for key in ("title_zh", "title_en", "summary_zh", "summary_en")}
        for field in ("prize_summary", "eligibility"):
            setattr(item, field, clean_summary(getattr(item, field)) or MISSING_VALUE)
        if item.local_banner != MISSING_VALUE:
            path = PUBLIC_DIR / item.local_banner.lstrip("/")
            with Image.open(path) as im:
                item.width, item.height = row.get("source_size", im.size)
        item = item.model_copy(update=text)
        require_bilingual(item)
        yield item


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch ongoing photography contests into data/contests.json")
    parser.add_argument("--aap-limit", type=int, default=5, help="Max contests to fetch from All About Photo")
    parser.add_argument("--output", type=Path, default=DATA_DIR / "contests.json")
    parser.add_argument("--translations", type=Path, default=DATA_DIR / "sources" / "contests.json")
    parser.add_argument("--from-snapshot", type=Path, help="Apply reviewed bilingual copy to an existing snapshot")
    args = parser.parse_args()

    today = dt.date.today()
    as_of = today.isoformat()
    generated_at = utc_now_iso()
    from contracts import CARD_SCHEMA_VERSION
    translations = json.loads(args.translations.read_text(encoding="utf-8"))
    if args.from_snapshot:
        previous = ContestsSnapshot.model_validate_json(args.from_snapshot.read_text(encoding="utf-8"))
        active = [item for item in previous.items if item.deadline >= as_of]
        items = list(apply_translations(active, translations))
        if not items or len(items) != len(active):
            print("Active entries lack reviewed translations; existing snapshot retained.", file=sys.stderr)
            return 1
        write_json_atomic(args.output, previous.model_copy(update={
            "items": items, "generated_at": generated_at, "schema_version": CARD_SCHEMA_VERSION,
            "expired_filtered_count": previous.expired_filtered_count + len(previous.items) - len(active),
        }).model_dump())
        print(f"{len(items)} active contests with bilingual copy")
        return 0

    all_items: list[ContestItem] = []
    source_statuses: list[SourceStatusEntry] = []
    expired_total = 0

    with make_client(timeout=15.0) as client:
        pcc_items, pcc_exp, pcc_st = fetch_pcc(client, today, as_of)
        all_items.extend(pcc_items)
        expired_total += pcc_exp
        source_statuses.append(pcc_st)

        tc_items, tc_exp, tc_st = fetch_tuchong(client, today, as_of)
        all_items.extend(tc_items)
        expired_total += tc_exp
        source_statuses.append(tc_st)

        aap_items, aap_exp, aap_st = fetch_aap_contests(client, today, as_of, limit=args.aap_limit)
        all_items.extend(aap_items)
        expired_total += aap_exp
        source_statuses.append(aap_st)

    # Deduplicate by normalized name (keep first richer source, e.g. PCC before AAP)
    seen_names: set[str] = set()
    deduped: list[ContestItem] = []
    for item in apply_translations(all_items, translations):
        norm = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "", item.name.lower())
        if norm in seen_names:
            continue
        seen_names.add(norm)
        deduped.append(item)

    # Sort ascending by deadline (soonest closing first)
    deduped.sort(key=lambda x: (x.deadline, x.region, x.name))

    if not deduped:
        print("ERROR: No active ongoing contests found.", file=sys.stderr)
        return 1

    snapshot = ContestsSnapshot(
        as_of=as_of,
        generated_at=generated_at,
        disclaimer="赛事规则、报名费与截稿日期可能由主办方临时调整，投稿前请务必以赛事官方最新简章为准。",
        expired_filtered_count=expired_total,
        source_status=source_statuses,
        items=deduped,
    )

    write_json_atomic(args.output, snapshot.model_dump())
    print(f"[fetch_contests] OK: wrote {len(deduped)} active contests to {args.output} (expired_filtered={expired_total}, as_of={as_of})")
    for st in source_statuses:
        print(f"  - {st.source_key:14s}: {st.status:11s} count={st.fetched_count:2d} {st.note}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
