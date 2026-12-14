"""Strict Pydantic v2 data contracts & JSON Schema SSOT for 摄影系统学习 v1.0.

Single source of truth shared by fetchers, AI critique script, validator, and Astro frontend.
"""
from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

SCHEMA_VERSION = "1.0.0"
CARD_SCHEMA_VERSION = "1.1.0"
CardSchemaVersion = Literal["1.0.0", "1.1.0"]
MISSING_VALUE = "未获取"

FORBIDDEN_PLACEHOLDERS = {
    "",
    "tbd",
    "todo",
    "n/a",
    "na",
    "null",
    "none",
    "placeholder",
    "lorem",
    "lorem ipsum",
    "dummy",
    "fake",
    "mock",
    "待补充",
    "待定",
    "暂缺",
    "暂无",
    "示例",
    "占位",
}

ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ISO_UTC_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
WEEK_ID_RE = re.compile(r"^\d{4}-W(0[1-9]|[1-4]\d|5[0-3])$")
HTTP_URL_RE = re.compile(r"^https?://[^\s]+$", re.IGNORECASE)

# Locked TRIT-30 v1.0 syllabus: 12 MVP lessons
MVP_LESSON_IDS: tuple[str, ...] = (
    "0-1",
    "1-1",
    "1-2",
    "1-3",
    "2-1",
    "2-2",
    "3-1",
    "3-4",
    "4-1",
    "4-3",
    "5-1",
    "5-3",
)

# Full 40-lesson syllabus (30 required + 10 M6 electives)
ALL_LESSON_IDS: frozenset[str] = frozenset(
    [
        "0-1", "0-2", "0-3",
        "1-1", "1-2", "1-3", "1-4", "1-5",
        "2-1", "2-2", "2-3", "2-4",
        "3-1", "3-2", "3-3", "3-4", "3-5",
        "4-1", "4-2", "4-3", "4-4", "4-5", "4-6", "4-7", "4-8",
        "5-1", "5-2", "5-3", "5-4", "5-5",
        "6-1", "6-2", "6-3", "6-4", "6-5", "6-6", "6-7", "6-8", "6-9", "6-10",
    ]
)

FIXED_GROUPS: tuple[dict[str, str], ...] = (
    {"slug": "landscape", "label_zh": "风光", "label_en": "Landscape"},
    {"slug": "portrait", "label_zh": "人像", "label_en": "Portrait"},
    {"slug": "still_life", "label_zh": "静物", "label_en": "Still Life"},
    {"slug": "street", "label_zh": "街头", "label_en": "Street"},
    {"slug": "photojournalism", "label_zh": "新闻与纪实", "label_en": "Photojournalism / Documentary"},
)

# Locked TRIT-30 7-theme rotation pool for slot 6 (iso_week % 7)
ROTATION_POOL: tuple[dict[str, object], ...] = (
    {"index": 0, "slug": "creative", "label_zh": "创意与观念", "label_en": "Creative & Fine Art", "focus": "多重曝光、合成、抽象、极简与视觉观念"},
    {"index": 1, "slug": "architecture", "label_zh": "建筑与空间", "label_en": "Architecture", "focus": "几何线条、透视畸变控制与光影秩序"},
    {"index": 2, "slug": "wildlife", "label_zh": "自然与生态", "label_en": "Wildlife & Nature", "focus": "动物行为抓拍、长焦压缩与生态叙事"},
    {"index": 3, "slug": "sport", "label_zh": "体育与动感", "label_en": "Sport / Motion", "focus": "高速凝固、追焦摇拍与决定性动态瞬间"},
    {"index": 4, "slug": "film", "label_zh": "胶片", "label_en": "Analog / Film", "focus": "胶卷色彩倾向、颗粒影调与克制快门节奏"},
    {"index": 5, "slug": "aerial", "label_zh": "航拍", "label_en": "Aerial / Drone", "focus": "上帝视角抽象构图、地形纹理与高空光影"},
    {"index": 6, "slug": "macro", "label_zh": "微距", "label_en": "Macro", "focus": "极浅景深控制、微观纹理与近距布光"},
)

