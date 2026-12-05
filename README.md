# Train_Wiki —— 维基页面工作区

2026-12-04 从 `D:\Workplace\Train_Name` 拆出的维基工作区。这里是**一个静态站 + 一个 MediaWiki**，
两者内容不互通；核心的命名与数据库工作流仍留在 `D:\Workplace\Train_Name`（GitHub 私有仓库 `Morista-8799/Train_Name`）。

## 目录

| 目录 | 是什么 | 数据在哪 |
|---|---|---|
| `wiki-static/` | Wikipedia 模板源码与 7 篇手写考据文章 | 条目：`wiki-static/wiki/`（只作源，模板构建已退役） |
| `notes/` | 8592 条 note 的 md 事实源（车站／线路），进 git | `stations/<id//1000>/`、`lines/<id//1000>/` |
| `site/` | **唯一的静态站**，由 `notes/` + `wiki-static/wiki/` 生成，`file://` 双击 `site/index.html` 即可看 | 重新构建会整体覆盖，不要手改 |
| `wiki-engine/` | 本地 **MediaWiki 1.45.7** 引擎 + 便携 PHP 8.3.37，只监听 127.0.0.1 | `wiki-engine/data/wikidb.sqlite` |
| `.llm-wiki/` | 给 Agent 用的 OKF 工作记忆库，不是上面两套维基的数据源 | `.llm-wiki/wiki/` |
| `history/` | 铁路史考据原始资料（京汉、贵昆、南浔、旧京张+张绥、益湛、丰沙等） | Markdown 文件本身 |

工作流：`notes/` 的 md 是事实源 → 生成 `site/`（唯一静态站）→ 同一批 md 也可生成 MediaWiki 页面。
`site/` 与 `wiki-engine/` 的内容不互通；要把条目搬进 MediaWiki，走 API 或 `Special:Import`，不要混用数据源。

## 常用操作

重建静态站（在本目录根执行）：

```powershell
python tools/build_notes_site.py
```

这一步把 `notes/` 的 8592 条笔记与 `wiki-static/wiki/` 的 7 篇手写文章合并成一个站，输出到 `site/`；皮肤资源在 `tools/skin/`，来自 wazootech/wiki-templates 的 wikipedia 模板。原先的 `bun build.ts` 流程较慢，已退役。

启动 MediaWiki：双击 `wiki-engine/start.cmd`，打开 <http://127.0.0.1:8080>。
管理员 `wikiadmin` / `LocalWiki2026!`（登录后请改密码）。升级 MediaWiki 后，
`wiki-engine/README.md` 里记的三处本机沙箱补丁需要重新打。

## 与核心工作区的关系

- 核心库 / 命名文档在 `D:\Workplace\Train_Name\database\` 和 `naming\`，本工作区的条目用
  `../Train_Name/...` 引用它们。
- `history/` 原本是核心仓库的跟踪目录（已在 GitHub），2026-12-04 按「考据跟维基走」整体搬来；
  核心仓库里会显示为已删除，尚未提交或推送。
- 本工作区 2026-12-05 起有自己的 git 仓库与远端 <https://github.com/Morista-8799/Railway_wiki>。
  `site/` 虽由 `notes/` 生成，但作为可浏览的百科站点**随源码一同发布**；重建后会有 diff。
  `wiki-engine/mediawiki/` 是上游源码，不入库（见 `.gitignore`）。
