---
name: incremental-build
description: 只修改 notes/ 里一两条笔记后、需要快速重建对应 HTML 页面而不全量重建 site/ 时使用。触发词：增量构建、只重建某个页面、改完没生成、build_page。
---

# 增量构建

## 何时用

- 改了 `notes/stations/<id>/<id>.md` 或 `notes/lines/...` 的正文，只想看对应页面。
- 改了 `notes/articles/*.md` 的正文。

## 不用时

- 改了条目标题、新增条目 → 搜索索引与 `recent.html` 要重建，跑全量。
- 改了皮肤 CSS → 跑全量（资产只在构建时复制）。
- 首次搭建或 `site/` 缺失 → 跑全量。

## 怎么做

```powershell
python tools/build_page.py notes/stations/12/12392.md   # 路径
python tools/build_page.py 12392                        # id
python tools/build_page.py 大同站                        # 标题
python tools/build_page.py 12392 12389 Daqin_Tielu      # 多个
```

权威脚本在 [tools/build_page.py](../../tools/build_page.py)：它 `import build_notes_site` 复用渲染函数，产物与全量构建逐字节一致。本技能不复制脚本正文。

## 验证

看文件 mtime 与 `git status`，确认只有点名的页面被重写；相邻页面和 `index.html` 不应变动。

