# notes —— note 的事实源

`railway.db` 里的 stations.note / lines.note 是长文本笔记，不应留在结构化主数据表中。本目录是这些笔记的事实源，纯 UTF-8 Markdown，进 git；MediaWiki 页面是由此生成的发布视图，其 SQLite 库不进 git。

## 目录

- stations/<id//1000>/<station_id>.md —— 车站笔记，按 id 前段分组，避免目录里平铺几千个文件
- lines/<id//1000>/<line_id>.md —— 线路笔记，同样分组

## 文件格式

文件头是轻量 YAML frontmatter，结构化字段来自 railway.db（改库时同步改这里）：

```yaml
---
type: station          # station 或 line
id: 21152
name: 北京西
tmis: 21152
telecode: BXP
...
source_table: stations
source_db: railway.db
history_ref: history/jinghan.md   # 可选，手写考据来源
links: 京广线, 北京丰台站          # 可选，逗号分隔的 wiki 内链
---
```

正文用 # 标题，其后以 ## 笔记 起段，段落之间空一行。笔记原文从库里迁出时逐字保留，只在段落边界断行；人工增补的内容要写明来源，不臆造。

## 生成

```powershell
python tools/build_notes_site.py   # notes/ + wiki-static/wiki/ -> site/（唯一静态站）
python tools/md_to_mediawiki.py --dump
```

单页模式：脚本读取 notes/**/*.md，输出 wikitext 到 wiki-engine/tmp/gen/ 并写 manifest.txt；再用 MediaWiki 自带 maintenance/edit.php 推送。推送脚本因本机执行策略需这样运行：powershell -ExecutionPolicy Bypass -File tools/publish_pages.ps1（仅进程级绕过，不改注册表）。生成物在 wiki-engine/tmp/ 下，不进 git。

批量模式（8591 页，推荐）：

```powershell
python tools/export_notes.py          # railway.db note -> md 源，已存在的源文件跳过
python tools/md_to_mediawiki.py --dump # md 源 -> 单个 MediaWiki XML dump
php wiki-engine/mediawiki/maintenance/importDump.php wiki-engine/tmp/gen/pages.xml
```

导出脚本先加 --dry-run 可预览数量与样稿。批量导入前先用 importDump.php --dry-run 校验 XML。XML dump 在 wiki-engine/tmp/ 下，不进 git。