ROTATION_BY_SLUG: dict[str, dict[str, object]] = {str(item["slug"]): item for item in ROTATION_POOL}
FIXED_SLUGS: frozenset[str] = frozenset(g["slug"] for g in FIXED_GROUPS)
ALL_GROUP_SLUGS: frozenset[str] = FIXED_SLUGS | frozenset(ROTATION_BY_SLUG.keys())

# Deterministic mapping from category/group slug to 12-lesson MVP IDs so v1.0 site links never 404
CATEGORY_MVP_LESSONS: dict[str, list[str]] = {
    "landscape": ["4-3", "2-1", "3-1"],
    "portrait": ["4-1", "3-4", "1-3"],
    "still_life": ["3-4", "2-1", "5-3"],
    "street": ["2-2", "1-3", "3-1"],
    "photojournalism": ["0-1", "2-2", "1-2"],
    "creative": ["0-1", "2-1", "5-3"],
    "architecture": ["2-2", "2-1", "1-2"],
    "wildlife": ["1-3", "1-1", "3-1"],
    "sport": ["1-1", "1-3", "2-2"],
    "film": ["1-2", "3-1", "5-3"],
    "aerial": ["2-2", "2-1", "4-3"],
    "macro": ["1-3", "3-1", "2-1"],
    "新闻与纪实": ["0-1", "2-2", "1-2"],
    "风光": ["4-3", "2-1", "3-1"],
    "人像": ["4-1", "3-4", "1-3"],
    "街头": ["2-2", "1-3", "3-1"],
    "静物与商业": ["3-4", "2-1", "5-3"],
    "建筑与空间": ["2-2", "2-1", "1-2"],
    "创意与观念": ["0-1", "2-1", "5-3"],
    "自然与生态": ["1-3", "4-3", "3-1"],
    "体育与动感": ["1-1", "1-3", "2-2"],
    "旅行与人文": ["2-1", "3-1", "4-1"],
    "综合": ["0-1", "1-1", "2-1"],
}


def get_rotation_theme(iso_week: int, override_slug: Optional[str] = None) -> dict[str, object]:
    """Compute slot-6 theme from iso_week % 7, with optional manual override."""
    idx = iso_week % 7
    default_theme = ROTATION_POOL[idx]
    if override_slug:
        if override_slug not in ROTATION_BY_SLUG:
            valid = ", ".join(ROTATION_BY_SLUG.keys())
            raise ValueError(f"Invalid sixth_theme_override '{override_slug}'. Must be one of: {valid}")
        active = ROTATION_BY_SLUG[override_slug]
        return {
            "formula": "iso_week % 7",
            "rotation_index": idx,
            "default_slot6_slug": default_theme["slug"],
            "default_slot6_label_zh": default_theme["label_zh"],
            "active_slot6_slug": active["slug"],
            "active_slot6_label_zh": active["label_zh"],
            "overridden": active["slug"] != default_theme["slug"],
        }
    return {
        "formula": "iso_week % 7",
        "rotation_index": idx,
        "default_slot6_slug": default_theme["slug"],
        "default_slot6_label_zh": default_theme["label_zh"],
        "active_slot6_slug": default_theme["slug"],
        "active_slot6_label_zh": default_theme["label_zh"],
        "overridden": False,
    }


def _check_non_placeholder(value: str, field_name: str, allow_missing_token: bool = True) -> str:
    stripped = value.strip()
    if not stripped:
        raise ValueError(f"Field '{field_name}' must not be empty; use '{MISSING_VALUE}' if unavailable.")
    if stripped == MISSING_VALUE:
        if not allow_missing_token:
            raise ValueError(f"Required field '{field_name}' cannot be '{MISSING_VALUE}'.")
        return stripped
    if stripped.lower() in FORBIDDEN_PLACEHOLDERS:
        raise ValueError(f"Field '{field_name}' contains forbidden placeholder '{stripped}'.")
    return stripped


