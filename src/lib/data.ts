import fs from 'node:fs';
import path from 'node:path';

export interface SourceStatus {
  source_key: string;
  source_name: string;
  status: string;
  fetched_count: number;
  source_url: string;
  note: string;
}

export interface AwardItem {
  id: string;
  contest_key: string;
  contest_name: string;
  contest_name_zh: string;
  year: number;
  category: string;
  category_raw: string;
  tags: string[];
  award_level: string;
  title: string;
  photographer: string;
  country: string;
  official_caption: string;
  summary_zh: string;
  craft_highlights: string[];
  analysis_status: 'completed' | 'pending_vision_api' | string;
  related_lesson_ids: string[];
  cover_url: string;
  local_image: string;
  image_width: number | null;
  image_height: number | null;
  official_url: string;
  source: string;
  source_url: string;
  as_of: string;
}

export interface AwardsSnapshot {
  schema_version: string;
  module: string;
  as_of: string;
  generated_at: string;
  copyright_notice: string;
  source_status: SourceStatus[];
  available_filters: {
    contests: string[];
    categories: string[];
    years: number[];
  };
  items: AwardItem[];
}

export interface ContestItem {
  id: string;
  name: string;
  organizer: string;
  region: string;
  categories: string[];
  deadline: string;
  days_remaining: number;
  fee_type: 'free' | 'paid' | 'mixed' | 'unknown' | string;
  entry_fee: string;
  level: string;
  prize_summary: string;
  eligibility: string;
  official_url: string;
  banner_url: string;
  local_banner: string;
  source: string;
  source_url: string;
  as_of: string;
}

export interface ContestsSnapshot {
  schema_version: string;
  module: string;
  as_of: string;
  generated_at: string;
  disclaimer: string;
  expired_filtered_count: number;
  source_status: SourceStatus[];
  items: ContestItem[];
}

export interface WeeklyPhoto {
  index: number;
  title: string;
  caption: string;
  original_url: string;
  local_image: string;
  width: number | null;
  height: number | null;
  exif: string;
}

export interface WeeklyCritique {
  narrative_and_theme: string;
  camera_and_composition: string;
  lighting_and_tone: string;
  exposure_and_prep_logic: string;
  post_and_takeaway: string;
  actionable_tip_for_beginner: string;
}

export interface WeeklyGroup {
  slot: number;
  is_rotating_slot: boolean;
  group_slug: string;
  group_label_zh: string;
  group_label_en: string;
  track: 'inbox_manual' | 'public_auto' | string;
  series_id: string;
  series_title: string;
  photographer: string;
  platform: string;
  summary: string;
  photos: WeeklyPhoto[];
  critique_status: 'completed' | 'pending_vision_api' | string;
  critique_model: string;
  critique_generated_at: string;
  critique_note: string;
  critique: WeeklyCritique;
  related_lesson_ids: string[];
  source: string;
  source_url: string;
  as_of: string;
}

export interface RotationPoolItem {
  index: number;
  slug: string;
  label_zh: string;
  label_en: string;
  focus: string;
}

export interface WeeklySnapshot {
  schema_version: string;
  module: string;
  week_id: string;
  iso_year: number;
  iso_week: number;
  as_of: string;
  generated_at: string;
  copyright_notice: string;
  rotation: {
    formula: string;
    rotation_index: number;
    default_slot6_slug: string;
    default_slot6_label_zh: string;
    active_slot6_slug: string;
    active_slot6_label_zh: string;
    overridden: boolean;
    override_reason: string | null;
    pool: RotationPoolItem[];
  };
  source_status: SourceStatus[];
  groups: WeeklyGroup[];
}

export interface WeeklyIndex {
  schema_version: string;
  module: string;
  as_of: string;
  generated_at: string;
  latest_week: string;
  weeks: Array<{
    week_id: string;
    file: string;
    as_of: string;
    slot6_slug: string;
    slot6_label_zh: string;
    completed_critiques: number;
    total_groups: number;
  }>;
}

const DATA_ROOT = path.resolve(process.cwd(), 'data');

function readJsonSafe<T>(filePath: string, fallback: T): T {
  try {
    if (!fs.existsSync(filePath)) return fallback;
    const raw = fs.readFileSync(filePath, 'utf-8');
    return JSON.parse(raw) as T;
  } catch {
    return fallback;
  }
}

export function decodeHtmlEntities(input: string): string {
  if (!input) return '';
  return input
    .replace(/&#(\d+);/g, (_, dec) => String.fromCodePoint(Number(dec)))
    .replace(/&#x([0-9a-fA-F]+);/g, (_, hex) => String.fromCodePoint(parseInt(hex, 16)))
    .replace(/&amp;/g, '&')
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"')
    .replace(/&apos;/g, "'")
    .replace(/&nbsp;/g, ' ')
    .replace(/&hellip;/g, '…')
    .replace(/&mdash;/g, '—')
    .replace(/&ndash;/g, '–');
}

export function loadAwards(): AwardsSnapshot {
  return readJsonSafe<AwardsSnapshot>(path.join(DATA_ROOT, 'awards.json'), {
    schema_version: '1.0.0',
    module: 'awards',
    as_of: '未获取',
    generated_at: '',
    copyright_notice: '仅限个人私有学习与技法拆解使用，图片版权归原作者及赛事方所有。',
    source_status: [],
    available_filters: { contests: [], categories: [], years: [] },
    items: [],
  });
}

export function loadContests(): ContestsSnapshot {
  const data = readJsonSafe<ContestsSnapshot>(path.join(DATA_ROOT, 'contests.json'), {
    schema_version: '1.0.0',
    module: 'contests',
    as_of: '未获取',
    generated_at: '',
    disclaimer: '赛事规则、报名费与截稿日期可能由主办方临时调整，投稿前请务必以赛事官方最新简章为准。',
    expired_filtered_count: 0,
    source_status: [],
    items: [],
  });

  // Defensive build-time filter: never render expired items relative to snapshot date
  const refDate = data.as_of && /^\d{4}-\d{2}-\d{2}$/.test(data.as_of) ? data.as_of : '';
  const filtered = refDate
    ? data.items.filter((item) => item.deadline >= refDate)
    : data.items;
  filtered.sort((a, b) => a.days_remaining - b.days_remaining);
  return { ...data, items: filtered };
}

export function loadWeeklyIndex(): WeeklyIndex {
  return readJsonSafe<WeeklyIndex>(path.join(DATA_ROOT, 'weekly-picks', 'index.json'), {
    schema_version: '1.0.0',
    module: 'weekly_picks_index',
    as_of: '未获取',
    generated_at: '',
    latest_week: '',
    weeks: [],
  });
}

export function loadWeeklySnapshot(weekId: string): WeeklySnapshot | null {
  if (!weekId) return null;
  const p = path.join(DATA_ROOT, 'weekly-picks', `${weekId}.json`);
  if (!fs.existsSync(p)) return null;
  return readJsonSafe<WeeklySnapshot | null>(p, null);
}

export function getGlobalAsOf(): string {
  const dates = [
    loadAwards().as_of,
    loadContests().as_of,
    loadWeeklyIndex().as_of,
  ].filter((d) => /^\d{4}-\d{2}-\d{2}$/.test(d));
  if (dates.length === 0) return '2026-12-12';
  return dates.sort().reverse()[0];
}
