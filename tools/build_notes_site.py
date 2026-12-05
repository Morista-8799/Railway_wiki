#!/usr/bin/env python3
"""Build ONE Wikipedia-style static site from notes/ and wiki-static/wiki/.

Output: site/. Skin assets live in tools/skin/ and are copied to site/assets/.
No RDF/SPARQL, no network at build time, no backend.
"""
from datetime import datetime
from html import escape
from pathlib import Path
import os
import re
import shutil

ROOT = Path(__file__).resolve().parents[1]
NOTES = ROOT / "notes"
ARTICLES = ROOT / "wiki-static" / "wiki"
SKIN = ROOT / "tools" / "skin"
OUT = ROOT / "site"

EXTRA_CSS = """
#search-suggestions{font-size:13px;color:#54595d}
"""

_SVG_OPEN = ('<svg class="mw-nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
             'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">')
ICON_HOME = _SVG_OPEN + '<path d="M3 10.5 12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-7H9v7H4a1 1 0 0 1-1-1z"/></svg>'
ICON_RANDOM = (_SVG_OPEN + '<rect x="3" y="3" width="18" height="18" rx="3"/>'
               '<circle cx="8.5" cy="8.5" r="1.1" fill="currentColor" stroke="none"/>'
               '<circle cx="15.5" cy="8.5" r="1.1" fill="currentColor" stroke="none"/>'
               '<circle cx="12" cy="12" r="1.1" fill="currentColor" stroke="none"/>'
               '<circle cx="8.5" cy="15.5" r="1.1" fill="currentColor" stroke="none"/>'
               '<circle cx="15.5" cy="15.5" r="1.1" fill="currentColor" stroke="none"/></svg>')
ICON_RECENT = (_SVG_OPEN + '<path d="M3.5 12a8.5 8.5 0 1 0 2.6-6.1L3 9"/><path d="M3 3v6h6"/>'
               '<path d="M12 7.5V12l3 2"/></svg>')


def parse(path):
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        return {}, text
    end = text.index("\n---\n", 4)
    meta = {}
    for line in text[4:end].splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, _, value = line.partition(":")
        meta[key.strip()] = value.strip().strip('"')
    return meta, text[end + 5:]


def inline(text, targets, refs=None):
    text = escape(text)
    text = re.sub(r"'''(.+?)'''", r"<strong>\1</strong>", text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)

    def wiki_link(match):
        title = match.group(1)
        label = match.group(3) or title
        target = targets.get(title)
        return f'<a href="{escape(target)}">{escape(label)}</a>' if target else escape(label)

    def md_link(match):
        label, file = match.group(1), match.group(2)
        stem = file[:-3] if file.endswith(".md") else file
        target = targets.get(stem)
        return f'<a href="{escape(target)}">{escape(label)}</a>' if target else escape(label)

    text = re.sub(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]", wiki_link, text)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", md_link, text)
    if refs:
        def cite(match):
            n = match.group(1)
            url = refs.get(n)
            return f'<sup><a href="{escape(url)}">[{n}]</a></sup>' if url else match.group(0)
        text = re.sub(r"\[(\d+)\]", cite, text)
    return text


def body_html(body, targets, refs=None):
    out, in_list = [], False
    def close_list():
        nonlocal in_list
        if in_list:
            out.append("</ul>")
            in_list = False
    for line in body.splitlines():
        line = line.strip()
        if not line:
            close_list()
            continue
        ref_def = re.match(r"^\*\s*\[(\d+)\]\s*(.*)$", line)
        if ref_def:
            close_list()
            n = ref_def.group(1)
            out.append(f'<p id="ref-{n}">[{n}] ' + inline(ref_def.group(2), targets) + '</p>')
            continue
        if line.startswith("## "):
            close_list()
            heading = line[3:]
            out.append(f'<h2 id="{escape(heading)}">{escape(heading)}</h2>')
        elif line.startswith("# ") or line.startswith("|-") or line.startswith("!"):
            continue
        elif line.startswith("|"):
            close_list()
            cells = [c.strip() for c in line.strip("|").split("||")]
            out.append("<tr>" + "".join("<td>" + inline(c, targets, refs) + "</td>" for c in cells) + "</tr>")
        elif line.startswith("- "):
            if not in_list:
                out.append("<ul>")
                in_list = True
            out.append("<li>" + inline(line[2:], targets, refs) + "</li>")
        else:
            close_list()
            out.append("<p>" + inline(line, targets, refs) + "</p>")
    close_list()
    html = "\n".join(out)
    return re.sub(r"(<tr>.*?</tr>\n)+", lambda m: '<table class="wikitable">' + m.group(0) + "</table>", html, flags=re.S)