def _check_iso_date(value: str, field_name: str) -> str:
    if not ISO_DATE_RE.match(value):
        raise ValueError(f"Field '{field_name}' must be YYYY-MM-DD, got '{value}'.")
    dt.date.fromisoformat(value)
    return value


def _check_iso_utc(value: str, field_name: str) -> str:
    if not ISO_UTC_RE.match(value):
        raise ValueError(f"Field '{field_name}' must be YYYY-MM-DDTHH:MM:SSZ, got '{value}'.")
    dt.datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    return value


def _check_http_url(value: str, field_name: str, allow_missing_token: bool = False) -> str:
    stripped = value.strip()
    if allow_missing_token and stripped == MISSING_VALUE:
        return stripped
    if not HTTP_URL_RE.match(stripped):
        raise ValueError(f"Field '{field_name}' must be a valid http(s) URL, got '{value}'.")
    return stripped


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class BilingualCard(StrictModel):
    # Legacy snapshots still load. The data validator requires all four fields
    # on the current snapshots, and the publishers populate them together.
    title_zh: Optional[str] = None
    title_en: Optional[str] = None
    summary_zh: Optional[str] = None
    summary_en: Optional[str] = None


class ImageDimensions(StrictModel):
    width: Optional[int] = Field(default=None, ge=1)
    height: Optional[int] = Field(default=None, ge=1)


class ImageReview(StrictModel):
    image_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    cache_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    evidence_url: str
    evidence_kind: Literal["official_award", "community_award", "community_popular"]
    evidence_label: Optional[str] = None
    likes: Optional[int] = Field(default=None, ge=0)
    reviewed_as_of: str

    @field_validator("evidence_url")
    @classmethod
    def _v_evidence_url(cls, v: str) -> str:
        return _check_http_url(v, "evidence_url")

    @field_validator("reviewed_as_of")
    @classmethod
    def _v_reviewed_date(cls, v: str) -> str:
        return _check_iso_date(v, "reviewed_as_of")


SourcePriority = Literal["P1", "P2", "P3", "P4"]


class SourceStatusEntry(StrictModel):
    source_key: str
    source_name: str
    status: Literal["ok", "partial", "unavailable"]
    fetched_count: int = Field(ge=0)
    source_url: str
    note: str = ""

    @field_validator("source_url")
    @classmethod
    def _v_url(cls, v: str) -> str:
        return _check_http_url(v, "source_url")


# ---------------------------------------------------------------------------
# Module A: Global Photography Awards (data/awards.json)
# ---------------------------------------------------------------------------

