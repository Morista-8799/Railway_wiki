#!/usr/bin/env python3
"""增量构建：只重新生成指定条目的 HTML，不碰 index/random/recent/assets。

复用 build_notes_site.py 的解析与渲染函数，保证产物与全量构建逐字节一致。

用法：
    python tools/build_page.py notes/stations/A丈亭站.md
    python tools/build_page.py 12392                  # 按 id 定位
    python tools/build_page.py 大同站                  # 按标题定位
    python tools/build_page.py <target> [<target> ...] # 多个
"""
import os
import re
import shutil
import sys
from pathlib import Path

import build_notes_site as B


def scan_sources():
    """与 build_notes_site.main() 相同的扫描顺序与过滤条件。"""
    sources, mtimes = [], {}
    for path in sorted(B.NOTES.glob("**/*.md")):
        if path.name == "README.md":
            continue
        meta, body = B.parse(path)
        kind, id_ = meta.get("type"), meta.get("id")
        if kind not in ("station", "line") or not id_:
            continue
        title = meta.get("name", "") + ("站" if kind == "station" else "")
        rel = B.note_rel(path, kind)
        sources.append((title, rel, dict(meta, _path=str(path)), body))
        mtimes[title] = path.stat().st_mtime
    for path in sorted(B.ARTICLES.glob("*.md")):
        meta, body = B.parse(path)
        if meta.get("type") != "schema:Article":
            continue
        title = next((l[2:].strip() for l in body.splitlines() if l.startswith("# ")), path.stem)
        meta = dict(meta, type="article", id=path.stem, name=title, _path=str(path))
        rel = Path("articles") / path.stem / "index.html"
        sources.append((title, rel, meta, body))
        mtimes[title] = path.stat().st_mtime
    for path in sorted(B.ORGANIZATIONS.glob("*.md")):
        meta, body = B.parse(path)
        if meta.get("type") != "organization":
            continue
        title = next((l[2:].strip() for l in body.splitlines() if l.startswith("# ")), path.stem)
        meta = dict(meta, type="organization", id=path.stem, name=title, _path=str(path))
        rel = Path("organizations") / path.stem / "index.html"
        sources.append((title, rel, meta, body))
        mtimes[title] = path.stat().st_mtime
    for path in sorted(B.DISAMBIGUATIONS.glob("*.md")):
        if path.name.startswith("_"):
            continue
        meta, body = B.parse(path)
        if meta.get("type") != "disambiguation":
            continue
        title = meta.get("name") or next(
            (l[2:].strip() for l in body.splitlines() if l.startswith("# ")), path.stem)
        meta = dict(meta, type="disambiguation", id=path.stem, name=title, _path=str(path))
        rel = Path("disambiguations") / path.stem / "index.html"
        sources.append((title, rel, meta, body))
        mtimes[title] = path.stat().st_mtime
    return sources, mtimes


def note_path(meta):
    """由 meta 反推笔记源文件路径。"""
    # 扫源时记录过实际路径；车站笔记已扁平命名，不能由 id 推出路径。
    if meta.get("_path"):
        return Path(meta["_path"])
    if meta["type"] == "article":
        return B.ARTICLES / (meta["id"] + ".md")
    if meta["type"] == "organization":
        return B.ORGANIZATIONS / (meta["id"] + ".md")
    if meta["type"] == "disambiguation":
        return B.DISAMBIGUATIONS / (meta["id"] + ".md")
    folder = "stations" if meta["type"] == "station" else "lines"
    # 文件名已改为 H1 标题，不能由 id 推出；按 id 在目录内查找。
    for p in (B.NOTES / folder).glob("*.md"):
        m, _ = B.parse(p)
        if m.get("id") == meta.get("id"):
            return p
    raise SystemExit(f"找不到 id={meta.get('id')} 的笔记：{folder}/")


