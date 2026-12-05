# wiki-engine —— 本地 MediaWiki 维基

维基百科同款引擎（**MediaWiki 1.45.7**），数据库**单独开在 `wiki-engine/data/`**，与
`D:\Workplace\Train_Name\database\` 下的 `railway.db`、`trains.db` 完全无关。
数据目录在 `LocalSettings.php` 里用 `dirname(__DIR__) . '/data'` 定位，整个项目可以整体搬动。

## 启动

双击 `start.cmd`，或在终端运行：

```powershell
wiki-engine\start.cmd
```

浏览器打开 <http://127.0.0.1:8080>。只监听本机，不对外暴露。

管理员：`wikiadmin` / `LocalWiki2026!`（登录后请改密码）。

## 布局

| 路径 | 作用 |
|---|---|
| `php/` | 便携 PHP 8.3.37（NTS），解压即用，不进系统 PATH、不写注册表 |
| `mediawiki/` | MediaWiki 核心 + `vendor/`（Composer 装的依赖）+ `LocalSettings.php` |
| `data/wikidb.sqlite` | **维基数据库**（页面、历史、用户、修订全在这里） |
| `data/wikidb_jobqueue.sqlite`、`data/wikidb_l10n_cache.sqlite` | 附属库 |
| `tmp/` | PHP / MediaWiki 临时目录 |
| `router.php` | PHP 内置服务器路由：静态文件直出，其余交 `index.php` |
| `start.cmd` | 一键启动 |

## 本机沙箱补丁（升级前必读）

本机的 `is_writable()` 对工作区内的目录和文件**恒返回 false**，但实际可写。
MediaWiki 安装和运行时都靠它判断数据库是否只读，因此打了三处小补丁，
统一由环境变量 `MW_FORCE_TMPDIR` 开启（`start.cmd` 已设置）：

1. `mediawiki/includes/libs/filebackend/fsfile/TempFSFile.php:76` —— 允许显式指定临时目录
2. `mediawiki/includes/installer/Task/SqliteUtils.php:16` —— 跳过数据目录的 writable 检查
3. `mediawiki/includes/libs/rdbms/database/DatabaseSqlite.php:557` —— 跳过 SQLite 只读误判

**升级 MediaWiki 后这三处会被覆盖，需重新打补丁。**

## 与另外两套东西的关系

- `.llm-wiki/`：给 Agent 用的 OKF 知识库（工作记忆、检索），不是这个维基的数据源
- `site/`：`wiki-static/` 模板生成的静态站（双击 `site/index.html` 即可看），与真引擎并存、互不写对方

维基内容以 `data/wikidb.sqlite` 为准。要把 `.llm-wiki/` 里的条目搬进来，走 MediaWiki
的 API 或 `Special:Import`，不要把两个库混用。

## 技术细节

- 安装命令（重建时用）：
  `php maintenance/install.php "中国铁路维基" wikiadmin --pass ... --dbtype sqlite --dbpath <data 绝对路径> --dbname wikidb --server http://127.0.0.1:8080 --lang zh-hans`
  注意：不要传空值的 `--scriptpath`，CLI 会把下一个参数吃掉（首次安装踩过，`$wgScriptPath`
  已被手工改回 `""`）。
- Composer 依赖已装好，`composer.lock` 在 `mediawiki/` 下；重建时
  `php composer.phar install --no-dev --working-dir=mediawiki`。
- 上传目录 `mediawiki/images/` 可写；本地使用没有上传安全头，别对外暴露。