class AwardItem(BilingualCard, ImageDimensions):
    id: str = Field(min_length=3, max_length=120)
    contest_key: Literal[
        "pulitzer", "wpp", "poyi", "smith", "swpa", "ipa", "lensculture",
        "loba", "taylor-wessing", "aap", "wpy", "natgeo", "siena", "huasai",
        "cpa", "xmage",
    ]
    contest_name: str
    contest_name_zh: str
    year: int = Field(ge=2000, le=2035)
    category: str
    category_raw: str
    tags: list[str] = Field(min_length=1)
    award_level: str
    title: str
    photographer: str
    country: str
    official_caption: str
    summary_zh: str
    craft_highlights: list[str] = Field(default_factory=list)
    analysis_status: Literal["completed", "pending_vision_api"]
    related_lesson_ids: list[str] = Field(min_length=1)
    cover_url: str
    local_image: str
    image_width: Optional[int] = Field(default=None, ge=1)
    image_height: Optional[int] = Field(default=None, ge=1)
    source_priority: Optional[Literal["P1", "P2"]] = None
    quality: Optional[ImageReview] = None
    official_url: str
    source: str
    source_url: str
    as_of: str

    @field_validator("contest_name", "contest_name_zh", "category", "category_raw", "award_level", "title", "photographer", "source")
    @classmethod
    def _v_required_text(cls, v: str, info) -> str:
        return _check_non_placeholder(v, info.field_name, allow_missing_token=False)

    @field_validator("country", "official_caption", "summary_zh")
    @classmethod
    def _v_optional_missing_text(cls, v: str, info) -> str:
        return _check_non_placeholder(v, info.field_name, allow_missing_token=True)

    @field_validator("official_url", "source_url")
    @classmethod
    def _v_urls(cls, v: str, info) -> str:
        return _check_http_url(v, info.field_name)

    @field_validator("cover_url")
    @classmethod
    def _v_cover_url(cls, v: str) -> str:
        return _check_http_url(v, "cover_url", allow_missing_token=True)

    @field_validator("local_image")
    @classmethod
    def _v_local_img(cls, v: str) -> str:
        if v == MISSING_VALUE:
            return v
        if not v.startswith("/cache/awards/"):
            raise ValueError(f"Award local_image must start with '/cache/awards/' or be '{MISSING_VALUE}', got '{v}'.")
        return v

    @field_validator("as_of")
    @classmethod
    def _v_as_of(cls, v: str) -> str:
        return _check_iso_date(v, "as_of")

    @field_validator("related_lesson_ids")
    @classmethod
    def _v_lessons(cls, v: list[str]) -> list[str]:
        invalid = [lid for lid in v if lid not in ALL_LESSON_IDS]
        if invalid:
            raise ValueError(f"Unknown related_lesson_ids: {invalid}")
        return v

    @model_validator(mode="after")
    def _v_analysis_consistency(self) -> "AwardItem":
        if self.analysis_status == "completed":
            if self.summary_zh == MISSING_VALUE or len(self.summary_zh) < 20:
                raise ValueError("Award with analysis_status='completed' must have substantive summary_zh.")
            if len(self.craft_highlights) < 3:
                raise ValueError("Award with analysis_status='completed' must have at least 3 craft_highlights.")
        else:
            if self.craft_highlights:
                raise ValueError("Award with analysis_status='pending_vision_api' must have empty craft_highlights.")
        return self


class AwardsAvailableFilters(StrictModel):
    contests: list[str]
    categories: list[str]
    years: list[int]


class AwardsSnapshot(StrictModel):
    schema_version: CardSchemaVersion = CARD_SCHEMA_VERSION
    module: Literal["awards"] = "awards"
    as_of: str
    generated_at: str
    copyright_notice: str
    source_status: list[SourceStatusEntry] = Field(min_length=1)
    available_filters: AwardsAvailableFilters
    items: list[AwardItem] = Field(min_length=1)

    @field_validator("as_of")
    @classmethod
    def _v_as_of(cls, v: str) -> str:
        return _check_iso_date(v, "as_of")

    @field_validator("generated_at")
    @classmethod
    def _v_gen(cls, v: str) -> str:
        return _check_iso_utc(v, "generated_at")


# ---------------------------------------------------------------------------
# Module B: Ongoing Contests (data/contests.json)
# ---------------------------------------------------------------------------

