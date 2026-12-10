# Railway\_Wiki —— 中国铁路百科工作区

本工作区旨在创建一个全面的中国铁路百科网站。网站为静态站，没有后端，构建不联网。

## 工作流（按顺序）

### 0\. Agent 动手前：先加载 skill

工作区 `skills/` 里的技能**不在会话的 skill catalog 中**，`skill` 工具调不动。Agent 编辑任何 `notes/` 的 Markdown 前，必须先用 `read` 工具读对应技能的 `SKILL.md`，不许凭印象动笔：

|要做什么|先读|
|-|-|
|写／改条目正文、导语、语气|`skills/wikipedia-style/SKILL.md`|
|中立性、due weight、内链与缩写|`skills/encyclopedia-reference/SKILL.md`|
|写完自检（引用闭环、正文纯净度）|`skills/article-factcheck/SKILL.md`|
|车站典范条目|`skills/model-article/SKILL.md`|
|只重建单页|`skills/incremental-build/SKILL.md`|

正文是**发布稿**：只写确定事实 + `\[n]` 编号引用；异说、考据、待考一律只进 `notes/history/`，正文连「详见」都不写；位置按一多考据的确定事实写，不自造位置、不写推断标注。细则以读到的 skill 正文为准。

### 1\. 日常编辑：只改 `notes/` 的 Markdown

* `notes/stations/<站名>.md`、`notes/lines/<id//1000>/<id>.md`：9058 条车站／线路笔记（8501 车站、557 线路，2026-12-10 按 `notes/` 下的文件计）。车站笔记已按 H1 标题扁平命名；文件名前缀 `A`=废弃（原 H1 的 `^`）、`B`=在建（原 H1 的 `\*`），笔记内容不变。
* `notes/organizations/<单位名>.md`：606 个组织机构条目（路局集团、站段、机务段、车辆段等，2026-12-10 计）。
* `notes/disambiguations/<词条>.md`：消歧义页（`type: disambiguation`）。一个词面对应一页，页内用相对链接列出同名条目并写明区别；`_模板.md` 是可复制的模板，不会被发布。条目页在 `# 标题` 下写一行 `{{消歧义|提示文字}}`（或 `{{hatnote|提示文字}}`），构建时渲染为维基式消歧义提示栏——左置分叉箭头图标、灰字、链回消歧义页；消歧义页页脚的「这是一个消歧义页……」说明由构建脚本自动生成，不写在 md 里。
* `notes/articles/index.md`：首页标题与简介，是 `notes/articles/` 下唯一发布的内容。
* `notes/history/\*.md`：考据稿——异说、考据过程、待考，供维护者与 agent 查阅；**构建时跳过，不发布**。原 `notes/articles/` 的 9 篇考据文章已于 2026-12-10 迁入此目录。
* 只编辑 `notes/` 下的这些 `.md`。纯文本，git 只存行级 diff，不会产生二进制膨胀。
* 文件头的 frontmatter（`type`、`id`、`name`、`links` 等）供构建脚本识别；新增条目时参照同目录已有文件。

### 2\. 构建静态站

```powershell
python tools/build\_notes\_site.py
```

macOS / Linux 用 `python3 tools/build\_notes\_site.py`。只用 Python 标准库，无需安装依赖。
皮肤文件夹名由环境变量 `WIKI\_SKIN` 指定，默认 `ChinaRailwayWiki`；改 CSS、换皮肤、为什么刷新才生效，都写在下面的「皮肤机制」章节。

脚本做三件事：

1. 读取 `notes/` 下的 stations／lines／organizations 笔记与 `notes/articles/index.md`（首页标题与简介）；`notes/history/` 不参与生成；
2. 把 `tools/skin/<WIKI\_SKIN>/` 里的皮肤文件和 `tools/skin/logo.svg` 复制到 `site/assets/`；
3. 覆盖式生成 `site/`：`index.html`（首页，搜索索引内嵌）、`random.html`（随机跳转页，从全部条目抽一条）、`recent.html`（最近更改）、`license.html`（版权声明）、`feedback.html`（反馈问题）、`about.html`（关于本站），以及各条目的 `stations/<站名>.html`、`lines/<线名>.html`（与 `notes/` 下的 H1 标题扁平文件名一一对应）、`organizations/<单位名>/index.html`、`disambiguations/<词条>/index.html`。站点不含考据稿页面。

`site/` 是生成物，**不要手改**。重建后会出现大量 html diff，属正常。

### 3\. 本地浏览

直接双击 `site/index.html`，用 `file://` 打开即可，不需要启动服务器。
首页搜索、分类浏览、随机条目、深色模式都在页面内完成。

### 4\. 发布

把 `site/` 整个目录交给任意静态托管平台（如 GitHub Pages）。
`site/` 随源码一同提交、发布，没有服务端构建步骤。

### 5\. 提交与推送

```powershell
cd D:\\Workplace\\Railway\_Wiki
git add -A
git commit -m "描述本次改动"
git push origin main
```

`main` 已跟踪 `origin/main`，直接 `git push` 也可以。HTTPS 推送若要求认证，用 GitHub Personal Access Token（不再接受账号密码）。

## 皮肤机制（改 CSS 前先读这里）

**结论先行：改 `tools/skin/` 的源 CSS 不会立即生效，必须跑一次 `python tools/build\_notes\_site.py`。** 浏览器加载的是 `site/assets/` 里的**副本**，它只在构建时被复制一次，之后与源文件完全无关。所谓「改完刷新就生效」，都是因为改的人**顺手跑了构建**，不是热更新。

