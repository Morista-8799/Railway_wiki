#!/usr/bin/env python3
"""notes/**/*.md -> MediaWiki wikitext (publish view).

Reads the note source files under notes/, renders wikitext into
wiki-engine/tmp/gen/, and writes a UTF-8 manifest (title<TAB>file).
Does not touch MediaWiki itself: use the printed edit.php command to publish.
"""
from pathlib import Path
from xml.sax.saxutils import escape
import argparse
import re

ROOT = Path(__file__).resolve().parents[1]
NOTES = ROOT / "notes"
OUT = ROOT / "wiki-engine" / "tmp" / "gen"

STATION_FIELDS = [
    ("name", "名称", "railway.db / stations.name"),
    ("tmis", "TMIS 码", "railway.db / stations.tmis"),
    ("telecode", "电报码", "railway.db / stations.telecode"),
    ("pinyin_abbr", "拼音码", "railway.db / stations.pinyin_abbr"),
    ("station_grade", "等级（现行口径）", "railway.db / stations.station_grade"),
    ("status", "状态", "railway.db / stations.status"),
    ("build_year", "建成年", "railway.db / stations.build_year"),
    ("address", "地址", "railway.db / stations.address"),
    ("admin_org", "管辖", "railway.db / stations.admin_org"),
    ("platform_scale", "站场规模", "railway.db / stations.platform_scale"),
]
LINE_FIELDS = [
    ("name", "名称", "railway.db / lines.name"),
    ("id", "line_id", "railway.db / lines.line_id"),
    ("category", "类别", "railway.db / lines.category"),
    ("technical", "技术等级", "railway.db / lines.technical"),
    ("design_speed_kmh", "设计速度", "railway.db / lines.design_speed_kmh"),
    ("electrified", "电气化", "railway.db / lines.electrified"),
    ("grade", "等级", "railway.db / lines.grade"),
    ("status", "状态", "railway.db / lines.status"),
    ("km_price", "计价里程 km_price", "railway.db / lines.km_price"),
    ("km", "工务里程 km", "railway.db / lines.km"),
    ("build_year", "建成年", "railway.db / lines.build_year"),
]


def parse(path):
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        raise ValueError(f"{path}: missing frontmatter")
    end = text.index("\n---\n", 4)
    meta = {}
    for line in text[4:end].splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, _, value = line.partition(":")
        meta[key.strip()] = value.strip().strip('"')
    body = text[end + 5:]
    m = re.search(r"^## 笔记\s*\n(.*)$", body, re.S | re.M)
    paras = []
    if m:
        paras = [p.strip() for p in re.split(r"\n\s*\n", m.group(1).strip()) if p.strip()]
    return meta, paras


def display(value):
    if value in (None, "", "NULL", "null"):
        return "未录入（NULL）"
    return value


def make_table(meta, fields):
    rows = ['{| class="wikitable"', "! 项目 !! 内容 !! 来源"]
    for key, label, source in fields:
        if key not in meta:
            continue
        rows.append("|-")
        rows.append(f"| {label} || {display(meta[key])} || {source}")
    rows.append("|}")
    return "\n".join(rows)


def render(meta, paras):
    kind = meta["type"]
    is_station = kind == "station"
    name = meta["name"] + ("站" if is_station else "")
    out = []
    if paras:
        intro = paras[0].replace(name, f"'''{name}'''", 1)
        out.append(intro)
    else:
        out.append(f"'''{name}'''")
    out.append("")
    out.append("== 基本信息 ==")
    out.append(make_table(meta, STATION_FIELDS if is_station else LINE_FIELDS))
    out.append("")
    if len(paras) > 1:
        out.append("== 笔记 ==")
        out.extend(paras[1:])
        out.append("")
    out.append("== 口径说明 ==")
    folder = "stations" if is_station else "lines"
    folder_id = int(meta['id']) // 1000
    out.append(f"* 上表结构化字段以 railway.db / {meta.get('source_table', '')} 为准；笔记原文见 notes/{folder}/{folder_id}/{meta['id']}.md。")
    if is_station:
        out.append("* 等级为数据库现行口径；未标注年份的历史等级不作推断。")
    else:
        out.append("* 里程须区分工务里程 km 与计价里程 km_price；本页工务里程未录入，不推断。")
        out.append("* 前缀三态：无前缀为运营中，* 为工程名/未建成，^ 为已关闭。")
        if meta.get("history_ref"):
            out.append(f"* 历史沿革叙述取自 {meta['history_ref']}。")
    out.append("")
    links = [x.strip() for x in meta.get("links", "").split(",") if x.strip()]
    if links:
        out.append("== 相关 ==")
        out.extend(f"* [[{x}]]" for x in links)
        out.append("")
    out.append(f"[[Category:{'车站' if is_station else '线路'}]]")
    return "\n".join(out) + "\n"


def xml_dump(pages):
    out = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<mediawiki xmlns="http://www.mediawiki.org/xml/export-0.11/" version="0.11" xml:lang="zh-hans">',
    ]
    for i, (title, text) in enumerate(pages, start=1):
        out.extend([
            "  <page>",
            f"    <title>{escape(title)}</title>",
            "    <ns>0</ns>",
            f"    <id>{1000000 + i}</id>",
            "    <revision>",
            f"      <id>{2000000 + i}</id>",
            "      <timestamp>2026-12-04T12:00:00Z</timestamp>",
            "      <contributor><username>Maintenance script</username><id>0</id></contributor>",
            "      <text xml:space=\"preserve\">" + escape(text) + "</text>",
            "      <comment>generated from notes/</comment>",
            "    </revision>",
            "  </page>",
        ])
    out.append("</mediawiki>")
    return "\n".join(out) + "\n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dump", action="store_true",
                        help="write one MediaWiki XML dump instead of per-page wikitext")
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    pages, manifest = [], []
    for path in sorted(NOTES.glob("**/*.md")):
        if path.name == "README.md":
            continue
        meta, paras = parse(path)
        kind = meta["type"]
        if kind not in ("station", "line"):
            raise ValueError(f"{path}: unknown type {kind}")
        title = meta["name"] + ("站" if kind == "station" else "")
        text = render(meta, paras)
        if args.dump:
            pages.append((title, text))
        else:
            filename = f"{kind}_{meta['id']}.wiki"
            (OUT / filename).write_text(text, encoding="utf-8")
            manifest.append(f"{title}\t{filename}")
        print(f"{title} <- {path.relative_to(ROOT)}  ({len(paras)} paragraphs)")
    if args.dump:
        target = OUT / "pages.xml"
        with target.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(xml_dump(pages))
        print(f"\nwrote XML dump {target.relative_to(ROOT)} with {len(pages)} pages")
        print("dry-run: php maintenance/importDump.php --dry-run <dump>")
    else:
        (OUT / "manifest.txt").write_text("\n".join(manifest) + "\n", encoding="utf-8")
        print(f"\nwrote {len(manifest)} pages to {OUT.relative_to(ROOT)}")
        print("publish with: powershell -ExecutionPolicy Bypass -File tools/publish_pages.ps1")


if __name__ == "__main__":
    main()