class ContestItem(BilingualCard, ImageDimensions):
    id: str = Field(min_length=3, max_length=120)
    name: str
    organizer: str
    region: Literal["国际", "国内"]
    categories: list[str] = Field(min_length=1)
    deadline: str
    days_remaining: int = Field(ge=0)
    fee_type: Literal["free", "paid", "mixed", "unknown"]
    entry_fee: str
    level: Literal["新手友好", "进阶", "专业", "未获取"]
    prize_summary: str
    eligibility: str
    official_url: str
    banner_url: str
    local_banner: str
    source: str
    source_url: str
    as_of: str

    @field_validator("name", "source")
    @classmethod
    def _v_req(cls, v: str, info) -> str:
        return _check_non_placeholder(v, info.field_name, allow_missing_token=False)

    @field_validator("organizer", "entry_fee", "prize_summary", "eligibility")
    @classmethod
    def _v_may_missing(cls, v: str, info) -> str:
        return _check_non_placeholder(v, info.field_name, allow_missing_token=True)

    @field_validator("deadline", "as_of")
    @classmethod
    def _v_dates(cls, v: str, info) -> str:
        return _check_iso_date(v, info.field_name)

    @field_validator("official_url", "source_url")
    @classmethod
    def _v_urls(cls, v: str, info) -> str:
        return _check_http_url(v, info.field_name)

    @field_validator("banner_url")
    @classmethod
    def _v_banner_url(cls, v: str) -> str:
        return _check_http_url(v, "banner_url", allow_missing_token=True)

    @field_validator("local_banner")
    @classmethod
    def _v_local_banner(cls, v: str) -> str:
        if v == MISSING_VALUE:
            return v
        if not v.startswith("/cache/contests/"):
            raise ValueError(f"Contest local_banner must start with '/cache/contests/' or be '{MISSING_VALUE}', got '{v}'.")
        return v

    @model_validator(mode="after")
    def _v_deadline_not_expired(self) -> "ContestItem":
        dl = dt.date.fromisoformat(self.deadline)
        as_of_d = dt.date.fromisoformat(self.as_of)
        if dl < as_of_d:
            raise ValueError(f"Expired contest '{self.id}': deadline {self.deadline} < as_of {self.as_of}.")
        expected_days = (dl - as_of_d).days
        if self.days_remaining != expected_days:
            raise ValueError(
                f"Contest '{self.id}' days_remaining={self.days_remaining} != (deadline-as_of)={expected_days}."
            )
        if self.fee_type == "unknown" and self.entry_fee != MISSING_VALUE:
            raise ValueError(f"Contest '{self.id}': fee_type='unknown' requires entry_fee='{MISSING_VALUE}'.")
        return self


class ContestsSnapshot(StrictModel):
    schema_version: CardSchemaVersion = CARD_SCHEMA_VERSION
    module: Literal["contests"] = "contests"
    as_of: str
    generated_at: str
    disclaimer: str
    expired_filtered_count: int = Field(ge=0)
    source_status: list[SourceStatusEntry] = Field(min_length=1)
    items: list[ContestItem] = Field(min_length=1)

    @field_validator("as_of")
    @classmethod
    def _v_as_of(cls, v: str) -> str:
        return _check_iso_date(v, "as_of")

    @field_validator("generated_at")
    @classmethod
    def _v_gen(cls, v: str) -> str:
        return _check_iso_utc(v, "generated_at")


# ---------------------------------------------------------------------------
# Module C: Weekly Picks (data/weekly-picks/YYYY-Wxx.json)
# ---------------------------------------------------------------------------

class SeriesPhoto(BilingualCard):
    index: int = Field(ge=1, le=12)
    title: str
    caption: str
    original_url: str
    local_image: str
    width: int = Field(ge=1)
    height: int = Field(ge=1)
    exif: str = MISSING_VALUE
    photographer: Optional[str] = None
    award_id: Optional[str] = None
    source_priority: Optional[SourcePriority] = None
    quality: Optional[ImageReview] = None

    @field_validator("title", "caption", "exif")
    @classmethod
    def _v_text(cls, v: str, info) -> str:
        return _check_non_placeholder(v, info.field_name, allow_missing_token=True)

    @field_validator("original_url")
    @classmethod
    def _v_orig(cls, v: str) -> str:
        # Allow local inbox file path indicator for manual submissions, or http(s) URL
        if v.startswith("inbox/") or HTTP_URL_RE.match(v) or v == MISSING_VALUE:
            return v
        raise ValueError(f"Photo original_url must be http(s) URL, inbox/... path, or '{MISSING_VALUE}', got '{v}'.")

    @field_validator("local_image")
    @classmethod
    def _v_local(cls, v: str) -> str:
        if not v.startswith("/cache/weekly/"):
            raise ValueError(f"Weekly photo local_image must start with '/cache/weekly/', got '{v}'.")
        return v