def resolve(arg, sources):
    """把命令行参数解析为 sources 中的条目列表。"""
    arg = arg.strip()
    if "/" in arg or "\\" in arg or arg.endswith(".md"):
        p = Path(arg)
        if not p.is_absolute():
            p = B.ROOT / p
        try:
            p = p.resolve()
        except OSError:
            pass
        hits = [s for s in sources if note_path(s[2]).resolve() == p]
        if hits:
            return hits
    if arg.isdigit():
        hits = [s for s in sources if s[2].get("id") == arg]
        if hits:
            return hits
    hits = [s for s in sources if s[0] == arg]
    if hits:
        return hits
    name = arg[:-1] if arg.endswith("站") else arg
    hits = [s for s in sources if s[2].get("name") == name]
    if hits:
        return hits
    return [s for s in sources if arg in s[0]]


def ensure_assets():
    """首次构建（site/assets 缺失）时补齐皮肤，日常增量不复制。"""
    assets = B.OUT / "assets"
    if (assets / "wikipedia-modern.css").exists():
        return
    if not B.SKIN.is_dir():
        raise SystemExit(f"skin folder not found: {B.SKIN} (set WIKI_SKIN)")
    assets.mkdir(parents=True, exist_ok=True)
    for src in sorted(B.SKIN.rglob("*")):
        if src.is_file():
            shutil.copyfile(src, assets / src.name)
    logo = B.SKIN_ROOT / "logo.svg"
    if logo.is_file():
        shutil.copyfile(logo, assets / logo.name)


def build_one(source, targets, article_names, counts):
    """按 build_notes_site.main() 的单页逻辑生成一个 HTML。"""
    title, rel, meta, body = source
    body = B.strip_private(body)  # 与全量构建一致：不发布参考文献节、临时区与引用定义
    target = B.OUT / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    here = os.path.relpath(str(B.OUT), str(target.parent)).replace(os.sep, "/")
    links = [article_names.get(x.strip(), x.strip())
             for x in meta.get("links", "").split(",") if x.strip()]
    def local(t):
        return os.path.relpath(str(B.OUT / targets[t]), str(target.parent)).replace(os.sep, "/")
    local_targets = {}
    for t in (re.findall(r"\[\[([^\]|]+)", body)
              + re.findall(r"\[([^\]]+)\]\(([^)]+)\)", body)):
        key = B.md_key(t[1]) if isinstance(t, tuple) else t
        if key in targets:
            local_targets[key] = local(key)
    local_targets.update({t: local(t) for t in links if t in targets})
    inner, infobox = B.page_inner(title, meta, body, here, local_targets, links)
    page_kind = "disambiguation" if meta["type"] == "disambiguation" else "article"
    html = B.shell(title, here, inner, counts, body, page_kind=page_kind, infobox=infobox)
    target.write_text(html, encoding="utf-8", newline="\n")
    return target


def main(argv):
    if not argv:
        print("用法: python tools/build_page.py <笔记路径|id|标题> [...]")
        print("例:   python tools/build_page.py notes/stations/A丈亭站.md")
        return 2
    ensure_assets()
    sources, mtimes = scan_sources()
    targets = {t: os.path.relpath(str(B.OUT / r), str(B.OUT)).replace(os.sep, "/")
               for t, r, _, _ in sources}
    targets.update({m["id"]: targets[t] for t, _, m, _ in sources
                    if m["type"] in ("article", "organization", "disambiguation")})
    # 与全量构建一致：md 相对链接按 notes/ 下的路径键解析。
    targets.update({B.md_key(str(Path(m["_path"]).relative_to(B.NOTES))): targets[t]
                    for t, _, m, _ in sources if m.get("_path")})
    article_names = {m["id"]: t for t, _, m, _ in sources if m["type"] == "article"}
    counts = (sum(1 for _, _, m, _ in sources if m["type"] == "station"),
              sum(1 for _, _, m, _ in sources if m["type"] == "line"),
              sum(1 for _, _, m, _ in sources if m["type"] == "article"))
    built, seen, missing = [], set(), []
    for arg in argv:
        hits = resolve(arg, sources)
        if not hits:
            missing.append(arg)
            continue
        for s in hits:
            if s[0] in seen:
                continue
            seen.add(s[0])
            built.append(build_one(s, targets, article_names, counts))
    if missing:
        print("未找到: " + ", ".join(missing), file=sys.stderr)
    if not built:
        return 1
    print("built %d page(s): %s" % (
        len(built), ", ".join(t.relative_to(B.ROOT).as_posix() for t in built)))
    return 0 if not missing else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
