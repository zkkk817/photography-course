# 摄影系统学习 v1.0 · 数据线管道（TRIT-74）

本目录提供三大动态模块的数据契约（Pydantic v2 + JSON Schema）、合规采集、本地图片缓存（`public/cache/`，D1=B 个人私有站）、多模态 LLM 五维评析与严格校验门禁。

## 目录结构

```text
.
├── requirements.txt
├── schemas/                         # Pydantic 自动导出的 Draft 2020-12 JSON Schema
│   ├── awards.schema.json
│   ├── contests.schema.json
│   ├── weekly-picks.schema.json
│   ├── weekly-picks-index.schema.json
│   └── inbox-submissions.schema.json
├── scripts/
│   ├── contracts.py                 # 数据契约 SSOT 与 7 主题轮换计算
│   ├── common.py                    # HTTP 客户端、Pillow 图片校验与本地缓存工具
│   ├── fetch_awards.py              # 模块 A：全球获奖作品采集与图片缓存
│   ├── fetch_contests.py            # 模块 B：国际+国内进行中赛事采集与过期过滤
│   ├── fetch_weekly.py              # 模块 C：每周 5+1 组图双轨采集（inbox 优先 + 公开源补齐）
│   ├── analyze_series.py            # 多模态 LLM 五维评析（无 Key 清晰报错，绝不造假）
│   └── validate_data.py             # 严格门禁校验（Schema / 溯源 / 过期 / 占位 / 图片完整性）
├── inbox/
│   ├── weekly-submissions.json      # 小红书/抖音人工轻投喂模板 + 第 6 组手动覆写入口
│   └── README.md
├── data/
│   ├── awards.json
│   ├── contests.json
│   └── weekly-picks/
│       ├── index.json
│       └── 2026-W50.json
└── public/cache/
    ├── awards/                      # 对应 JSON 字段 /cache/awards/<id>.jpg
    ├── contests/                    # 对应 JSON 字段 /cache/contests/<id>.jpg
    └── weekly/2026-W50/<group>/     # 对应 JSON 字段 /cache/weekly/<week>/<group>/01.jpg
```

## 快速复现运行命令（Windows PowerShell）

```powershell
# 1. 安装依赖（Python 3.11+）
py -3 -m pip install -r requirements.txt

# 2. 导出 JSON Schema（可选，已内置）
py -3 scripts/contracts.py

# 3. 采集三大动态模块真实快照并缓存本地预览图
py -3 scripts/fetch_awards.py
py -3 scripts/fetch_contests.py
py -3 scripts/fetch_weekly.py

# （可选）手动覆写本周第 6 组轮换主题，例如改为胶片（film）
# py -3 scripts/fetch_weekly.py --sixth-theme film --override-reason "本周专项练习胶片"

# 4. 校验多模态评析脚本（离线演练 / 无 Key 行为 / 配置视觉 API Key 后运行）
py -3 scripts/analyze_series.py --dry-run
py -3 scripts/analyze_series.py --target awards --dry-run
# 配置多模态视觉 Key 后补全五维评析与获奖作品中文简介：
# $env:OPENAI_API_KEY="sk-..."   # 或 VISION_API_KEY / OPENROUTER_API_KEY / DASHSCOPE_API_KEY
# py -3 scripts/analyze_series.py --target weekly
# py -3 scripts/analyze_series.py --target awards

# 5. 运行严格校验门禁（要求退出码 0，0 错误、0 告警）
py -3 scripts/validate_data.py
# 若已完成多模态 AI 评析，可开启强门禁：
# py -3 scripts/validate_data.py --require-critique
```

## 前端对接要点（Stage 2 · Leo / Astro）

1. **本地缓存路径**：所有 `local_image` / `local_banner` 均以 `/cache/...` 开头，对应 Astro 静态资源目录 `public/cache/...`，可直接用于 `<img src={item.local_image} />`。
2. **「未获取」兜底态**：任何字段值为 `"未获取"` 时（如 `entry_fee`、`country`、`critique.narrative_and_theme`、`summary_zh`），前端应渲染对应缺失态/占位徽标；`awards.json` 在 `summary_zh === "未获取"` 时可回退展示 `official_caption` 并注明「官网原文」。
3. **课程链接安全**：首批快照中的所有 `related_lesson_ids` 均映射到已锁定的 **12 课 MVP**（`0-1, 1-1, 1-2, 1-3, 2-1, 2-2, 3-1, 3-4, 4-1, 4-3, 5-1, 5-3`），可直接跳转无 404。
4. **周更索引**：`data/weekly-picks/index.json` 提供 `latest_week` 与各周元数据列表，供首页「本周精选速览」和「每周精选」归档切换直接读取。