def shell(title, here, inner, counts, source, page_kind="article"):
    root = here + "/" if here != "." else ""
    headings = re.findall(r"^## (.+)$", source, re.M)
    if not headings:
        headings = ["车站", "线路", "考据文章"]
    # 目录第一行固定为「概述」，指向页首标题；源里的一级标题不再入目录
    toc_items = '<li><a href="#firstHeading">概述</a></li>' + "".join(
        f'<li><a href="#{escape(h)}">{escape(h)}</a></li>' for h in headings)
    js = (
        "function doSearch(e){if(e)e.preventDefault();var v=document.getElementById('searchInput').value.trim();"
        + f"location.href='{root}index.html'+"
        "(v?'?q='+encodeURIComponent(v):'');return false;}"
        "function onSearchInput(e){var q=e.target.value.trim(),box=document.getElementById('search-suggestions');"
        "if(!q){box.style.display='none';box.replaceChildren();return;}box.replaceChildren();"
        "var item=document.createElement('div');item.className='suggestion-item';"
        "var t=document.createElement('span');t.className='suggestion-title';t.textContent='搜索：'+q;"
        "var s=document.createElement('span');s.className='suggestion-type';s.textContent='回车';"
        "item.appendChild(t);item.appendChild(s);item.onclick=function(){doSearch(null);};"
        "box.appendChild(item);box.style.display='block';}"
        "function handleSearchKey(e){var box=document.getElementById('search-suggestions');"
        "if(e.key==='Enter'){doSearch(e);}else if(e.key==='Escape'){box.style.display='none';}}"
        "function toggleTheme(){var dark=document.body.classList.toggle('wp-color-dark');"
        "try{localStorage.setItem('wp_color',dark?'dark':'light');}catch(e){}updateThemeIcon();}"
        "function updateThemeIcon(){var b=document.getElementById('themeToggle');"
        "if(b){var dark=document.body.classList.contains('wp-color-dark');"
        "b.setAttribute('aria-label',dark?'切换为浅色模式':'切换为深色模式');}}"
        "(function(){var c='light';try{c=localStorage.getItem('wp_color')||'light';}catch(e){}"
        "if(c==='dark')document.body.classList.add('wp-color-dark');updateThemeIcon();})();"
    )
    return (
        '<!doctype html><html lang="zh-Hans"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1.0">'
        f'<title>{escape(title)}</title>'
        f'<link rel="stylesheet" href="{root}assets/wikipedia-modern.css?v=54">'
        f'<link rel="icon" href="{root}assets/logo.svg">'
        f'<style>{EXTRA_CSS}</style></head>'
        f'<body class="wiki-page layout-wikipedia" data-page-kind="{page_kind}">'
        '<header class="mw-site-header">'
        f'<a class="mw-brand" href="{root}index.html">'
        f'<img src="{root}assets/logo.svg" alt="" width="40" height="40">'
        '<span class="mw-brand-text"><strong>中国铁路百科</strong></span></a>'
        '<div class="mw-search-box" id="p-search" role="search"><form onsubmit="return doSearch(event)">'
        '<input type="search" id="searchInput" class="mw-search-input" placeholder="搜索维基" size="36" '
        'oninput="onSearchInput(event)" onkeydown="handleSearchKey(event)">'
        '<button class="mw-search-btn" type="submit">搜索</button></form>'
        '<div id="search-suggestions" class="search-suggestions" style="display:none"></div></div>'
        '<div class="mw-header-links">'
        f'<a href="{root}index.html">关于本站</a><a href="{root}index.html">条目索引</a></div>'
        '</header>'
        '<div class="mw-layout">'
        '<aside id="mw-navigation" class="mw-toc-sidebar">'
        '<div class="portal mw-side-nav"><h3>浏览</h3><ul>'
        f'<li><a href="{root}index.html">{ICON_HOME}首页</a></li>'
        f'<li><a href="{root}index.html">{ICON_RANDOM}随机条目</a></li>'
        f'<li><a href="{root}recent.html">{ICON_RECENT}最近更改</a></li></ul></div>'
        '<div class="mw-toc-head"><strong>目录</strong></div>'
        f'<ul id="toc-list" class="mw-toc-list">{toc_items}</ul></aside>'
        '<main id="content" class="mw-body" role="main"><div class="page-shell layout-wikipedia">'
        '<div id="view-read-content" class="wiki-view-pane">'
        + inner +
        '</div>'
        '<footer class="wiki-footer"><p>Powered by the <a href="https://github.com/wazootech/wiki">Wiki CLI</a> · '
        '源文本：<code>notes/</code> 与 <code>wiki-static/wiki/</code></p></footer>'
        '</div></main>'
        '<button id="themeToggle" class="theme-toggle" type="button" onclick="toggleTheme()" '
        'aria-label="切换为深色模式" title="切换深色 / 浅色">'
        '<svg class="icon-moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<path d="M20 14.5A8.5 8.5 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"/></svg>'
        '<svg class="icon-sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" aria-hidden="true">'
        '<circle cx="12" cy="12" r="4.2"/>'
        '<path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2'
        'M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>'
        '</button></div>'
        f'<script>{js}</script>'
        '</body></html>')

