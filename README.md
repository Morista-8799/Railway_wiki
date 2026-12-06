# Railway_Wiki —— 铁路维基工作区

2026-12-04 从 `D:\Workplace\Train_Name` 拆出的维基工作区，2026-12-05 起有自己的 git 仓库与远端。
核心的命名与数据库工作流仍留在 `D:\Workplace\Train_Name`（GitHub 私有仓库 `Morista-8799/Train_Name`）。

本工作区只有**一套站**：`notes/` 里的 Markdown 是唯一事实源，`site/` 是唯一产出。
没有动态站、没有后端，构建不联网。

## 工作流（按顺序）

### 1. 日常编辑：只改 `notes/` 的 Markdown

- `notes/stations/<id//1000>/<id>.md`、`notes/lines/<id//1000>/<id>.md`：8592 条车站／线路笔记（8499 车站、93 线路）。
- `notes/articles/*.md`：8 篇手写考据文章；`notes/articles/index.md` 提供首页标题与简介。
- 只编辑这些 `.md`。纯文本，git 只存行级 diff，不会产生二进制膨胀。
- 文件头的 frontmatter（`type`、`id`、`name`、`links` 等）供构建脚本识别；新增条目时参照同目录已有文件。

### 2. 构建静态站

```powershell
python tools/build_notes_site.py
```

macOS / Linux 用 `python3 tools/build_notes_site.py`。只用 Python 标准库，无需安装依赖。
皮肤文件夹名由环境变量 `WIKI_SKIN` 指定，默认 `ChinaRailwayWiki`；改 CSS、换皮肤、为什么刷新才生效，都写在下面的「皮肤机制」章节。

脚本做三件事：

1. 读取 `notes/` 的笔记与 `notes/articles/` 的文章；
2. 把 `tools/skin/<WIKI_SKIN>/` 里的皮肤文件和 `tools/skin/logo.svg` 复制到 `site/assets/`；
3. 覆盖式生成 `site/`：`index.html`（首页，搜索索引内嵌）、`recent.html`（最近更改），以及各条目的 `stations/.../<id>.html`、`lines/.../<id>.html`、`articles/<文件名>/index.html`。

`site/` 是生成物，**不要手改**。重建后会出现大量 html diff，属正常。

### 3. 本地浏览

直接双击 `site/index.html`，用 `file://` 打开即可，不需要启动服务器。
首页搜索、分类浏览、随机条目、深色模式都在页面内完成。

### 4. 发布

把 `site/` 整个目录交给任意静态托管平台（如 GitHub Pages）。
`site/` 随源码一同提交、发布，没有服务端构建步骤。

### 5. 提交与推送

```powershell
cd D:\Workplace\Railway_Wiki
git add -A
git commit -m "描述本次改动"
git push origin main
```

`main` 已跟踪 `origin/main`，直接 `git push` 也可以。HTTPS 推送若要求认证，用 GitHub Personal Access Token（不再接受账号密码）。

## 皮肤机制（改 CSS 前先读这里）

**结论先行：改 `tools/skin/` 的源 CSS 不会立即生效，必须跑一次 `python tools/build_notes_site.py`。** 浏览器加载的是 `site/assets/` 里的**副本**，它只在构建时被复制一次，之后与源文件完全无关。所谓「改完刷新就生效」，都是因为改的人**顺手跑了构建**，不是热更新。

```
tools/skin/ChinaRailwayWiki/wikipedia-modern.css   ← 源（改这里）
        │  构建时 copyfile 一次，之后断开
        ▼
site/assets/wikipedia-modern.css                    ← 浏览器实际读的
        │  <link href="assets/wikipedia-modern.css?v=54">
        ▼
    刷新页面才看到新效果
```

| 你改的文件 | 刷新后 | 说明 |
|---|---|---|
| `tools/skin/*/*.css`（源） | **不变** | 副本没动，必须跑构建 |
| `site/assets/*.css`（副本） | **立即变** | 这就是浏览器读的文件，但下次构建会被源覆盖，`site/` 不要手改就是这个原因 |

