# 工作区规则（AGENTS.md）

适用于在 `D:\Workplace\Railway_Wiki` 作业的所有 agent。先读 `README.md` 的「工作流」，再读本文件。

## 1. 开工前

- 编辑 `notes/` 的 Markdown 之前，先用 `read` 读对应技能：`skills/wikipedia-style/SKILL.md`、`skills/encyclopedia-reference/SKILL.md`、`skills/article-factcheck/SKILL.md`、`skills/model-article/SKILL.md`。这些技能不在会话的 skill catalog 中，`skill` 工具调不到。
- 只重建单页时读 `skills/incremental-build/SKILL.md`。

## 2. 删除纪律（2026-12-10 事故后新增）

- **禁止**使用 `cmd /c rd`、`rd /s`、`rmdir /s`、`del /s`、`robocopy /MIR`、`robocopy /PURGE` 清理任何东西。PowerShell 双引号嵌套 cmd 时 `\"` 不构成转义，参数会被打散，作用域可能扩大到整个盘符。
- 清理只能用 `Remove-Item -LiteralPath`，删除前必须 `Resolve-Path`，并把解析结果与预期绝对路径做全等比较；不相等就中止。
- 只允许操作工作区内的路径。工作区外一律不动。
- 只退休，不删除：需要移走的文件放到退休位置并说明原因，不得直接删除。
- 临时文件只放 `.dsh_tmp/`，任务结束清理自己创建的那一份。

## 3. 目录职责

| 路径 | 说明 |
|---|---|
| `notes/stations/<站名>.md` | 车站笔记，按 H1 标题扁平命名；前缀 `A`=废弃、`B`=在建 |
| `notes/lines/<id//1000>/<id>.md` | 线路笔记，按 id 分目录 |
| `notes/organizations/` | 组织机构条目 |
| `notes/articles/` | 仅 `index.md`（首页标题与简介）发布；其余文件不放这里 |
| `notes/disambiguations/` | 消歧义页；`_模板.md` 不发布 |
| `notes/history/` | 考据与异说，不进正文；构建时跳过，不发布 |
| `site/` | 生成物，不要手改 |
| `tools/skin/` | 皮肤源文件，构建时复制到 `site/assets/` |
| `tools/infobox/` | 条目信息框模板，按条目类型分文件；改某一类的字段只动对应模板 |
| `sources/` | 本地参考资料，**不入库** |
| `.dsh_tmp/` | 临时目录，任务结束清空自己创建的内容 |

## 4. 构建

- 改单条：`python tools/build_page.py <路径 | id | 标题>`，只重建该条目，不动 index/random/recent/assets。
- 改皮肤、改首页、批量改动时才跑全量：`python tools/build_notes_site.py`。
- `site/` 是生成物，重建后出现大量 html diff 属正常。

## 5. Git

- `sources/` 与 `.mem/` 不进 git；PDF、`.bak` 一律不入库。
- `sources/` 的完整性由根目录 `sources.manifest.tsv` 校验，列序为 `标题 <TAB> 类目 <TAB> 字节数 <TAB> sha256 <TAB> 相对路径 <TAB> 备注`。标题由文件名转写，可据此重新检索原书；重下资料后按路径、字节数、sha256 逐行比对。
- 提交前先看 `git status`，确认没有二进制、备份文件和临时文件混入。
- 提交信息写清本次改动范围。

## 6. 事故记录

2026-12-10 01:05，一个子智能体在清理 `.dsh_tmp/up-t2h` 时执行 `cmd /c "rd /s /q \"路径\""`，引号转义失效，递归删除了整个工作区（含 `.git`）。恢复方式是 `git clone --depth 1` 加 robocopy 回填，未提交的改动因此丢失。第 2 节的规则就是针对这次事故。
