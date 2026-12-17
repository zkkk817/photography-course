# 摄影系统学习 v1.5

面向摄影零基础学习者的个人私有系统学习站，围绕「前期准备 → 参数设置 → 机位构图 → 用光灯位 → 后期调色 → 拍砸自检」打造可执行闭环，并集成全球获奖作品馆、进行中赛事日历与每周 5+1 精选评析。

> **在线访问（GitHub Pages）**：[https://zkkk817.github.io/photography-course/](https://zkkk817.github.io/photography-course/)

## 一、Windows 一键启动（推荐）

双击根目录的 `start.bat`（或在命令行执行 `start.bat`）：
1. 首次运行会自动检查并执行 `npm install`；
2. 若尚未构建产物或传入 `start.bat --rebuild`，会自动执行 `npm run build`（含 Pagefind 搜索索引）；
3. 启动本地静态服务 `http://127.0.0.1:4321` 并自动打开默认浏览器。

## 二、开发与构建命令

```powershell
# 安装前端依赖
npm install

# TypeScript 与 Astro 静态类型检查
npm run typecheck

# 静态构建并生成 Pagefind 站内搜索索引
npm run build

# 本地预览构建产物
npm run preview
```

## 三、数据采集与周更管道（Python）

动态模块的数据契约与采集脚本位于 `scripts/` 与 `schemas/`，本地图片缓存保存在 `public/cache/`（受 `.gitignore` 忽略，不提交至 GitHub）：

```powershell
# 安装 Python 依赖（Python 3.11+）
py -3 -m pip install -r requirements.txt

# 拉取三大动态模块快照与本地缓存图
py -3 scripts/fetch_awards.py
py -3 scripts/fetch_contests.py
py -3 scripts/fetch_weekly.py

# 数据与图片完整性门禁校验
py -3 scripts/validate_data.py
```

### 小红书 / 抖音轻投喂（`inbox/`）

将 3–9 张组图放入 `inbox/media/<group_slug>/`，并在 `inbox/weekly-submissions.json` 中将对应条目 `status` 改为 `"ready"` 后运行 `py -3 scripts/fetch_weekly.py`，脚本会优先消费投喂组图，未投喂组别自动由公开源补齐。

### 多模态 AI 五维评析（可选）

如需自动补全 `weekly-picks` 的五维评析与 `awards` 的中文技法拆解，请在本地 `.env`（勿提交仓库）配置视觉大模型 Key（如 `VISION_API_KEY` / `OPENAI_API_KEY` / `OPENROUTER_API_KEY` / `DASHSCOPE_API_KEY`）后运行：

```powershell
py -3 scripts/analyze_series.py --target weekly
py -3 scripts/analyze_series.py --target awards
```

## 四、目录边界说明

- `src/content/courses/*.mdx` & `src/content/glossary/*.mdx`：40 课全量正文（M0–M5 30 课必修 + M6 10 课进阶选修）与 16 条摄影术语表（内容线）；
- `src/components/`、`src/layouts/`、`src/pages/`、`src/styles/`：Astro 桌面端画廊 UI 与摄影专属交互组件（客户端线）；
- `scripts/`、`schemas/`、`data/`：数据契约、采集校验脚本与 JSON 快照（数据线）；
- `public/cache/`、`inbox/`、`.env*`、`node_modules/`、`dist/`：本地运行缓存与私有目录，均已列入 `.gitignore`。