```
tools/skin/ChinaRailwayWiki/wikipedia-modern.css   ← 源（改这里）
        │  构建时 copyfile 一次，之后断开
        ▼
site/assets/wikipedia-modern.css                    ← 浏览器实际读的
        │  <link href="assets/wikipedia-modern.css?v=54">
        ▼
    刷新页面才看到新效果
```

|你改的文件|刷新后|说明|
|-|-|-|
|`tools/skin/\*/\*.css`（源）|**不变**|副本没动，必须跑构建|
|`site/assets/\*.css`（副本）|**立即变**|这就是浏览器读的文件，但下次构建会被源覆盖，`site/` 不要手改就是这个原因|

### 脚本里写死的三样东西

1. **引用文件名**：`shell()` 里固定 `assets/wikipedia-modern.css?v=54` 和 `assets/logo.svg`。皮肤 CSS 必须叫 `wikipedia-modern.css`，换成别的文件名页面不会加载，除非改 py。
2. **HTML 骨架**：顶栏、侧栏目录、主内容区、页脚的结构全在 py 的 `shell()` 里，CSS 靠类名去匹配。换皮肤只能换 CSS 内容和配色，换不了结构。
3. **不写死的**：CSS 内容本身、皮肤文件夹名（`WIKI\_SKIN`）。

`?v=54` 是 py 里写死的固定数字，**不是**改 CSS 时自动算出的版本号。它只用于 HTTP 静态托管时绕开浏览器缓存；本地 `file://` 双击打开时每次刷新都直接读磁盘文件，跟这个数字无关。要换版本号得手动改 py 再重新生成 HTML。

### 换整套皮肤

文件夹名来自环境变量 `WIKI\_SKIN`，默认 `ChinaRailwayWiki`：

```powershell
$env:WIKI\_SKIN = 'Timeless'
python tools/build\_notes\_site.py
```

macOS / Linux 用 `WIKI\_SKIN=Timeless python3 tools/build\_notes\_site.py`。

注意：`tools/skin/Timeless/` 是**空目录**；`Vector/`（`vector-reference.css`）、`MinervaNeue/`（`simple.css`）、`Wikipedia/`（`wikipedia.css` 等）有文件，但脚本 `shell()` 写死引用 `assets/wikipedia-modern.css?v=54`，切过去仍不会生效——先得让目标目录里有 `wikipedia-modern.css`（或改 py）。`logo.svg` 固定从 `tools/skin/` 根目录复制，不随皮肤文件夹走；`wikipedia.html`、`wikipedia.js` 会被复制进 `site/assets/` 但页面并不引用。

## 目录一览

|目录／文件|是什么|备注|
|-|-|-|
|`notes/`|唯一事实源，请从此修改页面。|进 git，日常编辑处|
|`notes/organizations/`|组织机构条目|进 git，作为站点源|
|`notes/disambiguations/`|消歧义页：同名车站／条目的分流入口，含 `_模板.md`|进 git，作为站点源|
|`notes/articles/`|首页 `index.md`（标题与简介）|进 git，作为站点源；目录下其余文件不发布|
|`notes/history/`|铁路史考据报告与考据文章：异说、考据过程、待考只存这里|2026-12-04 从核心仓库的 `history/` 搬来；2026-12-10 接收原 `notes/articles/` 的 9 篇考据文章；构建时跳过|
|`sources/`|用于考据的原始资料：`chronical/`里面是方志，包括铁路系统的方志和地方志有关铁路部分的条目、`thesis/`是学术论文，学术论文中可能提到车站、线路、运用的相关内容、`standard/`是标准|不参与站点构建。`chronical/` 与 `thesis/` 均自万方下载，出处不必逐条记录；文件清单见根目录 `sources.manifest.tsv`|
|`skills/`|工作方法：Agent 编辑 md 前必读|见「工作流」第 0 步|
|`tools/build\_notes\_site.py`|全量构建脚本|输出到 `site/`|
|`tools/build\_page.py`|增量构建脚本|只重建指定条目，复用 `build\_notes\_site` 的渲染函数|
|`tools/infobox/`|条目信息框模板：`station.py`／`line.py`／`organization.py`／`article.py` 各自独立，表格骨架在 `__init__.py`|改某一类条目的信息框只动对应文件|
|`tools/skin/`|`logo.svg` + 皮肤文件夹（默认 `ChinaRailwayWiki`，由 `WIKI\_SKIN` 指定）|构建时复制到 `site/assets/`|
|`site/`|唯一的静态站，由上面两者生成|进 git，随源码发布，勿手改|
|`.mem/`|本地 agent 配置|不入库|

按约定保留、但已不在工作流中的文件：`tools/export\_notes.py`、`tools/md\_to\_mediawiki.py`、`tools/publish\_pages.ps1`（旧 MediaWiki 导入／发布脚本），以及 `notes/history/.github/workflows/openwiki-update.yml`（考据目录原有的 OpenWiki 流程）。它们不参与静态站构建。

## 维护约定

* 改内容就改 `notes/` 的 md 再重建，不要直接改 `site/` 的 html。
* 构建不联网、不生成二进制；不要把截图、缓存、PHP／MediaWiki 之类的二进制文件加进 git。
* `.gitignore` 只排除本地缓存、存于本地的原始资料与临时截图，`site/` 作为发布物保留在 git 中。
* 本工作区远端：[https://github.com/Morista-8799/Railway\_wiki](https://github.com/Morista-8799/Railway_wiki)