class FiveDimCritique(StrictModel):
    narrative_and_theme: str = Field(description="维度1：组图叙事与主题（起承转合与成立原因）")
    camera_and_composition: str = Field(description="维度2：机位与构图拆解（焦段透视、机位高低、引导线、前景/留白）")
    lighting_and_tone: str = Field(description="维度3：光线与影调分析（光向/光质/光比、高光阴影控制）")
    exposure_and_prep_logic: str = Field(description="维度4：参数逻辑与前期准备（快门/光圈/焦段选择逻辑与时机把控）")
    post_and_takeaway: str = Field(description="维度5：后期色彩与小白可学一招（色调倾向 + 可模仿动作）")
    actionable_tip_for_beginner: str = Field(description="一句话可执行实操动作（明天就能照着拍）")

    @field_validator(
        "narrative_and_theme",
        "camera_and_composition",
        "lighting_and_tone",
        "exposure_and_prep_logic",
        "post_and_takeaway",
        "actionable_tip_for_beginner",
    )
    @classmethod
    def _v_dim(cls, v: str, info) -> str:
        return _check_non_placeholder(v, info.field_name, allow_missing_token=True)


class RotationPoolEntry(StrictModel):
    index: int = Field(ge=0, le=6)
    slug: str
    label_zh: str
    label_en: str
    focus: str


class RotationMeta(StrictModel):
    formula: Literal["iso_week % 7"] = "iso_week % 7"
    rotation_index: int = Field(ge=0, le=6)
    default_slot6_slug: str
    default_slot6_label_zh: str
    active_slot6_slug: str
    active_slot6_label_zh: str
    overridden: bool
    override_reason: Optional[str] = None
    pool: list[RotationPoolEntry] = Field(min_length=7, max_length=7)


class WeeklyGroupSeries(BilingualCard):
    slot: int = Field(ge=1, le=6)
    is_rotating_slot: bool
    group_slug: str
    group_label_zh: str
    group_label_en: str
    track: Literal["inbox_manual", "public_auto"]
    series_id: str
    series_title: str
    photographer: str
    platform: str
    summary: str
    photos: list[SeriesPhoto] = Field(min_length=3, max_length=9)
    source_priority: Optional[SourcePriority] = None
    critique_status: Literal["completed", "pending_vision_api"]
    critique_model: str
    critique_generated_at: str
    critique_note: str
    critique: FiveDimCritique
    related_lesson_ids: list[str] = Field(min_length=1)
    source: str
    source_url: str
    as_of: str

    @field_validator("group_slug")
    @classmethod
    def _v_slug(cls, v: str) -> str:
        if v not in ALL_GROUP_SLUGS:
            raise ValueError(f"Unknown group_slug '{v}'.")
        return v

    @field_validator("series_id", "series_title", "platform", "source")
    @classmethod
    def _v_req(cls, v: str, info) -> str:
        return _check_non_placeholder(v, info.field_name, allow_missing_token=False)

    @field_validator("photographer", "summary", "critique_model", "critique_generated_at", "critique_note")
    @classmethod
    def _v_may_missing(cls, v: str, info) -> str:
        return _check_non_placeholder(v, info.field_name, allow_missing_token=True)

    @field_validator("source_url")
    @classmethod
    def _v_surl(cls, v: str) -> str:
        return _check_http_url(v, "source_url")

    @field_validator("as_of")
    @classmethod
    def _v_as_of(cls, v: str) -> str:
        return _check_iso_date(v, "as_of")

    @field_validator("related_lesson_ids")
    @classmethod
    def _v_lessons(cls, v: list[str]) -> list[str]:
        invalid = [lid for lid in v if lid not in ALL_LESSON_IDS]
        if invalid:
            raise ValueError(f"Unknown related_lesson_ids: {invalid}")
        return v

    @model_validator(mode="after")
    def _v_critique_state(self) -> "WeeklyGroupSeries":
        dims = [
            self.critique.narrative_and_theme,
            self.critique.camera_and_composition,
            self.critique.lighting_and_tone,
            self.critique.exposure_and_prep_logic,
            self.critique.post_and_takeaway,
            self.critique.actionable_tip_for_beginner,
        ]
        if self.critique_status == "completed":
            if any(d == MISSING_VALUE or len(d) < 15 for d in dims):
                raise ValueError(f"Group '{self.group_slug}' has critique_status='completed' but incomplete critique.")
            if self.critique_model == MISSING_VALUE:
                raise ValueError(f"Group '{self.group_slug}' completed critique must specify critique_model.")
            _check_iso_utc(self.critique_generated_at, "critique_generated_at")
        else:
            if any(d != MISSING_VALUE for d in dims):
                raise ValueError(
                    f"Group '{self.group_slug}' has critique_status='pending_vision_api'; all critique dimensions must be '{MISSING_VALUE}'."
                )
        return self


