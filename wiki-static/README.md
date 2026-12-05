# Wiki Wikipedia Template

A semantic markdown knowledge base with a **Wikipedia-themed layout**, built with the [Wiki CLI](https://github.com/wazootech/wiki).

## Train_Wiki 的构建方式（纯静态，无后端）

以下命令都在 `D:\Workplace\Train_Wiki` 下执行；`site/` 是本目录产物，不要手工编辑。

- 条目在 `wiki-static/wiki/`，文件名必须是 ASCII（`wiki.yml` 的 `filename_pattern` 要求）；
  标题取自正文第一个 `#` 标题，语义 frontmatter 用 `type: schema:Article`。
- Bun 已随目录提供：`wiki-static/bun/bun.exe`（从 npm 包 `@oven/bun-windows-x64` 取出，未装到系统）。
- 一条命令重建（输出直接替换 `site/`）：

```powershell
Push-Location wiki-static
./bun/bun.exe build.ts --output-dir ../site
Pop-Location
python wiki-static/localize.py site
```

`wiki.yml` 的 `base_url` 必须是 `/`（模板以网站根生成链接）；`localize.py` 负责把产物里的
根绝对路径改成相对路径，这样 `site/index.html` 双击就能看，不需要任何服务。
它同时把首页标题从 "All Pages" 改成本地化的「首页」。

原先手工渲染的 `tools/wiki_site.py` 已退役，`site/` 现在由本模板生成。
本目录与 `wiki-engine/` 是两套独立的维基，不要混用数据源。

## Adding to an existing project

You don't need to start from scratch — add Wikipedia-themed wiki pages to any existing markdown project in a few steps.

### 1. Install the Wiki CLI

```bash
pip install wazootech-wiki==0.7.2
```

The theme build additionally needs [Bun](https://bun.sh) (`bun --version`).

### 2. Create a `wiki.yml` config

Place this at your project root:

```yaml
wiki:
  input:
    - wiki
  assets:
    - assets
  filename_pattern: "[A-Za-z0-9_()-]+\\.md"

graph:
  content_predicate: schema:articleBody
  context:
    "@vocab": https://schema.org/
    schema: https://schema.org/
    wiki: https://your-site.example/
    wazoo: https://schema.wazoo.dev/
    foaf: http://xmlns.com/foaf/0.1/
    sh: http://www.w3.org/ns/shacl#
    xsd: http://www.w3.org/2001/XMLSchema#

site:
  layout: layouts/wikipedia.html
  base_url: /wiki
  url_style: dir

link:
  style: standard

check:
  missing_layout_file: error
  frontmatter_schema: error
  missing_schema_ref: error

lint:
  broken_links: error
  filename_pattern: error
  link_style: error

fmt:
  textWrap: never
  newLineKind: lf
```

### 3. Copy the build files from this repo

```
cp -r layouts .
cp -r assets .
cp build.ts package.json bunfig.toml .
```

You need `build.ts`, `package.json`, `bunfig.toml`, `layouts/wikipedia.html`, `assets/wikipedia.css`, `assets/wikipedia.js`, and `assets/logo.svg`.

### 4. Add semantic frontmatter to your markdown

In `wiki/Your_Page.md`:

```markdown
---
type: schema:Person
schema:givenName: Your
schema:familyName: Name
---

# Your Name

Your content here.
```

Properties in frontmatter render as a Wikipedia-style infobox. See `wiki/Ethan_Davidson.md` for a full example.

### 5. Build

```bash
bun install
bun build.ts
```

Output goes to `_site/`. The built pages land under a folder matching your `site.base_url` (e.g. `_site/wiki/index.html` with the config above). Open it in a browser.

### 6. (Optional) Add CI checks

Copy `.github/workflows/ci.yml` from this repo to run `wiki fmt --check`, `wiki check --strict`, `wiki lint --strict`, and `wiki render --check` on every push.

## Layout

- `wiki.yml` — Wiki configuration, namespace prefixes, and `fmt` defaults.
- `wiki/` — Contains markdown files with semantic frontmatter.
- `assets/` — Static assets (CSS, JS, logo) for the Wikipedia theme.
- `layouts/` — Token-based layout template for the Wikipedia theme.
- `build.ts` — Build script rendering the theme via `@wazoo/wiki/theme`.
- `package.json` — The build's pinned dependencies.
- `bunfig.toml` — Where Bun fetches JSR packages, and the release delay.
- `queries/` — Saved SPARQL queries for recurring questions.
- `.gitattributes` — Forces LF line endings so `wiki fmt` results are stable on every platform.

## Commands

- **Build** (Wikipedia theme):
  ```bash
  bun build.ts
  ```
- **Preview** (build locally, then serve the output folder):
  ```bash
  bun build.ts --output-dir _site
  python -m http.server -d _site
  ```
- **Check** (integrity: SHACL, JSON Schema, route safety):
  ```bash
  wiki -c wiki.yml check --strict
  ```
- **Lint** (conventions: broken links, filename pattern, heading style):
  ```bash
  wiki -c wiki.yml lint --strict
  ```
- **Format** (mechanical markdown layout):
  ```bash
  wiki -c wiki.yml fmt
  ```

`wiki serve` uses the Wiki CLI's built-in layout, which only knows the default token set — this theme's extra tokens (infobox, TOC, backlinks, categories, metadata) render via `bun build.ts`. Use the build + static-server preview above for the full theme.

## Deployment

This wiki builds to a static site. Any provider that serves static files works.

### GitHub Pages (preferred)

1. Go to **Settings &rarr; Pages &rarr; Source: GitHub Actions**
2. Push to the default branch &mdash; the `.github/workflows/deploy.yml` workflow builds and deploys automatically
3. Your site appears at `https://{org}.github.io/{repo}/`

### Vercel

1. Import this repo at [vercel.com/new](https://vercel.com/new)
2. **Build command:** `bun install && bun build.ts --output-dir .vercel/output`
3. **Output directory:** `.vercel/output`
4. Deploy

### Netlify

1. Import this repo at [app.netlify.com/start](https://app.netlify.com/start)
2. **Build command:** `bun install && bun build.ts`
3. **Publish directory:** `_site`
4. Deploy

### Cloudflare Pages

1. Import this repo in the Cloudflare dashboard
2. **Build command:** `bun install && bun build.ts`
3. **Output directory:** `_site`
4. Deploy

Every provider above runs the Bun build, so its build image needs Bun. Make sure your `site.base_url` in `wiki.yml` matches where the site is
served from (`/` for a custom domain or root path).
