# 摄影学习站数据管道

使用 Python 3.11+ 和根目录的 `requirements.txt`。站点读取 `data/` 下的四类正式快照。输入清单位于 `data/sources/`，数据契约位于 `scripts/contracts.py`，生成的 JSON Schema 位于 `data/schemas/`。

```powershell
py -3 scripts/contracts.py
py -3 scripts/fetch_awards.py
py -3 scripts/fetch_weekly.py --week 2026-W50
py -3 scripts/fetch_contests.py --from-snapshot data/contests.json
py -3 scripts/fetch_columns.py
py -3 scripts/validate_data.py --require-critique
```

- **获奖作品**　`award_sources.py` 定义 16 组赛事的官网、资料窗口和 P1/P2 级别。维护者在官方展页核对作品名、摄影师、届次、名次和图文对应关系，目检整图及四角，再把源图 SHA-256 与中英条目写入 `data/sources/awards.json`。发布命令验证原始图片哈希与尺寸，压缩为保留画幅比例的 JPEG 后写入本地缓存。内容变更需复核并更新哈希。可通过 `--years 2022-2026` 生成指定年份范围，或通过 `--refresh-images` 强制重下所有已审核图源。来源状态与未入库缘由在 `awards.json.source_status`。
- **每周精选**　按题材从已审核获奖作品和 `inbox/reviewed-weekly-images.json` 选图，顺序为 P1 国际权威赛、P2 国内权威赛、P3 社区比赛、P4 社区高赞精选。同级社区作品按点赞数排序，P4 需有同页高赞精选证据且至少 500 赞。P3/P4 都要求通过白名单路径、文案清洗、源图目检与哈希复核。旧投喂文件仍可设置轮换主题。
- **每周补图**　社区清单由审核者维护。记录含 `id`、`group_slug`、`source_priority`、公开证据页 `source_url`、`evidence`、`title_zh`、`title_en`、`summary_zh`、`summary_en`、`photographer`、`cover_url`、`image_sha256`、`reviewed_as_of`。P4 另需整数 `likes`。`--community` 可指定同结构的 JSON 数组。任何组不足三张合格图时，命令退出并保留现有快照。W50 的六组人工评析随指定作品和顺序一起维护。其他组图可用 `analyze_series.py` 补充评析。
- **进行中赛事**　`fetch_contests.py` 采集当前赛事并结合 `data/sources/contests.json` 中按 ID 和原题匹配的审核稿。新发现但缺少审核稿的赛事需先补齐中英文卡片。用 `--from-snapshot` 对仍在有效期的已有条目重发审核稿。比赛奖项和资格仍以原主办方为准。
- **精选专栏**　`fetch_columns.py` 从已审核的原文链接和封面清单生成 `data/columns.json`。每项含作者或机构、分类、双语摘要、封面与 MVP 课程关联。封面路径为 `/cache/columns/…`，原文链接字段为 `original_url`。

前端可用 `title_zh`、`title_en`、`summary_zh`、`summary_en` 渲染双语，图像列表使用 `width`、`height` 计算源图比例。获奖作品和精选照片通过 `source_priority` 标注图源级别，通过 `quality` 提供证据页和审核哈希。文章和赛事封面的尺寸用于排版。获奖与精选图库要求源图长边至少 1200 px。各列表字段保留旧调用方使用的名称。

`public/cache/` 仅用于私有学习环境，受 Git 忽略。每台需要离线浏览的机器都要有自己的本地缓存。