class WeeklyPicksSnapshot(StrictModel):
    schema_version: CardSchemaVersion = CARD_SCHEMA_VERSION
    module: Literal["weekly_picks"] = "weekly_picks"
    week_id: str
    iso_year: int = Field(ge=2024, le=2035)
    iso_week: int = Field(ge=1, le=53)
    as_of: str
    generated_at: str
    copyright_notice: str
    rotation: RotationMeta
    source_status: list[SourceStatusEntry] = Field(min_length=1)
    groups: list[WeeklyGroupSeries] = Field(min_length=6, max_length=6)

    @field_validator("week_id")
    @classmethod
    def _v_week(cls, v: str) -> str:
        if not WEEK_ID_RE.match(v):
            raise ValueError(f"Invalid week_id '{v}', expected YYYY-Wxx.")
        return v

    @field_validator("as_of")
    @classmethod
    def _v_as_of(cls, v: str) -> str:
        return _check_iso_date(v, "as_of")

    @field_validator("generated_at")
    @classmethod
    def _v_gen(cls, v: str) -> str:
        return _check_iso_utc(v, "generated_at")

    @model_validator(mode="after")
    def _v_groups_layout(self) -> "WeeklyPicksSnapshot":
        expected_week_id = f"{self.iso_year}-W{self.iso_week:02d}"
        if self.week_id != expected_week_id:
            raise ValueError(f"week_id '{self.week_id}' does not match iso_year/iso_week '{expected_week_id}'.")
        expected_idx = self.iso_week % 7
        if self.rotation.rotation_index != expected_idx:
            raise ValueError(
                f"rotation.rotation_index={self.rotation.rotation_index} != iso_week % 7 ({expected_idx})."
            )
        expected_fixed = [g["slug"] for g in FIXED_GROUPS]
        actual_slots = [g.slot for g in self.groups]
        if actual_slots != [1, 2, 3, 4, 5, 6]:
            raise ValueError(f"Weekly groups must have slots [1,2,3,4,5,6], got {actual_slots}.")
        actual_fixed = [g.group_slug for g in self.groups[:5]]
        if actual_fixed != expected_fixed:
            raise ValueError(f"First 5 groups must be {expected_fixed}, got {actual_fixed}.")
        slot6 = self.groups[5]
        if not slot6.is_rotating_slot:
            raise ValueError("Slot 6 must have is_rotating_slot=True.")
        if slot6.group_slug != self.rotation.active_slot6_slug:
            raise ValueError(
                f"Slot 6 group_slug '{slot6.group_slug}' != rotation.active_slot6_slug '{self.rotation.active_slot6_slug}'."
            )
        return self


class WeeklyPicksIndexEntry(StrictModel):
    week_id: str
    file: str
    as_of: str
    slot6_slug: str
    slot6_label_zh: str
    completed_critiques: int = Field(ge=0, le=6)
    total_groups: int = Field(ge=6, le=6)


class WeeklyPicksIndex(StrictModel):
    schema_version: Literal["1.0.0"] = SCHEMA_VERSION
    module: Literal["weekly_picks_index"] = "weekly_picks_index"
    as_of: str
    generated_at: str
    latest_week: str
    weeks: list[WeeklyPicksIndexEntry] = Field(min_length=1)