### 脚本里写死的三样东西

1. **引用文件名**：`shell()` 里固定 `assets/wikipedia-modern.css?v=54` 和 `assets/logo.svg`。皮肤 CSS 必须叫 `wikipedia-modern.css`，换成别的文件名页面不会加载，除非改 py。
2. **HTML 骨架**：顶栏、侧栏目录、主内容区、页脚的结构全在 py 的 `shell()` 里，CSS 靠类名去匹配。换皮肤只能换 CSS 内容和配色，换不了结构。
3. **不写死的**：CSS 内容本身、皮肤文件夹名（`WIKI_SKIN`）。

`?v=54` 是 py 里写死的固定数字，**不是**改 CSS 时自动算出的版本号。它只用于 HTTP 静态托管时绕开浏览器缓存；本地 `file://` 双击打开时每次刷新都直接读磁盘文件，跟这个数字无关。要换版本号得手动改 py 再重新生成 HTML。

### 换整套皮肤

文件夹名来自环境变量 `WIKI_SKIN`，默认 `ChinaRailwayWiki`：

```powershell
$env:WIKI_SKIN = 'Timeless'
python tools/build_notes_site.py
```

macOS / Linux 用 `WIKI_SKIN=Timeless python3 tools/build_notes_site.py`。

注意：目前 `tools/skin/Timeless/`、`Vector/`、`MinervaNeue/` 都是**空目录**，直接切过去不会生效——脚本只检查目录存在，空目录会静默复制 0 个文件，页面沿用旧的 `site/assets/`。要用得先往目录里放至少一个 `wikipedia-modern.css`。`logo.svg` 固定从 `tools/skin/` 根目录复制，不随皮肤文件夹走；`wikipedia.html`、`wikipedia.js` 会被复制进 `site/assets/` 但页面并不引用。

## 目录一览

| 目录／文件 | 是什么 | 备注 |
|---|---|---|
| `notes/` | 唯一事实源：8592 条车站／线路笔记 | 进 git，日常编辑处 |
| `notes/articles/` | 8 篇考据文章 + 首页 `index.md` | 进 git，作为站点源 |
| `tools/build_notes_site.py` | 唯一的构建脚本 | 输出到 `site/` |
| `tools/skin/` | `logo.svg` + 皮肤文件夹（默认 `ChinaRailwayWiki`，由 `WIKI_SKIN` 指定） | 构建时复制到 `site/assets/` |
| `site/` | 唯一的静态站，由上面两者生成 | 进 git，随源码发布，勿手改 |
| `history/` | 铁路史考据原始资料 | 2026-12-04 从核心仓库搬来 |
| `.mem/` | 本地 agent 配置 | 不入库 |

按约定保留、但已不在工作流中的文件：`tools/export_notes.py`、`tools/md_to_mediawiki.py`、`tools/publish_pages.ps1`（旧 MediaWiki 导入／发布脚本），以及 `history/.github/workflows/openwiki-update.yml`（`history/` 原有的 OpenWiki 流程）。它们不参与静态站构建。

## 维护约定

- 改内容就改 `notes/` 的 md 再重建，不要直接改 `site/` 的 html。
- 构建不联网、不生成二进制；不要把截图、缓存、PHP／MediaWiki 之类的二进制文件加进 git。
- `.gitignore` 只排除本地缓存与临时截图，`site/` 作为发布物保留在 git 中。
- 旧的 `bun build.ts` 与 MediaWiki 动态站流程已退役；本工作区不再有 `wiki-engine/`、`wiki-static/` 或它们的 `*_retired/` 副本，也不再向这些名字写文件。

## 与核心工作区的关系

- 核心库／命名文档在 `D:\Workplace\Train_Name\database\` 和 `naming\`，本工作区的条目用 `../Train_Name/...` 引用它们。
- `history/` 原本是核心仓库的跟踪目录，2026-12-04 按「考据跟维基走」整体搬来；核心仓库里显示为已删除，尚未提交或推送。
- 本工作区远端：<https://github.com/Morista-8799/Railway_wiki>
