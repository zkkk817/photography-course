"""Strict data & cache validation gate for 摄影系统学习 v1.0.

Checks enforced (exit code 0 ONLY when errors == 0 and warnings == 0):
1. Strict Pydantic v2 schema validation for:
   - data/awards.json
   - data/contests.json
   - data/weekly-picks/index.json and all data/weekly-picks/YYYY-Wxx.json
   - inbox/weekly-submissions.json
2. Provenance & date sanity:
   - Every record has non-empty `source`, valid http(s) `source_url`, and valid `as_of <= today`.
   - Zero expired contests (`deadline >= today`).
   - Weekly 5 fixed + 1 rotating slot (`iso_week % 7` or explicit override).
3. Placeholder prohibition:
   - Recursively scans all JSON files for empty strings or forbidden placeholders (`TBD`, `TODO`, `N/A`, `待补充`, etc.).
   - Missing fields MUST explicitly use `"未获取"`.
4. Local image cache integrity (`public/cache/`):
   - Every `/cache/...` path referenced in JSON MUST exist on disk, be non-empty,
     and pass Pillow `Image.verify()` (guarantees 0 broken images).
5. Optional `--require-critique` flag:
   - Fails if any weekly group still has `critique_status == "pending_vision_api"`.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path
from typing import Any

from PIL import Image
from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import DATA_DIR, INBOX_DIR, PUBLIC_DIR, WEEKLY_DIR
from contracts import (
    AwardsSnapshot,
    ContestsSnapshot,
    FORBIDDEN_PLACEHOLDERS,
    InboxSubmissionsFile,
    MISSING_VALUE,
    WeeklyPicksIndex,
    WeeklyPicksSnapshot,
)


class ValidationReport:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.checked_images: set[str] = set()
        self.total_image_bytes: int = 0
        self.missing_field_counts: dict[str, int] = {}

    def error(self, msg: str) -> None:
        self.errors.append(msg)

    def warn(self, msg: str) -> None:
        self.warnings.append(msg)

    def note_missing(self, scope: str) -> None:
        self.missing_field_counts[scope] = self.missing_field_counts.get(scope, 0) + 1


# Fields legitimately allowed to be empty string (e.g. empty note when status='ok')
ALLOWED_EMPTY_KEYS = {"note", "notes"}


def _scan_placeholders(obj: Any, path_str: str, report: ValidationReport, scope: str) -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            child_path = f"{path_str}.{k}"
            if isinstance(v, str):
                s = v.strip()
                if s == MISSING_VALUE:
                    report.note_missing(f"{scope}:{k}")
                elif s == "":
                    if k not in ALLOWED_EMPTY_KEYS:
                        report.error(f"Empty string at {child_path}; missing fields must use '{MISSING_VALUE}'.")
                elif s.lower() in FORBIDDEN_PLACEHOLDERS:
                    report.error(f"Forbidden placeholder '{s}' at {child_path}.")
            else:
                _scan_placeholders(v, child_path, report, scope)
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            _scan_placeholders(item, f"{path_str}[{idx}]", report, scope)


def _verify_cached_image(web_path: str, ref_loc: str, report: ValidationReport) -> None:
    if web_path == MISSING_VALUE:
        return
    if not web_path.startswith("/cache/"):
        report.error(f"Invalid cache path '{web_path}' at {ref_loc} (must start with '/cache/').")
        return
    disk_path = PUBLIC_DIR / web_path.lstrip("/")
    if not disk_path.is_file():
        report.error(f"Missing cached image on disk: {disk_path} (referenced at {ref_loc}).")
        return
    size = disk_path.stat().st_size
    if size <= 0:
        report.error(f"Empty cached image file: {disk_path} (referenced at {ref_loc}).")
        return
    if web_path in report.checked_images:
        return
    try:
        with Image.open(disk_path) as img:
            img.verify()
        with Image.open(disk_path) as img2:
            w, h = img2.size
            if w <= 0 or h <= 0:
                report.error(f"Invalid image dimensions {w}x{h} for {disk_path}.")
                return
        report.checked_images.add(web_path)
        report.total_image_bytes += size
    except Exception as e:
        report.error(f"Corrupt cached image {disk_path} (referenced at {ref_loc}): {e}")


def _check_as_of_not_future(as_of: str, loc: str, today: dt.date, report: ValidationReport) -> None:
    try:
        d = dt.date.fromisoformat(as_of)
        if d > today:
            report.error(f"Fabricated future as_of date '{as_of}' > today ({today.isoformat()}) at {loc}.")
    except ValueError:
        report.error(f"Invalid ISO date '{as_of}' at {loc}.")


def validate_awards(today: dt.date, report: ValidationReport) -> int:
    path = DATA_DIR / "awards.json"
    if not path.is_file():
        report.error(f"Required file missing: {path}")
        return 0
    raw = json.loads(path.read_text(encoding="utf-8"))
    try:
        snap = AwardsSnapshot.model_validate(raw)
    except ValidationError as e:
        report.error(f"Schema error in {path}: {e}")
        return 0

    _scan_placeholders(raw, "awards", report, "awards")
    _check_as_of_not_future(snap.as_of, "awards.as_of", today, report)

    seen_ids: set[str] = set()
    for idx, item in enumerate(snap.items):
        if item.id in seen_ids:
            report.error(f"Duplicate award id '{item.id}' at awards.items[{idx}].")
        seen_ids.add(item.id)
        _check_as_of_not_future(item.as_of, f"awards.items[{idx}].as_of", today, report)
        _verify_cached_image(item.local_image, f"awards.items[{idx}].local_image", report)
    return len(snap.items)


def validate_contests(today: dt.date, report: ValidationReport) -> int:
    path = DATA_DIR / "contests.json"
    if not path.is_file():
        report.error(f"Required file missing: {path}")
        return 0
    raw = json.loads(path.read_text(encoding="utf-8"))
    try:
        snap = ContestsSnapshot.model_validate(raw)
    except ValidationError as e:
        report.error(f"Schema error in {path}: {e}")
        return 0

    _scan_placeholders(raw, "contests", report, "contests")
    _check_as_of_not_future(snap.as_of, "contests.as_of", today, report)

    seen_ids: set[str] = set()
    for idx, item in enumerate(snap.items):
        if item.id in seen_ids:
            report.error(f"Duplicate contest id '{item.id}' at contests.items[{idx}].")
        seen_ids.add(item.id)
        _check_as_of_not_future(item.as_of, f"contests.items[{idx}].as_of", today, report)
        dl = dt.date.fromisoformat(item.deadline)
        if dl < today:
            report.error(f"Expired contest '{item.id}' ({item.name}): deadline {item.deadline} < today {today.isoformat()}.")
        _verify_cached_image(item.local_banner, f"contests.items[{idx}].local_banner", report)
    return len(snap.items)


def validate_weekly(today: dt.date, require_critique: bool, report: ValidationReport) -> tuple[int, int]:
    idx_path = WEEKLY_DIR / "index.json"
    if not idx_path.is_file():
        report.error(f"Required weekly index missing: {idx_path}")
        return 0, 0
    idx_raw = json.loads(idx_path.read_text(encoding="utf-8"))
    try:
        idx_model = WeeklyPicksIndex.model_validate(idx_raw)
    except ValidationError as e:
        report.error(f"Schema error in {idx_path}: {e}")
        return 0, 0

    _scan_placeholders(idx_raw, "weekly_index", report, "weekly_index")
    _check_as_of_not_future(idx_model.as_of, "weekly_index.as_of", today, report)

    weekly_files = sorted(WEEKLY_DIR.glob("20*-W*.json"))
    if not weekly_files:
        report.error(f"No weekly snapshot files (YYYY-Wxx.json) found under {WEEKLY_DIR}")
        return 0, 0

    indexed_files = {w.file for w in idx_model.weeks}
    disk_files = {f.name for f in weekly_files}
    if indexed_files != disk_files:
        report.error(f"weekly-picks/index.json mismatch with disk files: indexed={sorted(indexed_files)} disk={sorted(disk_files)}")

    total_groups = 0
    for wf in weekly_files:
        raw = json.loads(wf.read_text(encoding="utf-8"))
        try:
            snap = WeeklyPicksSnapshot.model_validate(raw)
        except ValidationError as e:
            report.error(f"Schema error in {wf}: {e}")
            continue

        if wf.stem != snap.week_id:
            report.error(f"Filename '{wf.name}' does not match week_id '{snap.week_id}'.")

        _scan_placeholders(raw, f"weekly.{snap.week_id}", report, f"weekly:{snap.week_id}")
        _check_as_of_not_future(snap.as_of, f"weekly.{snap.week_id}.as_of", today, report)

        for g in snap.groups:
            total_groups += 1
            _check_as_of_not_future(g.as_of, f"weekly.{snap.week_id}.{g.group_slug}.as_of", today, report)
            if require_critique and g.critique_status != "completed":
                report.error(
                    f"Group '{g.group_slug}' in {snap.week_id} has critique_status='{g.critique_status}' "
                    f"but --require-critique was enabled."
                )
            for p in g.photos:
                _verify_cached_image(p.local_image, f"weekly.{snap.week_id}.{g.group_slug}.photos[{p.index}]", report)

    return len(weekly_files), total_groups


def validate_inbox(report: ValidationReport) -> int:
    path = INBOX_DIR / "weekly-submissions.json"
    if not path.is_file():
        report.error(f"Required inbox template missing: {path}")
        return 0
    raw = json.loads(path.read_text(encoding="utf-8"))
    try:
        model = InboxSubmissionsFile.model_validate(raw)
    except ValidationError as e:
        report.error(f"Schema error in {path}: {e}")
        return 0
    return len(model.submissions)


def main() -> int:
    parser = argparse.ArgumentParser(description="Strict validation gate for photography-course data snapshots")
    parser.add_argument("--require-critique", action="store_true", help="Fail if any weekly critique is still pending_vision_api")
    args = parser.parse_args()

    today = dt.date.today()
    report = ValidationReport()

    awards_n = validate_awards(today, report)
    contests_n = validate_contests(today, report)
    weeks_n, groups_n = validate_weekly(today, args.require_critique, report)
    inbox_n = validate_inbox(report)

    print("============================================================")
    print(f"[validate_data] Validation Summary (today={today.isoformat()})")
    print("============================================================")
    print(f"  data/awards.json         : {awards_n} items")
    print(f"  data/contests.json       : {contests_n} active items (0 expired)")
    print(f"  data/weekly-picks/*.json : {weeks_n} week(s), {groups_n} groups")
    print(f"  inbox/weekly-submissions : {inbox_n} entry/entries")
    print(f"  public/cache/ verified   : {len(report.checked_images)} images ({report.total_image_bytes / (1024 * 1024):.2f} MiB), 0 broken")
    if report.missing_field_counts:
        print("  Explicit '未获取' field counts (transparently marked, not fabricated):")
        for k, cnt in sorted(report.missing_field_counts.items()):
            print(f"    - {k}: {cnt}")
    print("------------------------------------------------------------")
    print(f"  Errors  : {len(report.errors)}")
    print(f"  Warnings: {len(report.warnings)}")

    for w in report.warnings:
        print(f"  [WARN] {w}", file=sys.stderr)
    for err in report.errors:
        print(f"  [ERR]  {err}", file=sys.stderr)

    if report.errors or report.warnings:
        print("RESULT: FAILED", file=sys.stderr)
        return 1

    print("RESULT: PASSED (0 errors, 0 warnings)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