class ColumnItem(BilingualCard, ImageDimensions):
    id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{2,119}$")
    author_or_source: str = Field(min_length=1)
    category: Literal["专题策展", "大师访谈", "摄影书评", "实战教程", "获奖解析"]
    cover: str = Field(pattern=r"^/cache/columns/[a-z0-9-]+\.jpg$")
    cover_url: str
    related_lesson_ids: list[str] = Field(min_length=1)
    original_url: str
    source: str = Field(min_length=1)
    source_url: str
    as_of: str

    @field_validator("original_url", "source_url", "cover_url")
    @classmethod
    def _v_urls(cls, v: str, info) -> str:
        return _check_http_url(v, info.field_name)

    @field_validator("as_of")
    @classmethod
    def _v_as_of(cls, v: str) -> str:
        return _check_iso_date(v, "as_of")

    @field_validator("related_lesson_ids")
    @classmethod
    def _v_lessons(cls, v: list[str]) -> list[str]:
        if set(v) - ALL_LESSON_IDS:
            raise ValueError("Unknown related_lesson_ids")
        return v


class ColumnsSnapshot(StrictModel):
    schema_version: Literal["1.1.0"] = CARD_SCHEMA_VERSION
    module: Literal["columns"] = "columns"
    as_of: str
    generated_at: str
    copyright_notice: str
    source_status: list[SourceStatusEntry] = Field(min_length=1)
    items: list[ColumnItem] = Field(min_length=1)

    @field_validator("as_of")
    @classmethod
    def _v_as_of(cls, v: str) -> str:
        return _check_iso_date(v, "as_of")

    @field_validator("generated_at")
    @classmethod
    def _v_generated(cls, v: str) -> str:
        return _check_iso_utc(v, "generated_at")


# ---------------------------------------------------------------------------
# Inbox Submission Template (inbox/weekly-submissions.json)
# ---------------------------------------------------------------------------

class InboxSubmissionItem(StrictModel):
    group_slug: str
    platform: Literal["小红书", "抖音", "其他人工投喂"]
    series_title: str
    photographer: str
    source_url: str
    notes: str = ""
    local_images: list[str] = Field(min_length=3, max_length=9)
    status: Literal["ready", "template_example", "consumed", "disabled"]

    @field_validator("group_slug")
    @classmethod
    def _v_slug(cls, v: str) -> str:
        if v not in ALL_GROUP_SLUGS:
            raise ValueError(f"Unknown inbox group_slug '{v}'. Allowed: {sorted(ALL_GROUP_SLUGS)}")
        return v

    @field_validator("source_url")
    @classmethod
    def _v_url(cls, v: str) -> str:
        return _check_http_url(v, "source_url")


class InboxSubmissionsFile(StrictModel):
    schema_version: Literal["1.0.0"] = SCHEMA_VERSION
    week_id: str
    sixth_theme_override: Optional[str] = None
    override_reason: Optional[str] = None
    instructions: str
    submissions: list[InboxSubmissionItem] = Field(default_factory=list)

    @field_validator("week_id")
    @classmethod
    def _v_week(cls, v: str) -> str:
        if not WEEK_ID_RE.match(v):
            raise ValueError(f"Invalid inbox week_id '{v}', expected YYYY-Wxx.")
        return v

    @field_validator("sixth_theme_override")
    @classmethod
    def _v_override(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v not in ROTATION_BY_SLUG:
            raise ValueError(f"Invalid sixth_theme_override '{v}'. Must be one of {list(ROTATION_BY_SLUG.keys())}.")
        return v


def export_json_schemas(schema_dir: Path) -> list[Path]:
    """Generate formal JSON Schema (.schema.json) files from Pydantic models."""
    schema_dir.mkdir(parents=True, exist_ok=True)
    targets = [
        ("awards.schema.json", AwardsSnapshot),
        ("contests.schema.json", ContestsSnapshot),
        ("columns.schema.json", ColumnsSnapshot),
        ("weekly-picks.schema.json", WeeklyPicksSnapshot),
        ("weekly-picks-index.schema.json", WeeklyPicksIndex),
        ("inbox-submissions.schema.json", InboxSubmissionsFile),
    ]
    written: list[Path] = []
    for filename, model in targets:
        out = schema_dir / filename
        schema = model.model_json_schema()
        schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
        out.write_text(json.dumps(schema, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        written.append(out)
    return written


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    files = export_json_schemas(root / "data" / "schemas")
    print(f"Exported {len(files)} JSON Schema files:")
    for f in files:
        print(f"  - {f.relative_to(root)}")