def page_inner(title, meta, body, here, targets, related):
    refs = {}
    for n, line in re.findall(r"^\*\s*\[(\d+)\]\s*(.*)$", body, re.M):
        m = re.search(r"https?://[^\s。；;，,、]+", line)
        if m:
            refs[n] = m.group(0).rstrip(".,;)")
    kind = meta["type"]
    cat = "车站" if kind == "station" else "线路" if kind == "line" else "考据文章"
    if kind == "article":
        src = f"wiki-static/wiki/{meta['id']}.md"
        rows = [("栏目", escape(meta.get("schema:articleSection", ""))), ("源", f"<code>{escape(src)}</code>")]
    else:
        folder = "stations" if kind == "station" else "lines"
        src = f"notes/{folder}/{int(meta['id']) // 1000}/{meta['id']}.md"
        rows = [("类型", cat), ("id", meta["id"]), ("源", f"<code>{escape(src)}</code>")]
        for key in ("tmis", "telecode", "station_grade", "status", "km_price"):
            if key in meta and meta[key] and meta[key] != "NULL":
                rows.append((key, escape(meta[key])))
    infobox = '<table class="infobox" style="border-collapse:collapse"><tbody>'
    infobox += f'<tr><th colspan="2" style="background:#eaecf0;padding:8px">{escape(title)}</th></tr>'
    infobox += '<tr><td colspan="2" class="infobox-image">'
    infobox += '<div class="infobox-image-placeholder">暂无图片</div></td></tr>'
    infobox += "".join(f'<tr><th style="text-align:left;padding:4px 8px">{escape(k)}</th>'
                       f'<td style="padding:4px 8px">{v}</td></tr>' for k, v in rows)
    infobox += "</tbody></table>"
    catlinks = ('<div class="catlinks"><span class="catlinks-label">分类：</span>'
                f'<ul class="catlinks-list"><li class="catlinks-item"><a href="{here}/index.html">{cat}</a></li></ul></div>')
    rel = ("<h2>相关条目</h2><ul>" + "".join(
        f'<li><a href="{escape(targets[t])}">{escape(t)}</a></li>' for t in related if t in targets) + "</ul>") if related else ""
    return (
        '<div class="mw-title-row">'
        f'<h1 class="firstHeading" id="firstHeading">{escape(title)}</h1>'
        '</div>'
        '<article id="article-top">' + infobox + body_html(body, targets, refs) + rel + '</article>'
        + catlinks)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    assets = OUT / "assets"
    assets.mkdir(exist_ok=True)
    for src in SKIN.iterdir():
        if src.is_file():
            shutil.copyfile(src, assets / src.name)

    sources = []
    mtimes = {}
    for path in sorted(NOTES.glob("**/*.md")):
        if path.name == "README.md":
            continue
        meta, body = parse(path)
        kind, id_ = meta.get("type"), meta.get("id")
        if kind not in ("station", "line") or not id_:
            continue
        title = meta.get("name", "") + ("站" if kind == "station" else "")
        rel = Path(kind + "s") / str(int(id_) // 1000) / (id_ + ".html")
        sources.append((title, rel, meta, body))
        mtimes[title] = path.stat().st_mtime

    for path in sorted(ARTICLES.glob("*.md")):
        meta, body = parse(path)
        if meta.get("type") != "schema:Article":
            continue
        title = next((l[2:].strip() for l in body.splitlines() if l.startswith("# ")), path.stem)
        meta = dict(meta, type="article", id=path.stem, name=title)
        rel = Path("articles") / path.stem / "index.html"
        sources.append((title, rel, meta, body))
        mtimes[title] = path.stat().st_mtime

    counts = (sum(1 for _, _, m, _ in sources if m["type"] == "station"),
              sum(1 for _, _, m, _ in sources if m["type"] == "line"),
              sum(1 for _, _, m, _ in sources if m["type"] == "article"))
    targets = {t: os.path.relpath(str(OUT / r), str(OUT)).replace(os.sep, "/") for t, r, _, _ in sources}
    targets.update({m["id"]: targets[t] for t, _, m, _ in sources if m["type"] == "article"})

    article_names = {m["id"]: t for t, _, m, _ in sources if m["type"] == "article"}
    for title, rel, meta, body in sources:
        target = OUT / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        here = os.path.relpath(str(OUT), str(target.parent)).replace(os.sep, "/")
        links = [article_names.get(x.strip(), x.strip()) for x in meta.get("links", "").split(",") if x.strip()]
        def local(t):
            return os.path.relpath(str(OUT / targets[t]), str(target.parent)).replace(os.sep, "/")
        local_targets = {}
        for t in list(re.findall(r"\[\[([^\]|]+)", body)) + list(re.findall(r"\[([^\]]+)\]\(([^)]+)\)", body)):
            key = t[1][:-3] if isinstance(t, tuple) else t
            if key in targets:
                local_targets[key] = local(key)
        local_targets.update({t: local(t) for t in links if t in targets})
        inner = page_inner(title, meta, body, here, local_targets, links)
        target.write_text(shell(title, here, inner, counts, body), encoding="utf-8", newline="\n")

    index_md = ARTICLES / "index.md"
    if index_md.exists():
        index_source = index_md.read_text(encoding="utf-8")
        _, index_body = parse(index_md)
    else:
        index_source = "# 中国铁路百科\n"
        index_body = index_source
    index_title = next((l[2:].strip() for l in index_body.splitlines() if l.startswith("# ")), "中国铁路百科")
    def entries(pred):
        return "".join(f'<li><a href="{escape(targets[t])}">{escape(t)}</a></li>'
                       for t, _, m, _ in sorted(sources, key=lambda x: x[0]) if pred(m))
    inner = (
        '<div class="mw-title-row">'
        f'<h1 class="firstHeading" id="firstHeading">{escape(index_title)}</h1>'
        '</div>'
        f'<h2 id="stations">车站（{counts[0]}）</h2><ul>{entries(lambda m: m["type"] == "station")}</ul>'
        f'<h2 id="lines">线路（{counts[1]}）</h2><ul>{entries(lambda m: m["type"] == "line")}</ul>'
        f'<h2 id="articles">考据文章（{counts[2]}）</h2><ul>{entries(lambda m: m["type"] == "article")}</ul>')
    index = shell(index_title, ".", inner, counts, index_source, page_kind="index")
    index = index.replace("</body></html>",
        "<script>(function(){var q=new URLSearchParams(location.search).get('q')||'';"
        "document.getElementById('searchInput').value=q;if(!q)return;var v=q.toLowerCase();"
        "document.querySelectorAll('#content li').forEach(function(li){"
        "li.style.display=li.textContent.toLowerCase().includes(v)?'':'none';});})();</script>"
        "</body></html>")
    (OUT / "index.html").write_text(index, encoding="utf-8", newline="\n")

    recent = sorted(sources, key=lambda s: mtimes.get(s[0], 0), reverse=True)[:50]
    recent_items = "".join(
        f'<li><a href="{escape(targets[t])}">{escape(t)}</a>'
        f'<span class="mw-recent-date">{datetime.fromtimestamp(mtimes.get(t, 0)).strftime("%Y-%m-%d")}</span></li>'
        for t, _, _, _ in recent)
    recent_inner = (
        '<div class="mw-title-row">'
        '<h1 class="firstHeading" id="firstHeading">最近更改</h1></div>'
        '<h2>最近更新的条目</h2><ul class="mw-recent-list">'
        + recent_items + '</ul>')
    recent_source = "# 最近更改\n## 最近更新的条目\n"
    (OUT / "recent.html").write_text(
        shell("最近更改", ".", recent_inner, counts, recent_source), encoding="utf-8", newline="\n")
    print(f"built {len(sources)} pages + index + recent to {OUT.relative_to(ROOT)} "
          f"({counts[0]} stations, {counts[1]} lines, {counts[2]} articles)")


if __name__ == "__main__":
    main()

