"""Multimodal LLM 5-dimensional photography critique engine.

Supports:
- `--target weekly` (default): Generates 5-dimensional structured critique + beginner actionable tip
  + `related_lesson_ids` for each group in `data/weekly-picks/<week>.json` using actual locally cached images.
- `--target awards`: Generates Chinese `summary_zh` + 3 `craft_highlights` + `related_lesson_ids`
  for `data/awards.json`.

Strict No-Fabrication Policy:
- Requires an explicit multimodal vision API key (`VISION_API_KEY`, `OPENAI_API_KEY`,
  `OPENROUTER_API_KEY`, or `DASHSCOPE_API_KEY`).
- In environments without a multimodal vision API key, prints a clear actionable error message
  and exits with exit code 2 WITHOUT modifying any JSON file or fabricating fake critiques.
- Supports `--dry-run` to validate cached image loading, base64 payload encoding, and prompt assembly
  without making network calls (exits 0).
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import sys
from pathlib import Path
from typing import Optional

from openai import OpenAI
from pydantic import BaseModel, Field

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import DATA_DIR, PUBLIC_DIR, WEEKLY_DIR, utc_now_iso, write_json_atomic
from contracts import (
    ALL_LESSON_IDS,
    AwardsSnapshot,
    FiveDimCritique,
    MVP_LESSON_IDS,
    WeeklyPicksIndex,
    WeeklyPicksSnapshot,
)

SUPPORTED_VISION_KEY_ENVS = (
    ("VISION_API_KEY", None, None),
    ("OPENAI_API_KEY", "https://api.openai.com/v1", "gpt-4o-mini"),
    ("OPENROUTER_API_KEY", "https://openrouter.ai/api/v1", "openai/gpt-4o-mini"),
    ("DASHSCOPE_API_KEY", "https://dashscope.aliyuncs.com/compatible-mode/v1", "qwen-vl-max"),
)

LESSON_CATALOG_SUMMARY = """
可选课程 ID（优先从以下 12 课 MVP 中挑选 2-4 节最相关的）：
- 0-1: 好照片三原则与系统学习地图
- 1-1: 曝光三角底层逻辑（光圈/快门/ISO）
- 1-2: 测光模式、曝光补偿与直方图
- 1-3: 对焦系统与景深控制
- 2-1: 经典构图法则与视觉引导
- 2-2: 机位高度、角度与透视控制
- 3-1: 自然光六要素与时间美学
- 3-4: 经典人像灯位图解与三点布光
- 4-1: 人像前期策划与自然光实战
- 4-3: 风光踩点规划与基础实战
- 5-1: 选片管理与 RAW 基础工作流
- 5-3: 色彩科学与风格化调色思路
""".strip()


class WeeklyCritiqueLLMOutput(BaseModel):
    narrative_and_theme: str = Field(min_length=30)
    camera_and_composition: str = Field(min_length=30)
    lighting_and_tone: str = Field(min_length=30)
    exposure_and_prep_logic: str = Field(min_length=30)
    post_and_takeaway: str = Field(min_length=30)
    actionable_tip_for_beginner: str = Field(min_length=15)
    related_lesson_ids: list[str] = Field(min_length=2, max_length=4)


class AwardAnalysisLLMOutput(BaseModel):
    summary_zh: str = Field(min_length=30)
    craft_highlights: list[str] = Field(min_length=3, max_length=3)
    related_lesson_ids: list[str] = Field(min_length=2, max_length=4)


def resolve_vision_credentials() -> tuple[Optional[str], Optional[str], Optional[str], Optional[str]]:
    """Resolve (api_key, base_url, model, source_env) for multimodal vision LLM."""
    for env_name, default_base, default_model in SUPPORTED_VISION_KEY_ENVS:
        val = os.environ.get(env_name, "").strip()
        if val:
            base_url = os.environ.get("VISION_API_BASE", "").strip() or default_base or "https://api.openai.com/v1"
            model = os.environ.get("VISION_MODEL", "").strip() or default_model or "gpt-4o-mini"
            return val, base_url, model, env_name
    return None, None, None, None


def encode_cached_image_b64(web_path: str) -> str:
    rel = web_path.lstrip("/")
    disk_path = PUBLIC_DIR / rel
    if not disk_path.is_file():
        raise FileNotFoundError(f"Cached image missing on disk: {disk_path}")
    b64 = base64.b64encode(disk_path.read_bytes()).decode("ascii")
    return f"data:image/jpeg;base64,{b64}"


def _build_weekly_prompt(group) -> str:
    return (
        f"你是一位资深专业摄影导师，正在为《摄影系统学习》撰写中文五维专业评析。\n"
        f"当前组别：{group.group_label_zh}（{group.group_label_en}）\n"
        f"组图标题：{group.series_title}\n"
        f"摄影师：{group.photographer}\n"
        f"来源平台：{group.platform}\n"
        f"背景简介：{group.summary}\n\n"
        f"请基于附带的 {len(group.photos)} 张真实图片，严格按 JSON 返回 5 维拆解（拒绝空泛赞美与 AI 套话，每维必须指出具体画面证据）：\n"
        f"1. narrative_and_theme: 组图叙事与主题（起承转合、为什么这几张放一起成立）\n"
        f"2. camera_and_composition: 机位与构图拆解（焦段透视、机位高低、引导线、前景与留白）\n"
        f"3. lighting_and_tone: 光线与影调分析（光向/光质/光比、高光阴影控制、环境光或布光反推）\n"
        f"4. exposure_and_prep_logic: 参数逻辑与前期准备（快门/光圈/焦段取舍逻辑与拍摄时机）\n"
        f"5. post_and_takeaway: 后期色彩倾向（冷暖/对比/饱和度）与思路拆解\n"
        f"6. actionable_tip_for_beginner: 一句话具体动作，摄影小白明天出门就能模仿\n"
        f"7. related_lesson_ids: 2-4 个最相关的课程 ID\n\n"
        f"{LESSON_CATALOG_SUMMARY}\n\n"
        f"仅输出合法 JSON，字段名必须严格为："
        f"narrative_and_theme, camera_and_composition, lighting_and_tone, "
        f"exposure_and_prep_logic, post_and_takeaway, actionable_tip_for_beginner, related_lesson_ids。"
    )


def _build_award_prompt(item) -> str:
    return (
        f"你是一位专业摄影导师，请基于这张全球摄影大赛获奖作品与官方说明，输出中文简介与 3 条硬核技法拆解。\n"
        f"赛事：{item.contest_name_zh} ({item.year}) · {item.award_level}\n"
        f"作品名：{item.title} · 摄影师：{item.photographer}\n"
        f"官方原文说明：{item.official_caption}\n\n"
        f"{LESSON_CATALOG_SUMMARY}\n\n"
        f"仅输出合法 JSON，包含字段：\n"
        f"- summary_zh: 60-140 字中文简介与拍摄背景（忠于官方说明，不得编造事实）\n"
        f"- craft_highlights: 严格 3 条字符串数组，每条 20-60 字，拆解可复用的拍摄/用光/构图技法\n"
        f"- related_lesson_ids: 2-4 个关联课程 ID"
    )


def _find_latest_weekly_file() -> Path:
    idx_file = WEEKLY_DIR / "index.json"
    if idx_file.is_file():
        idx = WeeklyPicksIndex.model_validate(json.loads(idx_file.read_text(encoding="utf-8")))
        return WEEKLY_DIR / f"{idx.latest_week}.json"
    files = sorted(WEEKLY_DIR.glob("20*-W*.json"), reverse=True)
    if not files:
        raise FileNotFoundError(f"No weekly picks JSON found under {WEEKLY_DIR}")
    return files[0]


def _sanitize_lesson_ids(ids: list[str], fallback: list[str]) -> list[str]:
    valid = [lid for lid in ids if lid in ALL_LESSON_IDS]
    # Prefer MVP lessons first when available
    mvp_first = [lid for lid in valid if lid in MVP_LESSON_IDS] + [lid for lid in valid if lid not in MVP_LESSON_IDS]
    dedup = list(dict.fromkeys(mvp_first))
    return dedup[:4] if dedup else fallback


def run_weekly(path: Path, force: bool, dry_run: bool, client: Optional[OpenAI], model: Optional[str]) -> int:
    snap = WeeklyPicksSnapshot.model_validate(json.loads(path.read_text(encoding="utf-8")))
    targets = [g for g in snap.groups if force or g.critique_status != "completed"]
    print(f"[analyze_series] Weekly file: {path} | pending groups: {len(targets)}/{len(snap.groups)}")

    for g in targets:
        prompt = _build_weekly_prompt(g)
        image_uris = [encode_cached_image_b64(p.local_image) for p in g.photos[:4]]
        if dry_run:
            total_kb = sum(len(u) for u in image_uris) / 1024.0
            print(f"  [dry-run] slot {g.slot} ({g.group_slug}): encoded {len(image_uris)} cached images ({total_kb:.1f} KB b64), prompt={len(prompt)} chars")
            continue

        assert client is not None and model is not None
        content_parts: list[dict] = [{"type": "text", "text": prompt}]
        for uri in image_uris:
            content_parts.append({"type": "image_url", "image_url": {"url": uri, "detail": "low"}})

        resp = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": content_parts}],
            response_format={"type": "json_object"},
            temperature=0.3,
        )
        raw_text = (resp.choices[0].message.content or "").strip()
        parsed = WeeklyCritiqueLLMOutput.model_validate_json(raw_text)

        g.critique = FiveDimCritique(
            narrative_and_theme=parsed.narrative_and_theme,
            camera_and_composition=parsed.camera_and_composition,
            lighting_and_tone=parsed.lighting_and_tone,
            exposure_and_prep_logic=parsed.exposure_and_prep_logic,
            post_and_takeaway=parsed.post_and_takeaway,
            actionable_tip_for_beginner=parsed.actionable_tip_for_beginner,
        )
        g.related_lesson_ids = _sanitize_lesson_ids(parsed.related_lesson_ids, g.related_lesson_ids)
        g.critique_status = "completed"
        g.critique_model = model
        g.critique_generated_at = utc_now_iso()
        g.critique_note = f"由多模态视觉模型 {model} 基于本地缓存组图生成。"
        print(f"  [ok] slot {g.slot} ({g.group_slug}) analyzed with {model}")

    if dry_run:
        print("[analyze_series] Dry-run passed: all cached images and prompts verified. No files modified.")
        return 0

    snap.generated_at = utc_now_iso()
    WeeklyPicksSnapshot.model_validate(snap.model_dump())
    write_json_atomic(path, snap.model_dump())

    # Refresh index completed_critiques count
    idx_file = WEEKLY_DIR / "index.json"
    if idx_file.is_file():
        idx = WeeklyPicksIndex.model_validate(json.loads(idx_file.read_text(encoding="utf-8")))
        for w in idx.weeks:
            if w.week_id == snap.week_id:
                w.completed_critiques = sum(1 for g in snap.groups if g.critique_status == "completed")
        idx.generated_at = utc_now_iso()
        write_json_atomic(idx_file, idx.model_dump())

    print(f"[analyze_series] OK: updated {path}")
    return 0


def run_awards(path: Path, force: bool, dry_run: bool, client: Optional[OpenAI], model: Optional[str]) -> int:
    snap = AwardsSnapshot.model_validate(json.loads(path.read_text(encoding="utf-8")))
    targets = [i for i in snap.items if force or i.analysis_status != "completed"]
    print(f"[analyze_series] Awards file: {path} | pending items: {len(targets)}/{len(snap.items)}")

    for item in targets:
        prompt = _build_award_prompt(item)
        img_uri = encode_cached_image_b64(item.local_image)
        if dry_run:
            print(f"  [dry-run] {item.id}: encoded image ({len(img_uri) / 1024.0:.1f} KB b64), prompt={len(prompt)} chars")
            continue

        assert client is not None and model is not None
        resp = client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": img_uri, "detail": "low"}},
                    ],
                }
            ],
            response_format={"type": "json_object"},
            temperature=0.3,
        )
        raw_text = (resp.choices[0].message.content or "").strip()
        parsed = AwardAnalysisLLMOutput.model_validate_json(raw_text)
        item.summary_zh = parsed.summary_zh
        item.craft_highlights = parsed.craft_highlights
        item.related_lesson_ids = _sanitize_lesson_ids(parsed.related_lesson_ids, item.related_lesson_ids)
        item.analysis_status = "completed"
        print(f"  [ok] {item.id} analyzed with {model}")

    if dry_run:
        print("[analyze_series] Dry-run passed: all award images and prompts verified. No files modified.")
        return 0

    snap.generated_at = utc_now_iso()
    AwardsSnapshot.model_validate(snap.model_dump())
    write_json_atomic(path, snap.model_dump())
    print(f"[analyze_series] OK: updated {path}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Multimodal LLM structured critique for weekly series or awards")
    parser.add_argument("--target", choices=["weekly", "awards"], default="weekly")
    parser.add_argument("--file", type=Path, default=None, help="Explicit JSON file path (optional)")
    parser.add_argument("--force", action="store_true", help="Re-analyze entries even if already completed")
    parser.add_argument("--dry-run", action="store_true", help="Verify image encoding & prompts without calling API")
    args = parser.parse_args()

    target_path = args.file or (_find_latest_weekly_file() if args.target == "weekly" else DATA_DIR / "awards.json")

    if args.dry_run:
        if args.target == "weekly":
            return run_weekly(target_path, args.force, dry_run=True, client=None, model=None)
        return run_awards(target_path, args.force, dry_run=True, client=None, model=None)

    api_key, base_url, model, env_name = resolve_vision_credentials()
    if not api_key:
        print(
            "ERROR [MISSING_VISION_API_KEY]: 未检测到可用的多模态视觉大模型 API Key。\n"
            "  本脚本拒绝在无视觉模型的情况下编造假评析（零造假红线）。\n"
            "  请先设置以下任一环境变量后重试：\n"
            "    - VISION_API_KEY (+ 可选 VISION_API_BASE, VISION_MODEL)\n"
            "    - OPENAI_API_KEY (默认模型 gpt-4o-mini)\n"
            "    - OPENROUTER_API_KEY (默认模型 openai/gpt-4o-mini)\n"
            "    - DASHSCOPE_API_KEY (默认模型 qwen-vl-max)\n"
            "  提示：纯文本模型（如标准 DeepSeek Chat）不支持图像理解，不会自动回退调用。\n"
            "  如需离线检查本地图片读取与 Prompt 拼装，请运行：py -3 scripts/analyze_series.py --dry-run",
            file=sys.stderr,
        )
        return 2

    print(f"[analyze_series] Using vision key from {env_name} | base={base_url} | model={model}")
    client = OpenAI(api_key=api_key, base_url=base_url)
    if args.target == "weekly":
        return run_weekly(target_path, args.force, dry_run=False, client=client, model=model)
    return run_awards(target_path, args.force, dry_run=False, client=client, model=model)


if __name__ == "__main__":
    raise SystemExit(main())
