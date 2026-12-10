#!/usr/bin/env python3
"""生成车站正文「接入线路」片段：tools/article_snippets/<id>.html。

数据全部取自 railway.db（计价里程 km_price，单位 km）：
  · 距起讫站：本站里程与线路首站、末站里程之差
  · 距相邻站：本站里程与站序前后两站里程之差
  · 上／下行：线路两端站中离北京更近的一端为上行端（国铁「去往北京为上行」）
  · 单／双线轨形：lines.main_tracks → 该站所处 line_ranges.main_tracks → 线路 note 的「单线／双线」→ 默认单线
  · 里程优先用本站笔记正文里已考据的工务里程（形如「距XX站123千米」），没有才回落到库内计价里程
缺里程的一侧写「待核」，本站即线路端点的一侧留空。

用法：
    python tools/build_adjacency_snippets.py --grades 特等          # 只做特等站
    python tools/build_adjacency_snippets.py --ids 12392,10001
    python tools/build_adjacency_snippets.py --grades 特等 --dry-run # 只打印，不落盘
"""
import argparse
import math
import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT.parent / "Train_Name" / "database" / "railway.db"
OUT = ROOT / "tools" / "article_snippets"
NOTES = ROOT / "notes" / "stations"

# 北京站坐标，用于判定线路的上行端（国铁规定：去往北京方向为上行）。
BEIJING = (39.9095, 116.4335)


def note_distances(body):
    """从笔记正文抓「距XX站123千米」这类已考据里程，返回 {站名: km}（同名多值则弃用）。"""
    found = {}
    patterns = (r"距([\u4e00-\u9fa5A-Za-z0-9]{2,8}?)(?:站)?(\d+(?:\.\d+)?)千米",
                r"[、，]([\u4e00-\u9fa5A-Za-z0-9]{2,8}?)(?:站)?(\d+(?:\.\d+)?)千米")
    for pattern in patterns:
        for m in re.finditer(pattern, body):
            name, km = m.group(1), float(m.group(2))
            found.setdefault(name, set()).add(km)
    return {k: next(iter(v)) for k, v in found.items() if len(v) == 1}


def load_notes():
    """读车站笔记 frontmatter 与正文，返回 {id: dict}。"""
    out = {}
    for path in sorted(NOTES.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        if not text.startswith("---"):
            continue
        end = text.index("\n---", 3)
        meta = {}
        for line in text[3:end].splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip()] = v.strip()
        if meta.get("type") == "station" and meta.get("id"):
            meta["_distances"] = note_distances(text[end:])
            out[meta["id"]] = meta
    return out


class Net:
    def __init__(self, con):
        self.con = con
        self.line_names = {}
        for table in ("lines", "connector_lines", "special_lines"):
            for row in con.execute("select line_id, name from " + table):
                self.line_names[row["line_id"]] = row["name"]
        self._station_name = {}
        self._station_pos = {}

    def name(self, sid):
        if sid not in self._station_name:
            row = self.con.execute("select name from stations where station_id=?", (sid,)).fetchone()
            if row is None:
                row = self.con.execute("select name from signal_halt where station_id=?", (sid,)).fetchone()
            n = row["name"] if row else str(sid)
            self._station_name[sid] = clean_name(n)
        return self._station_name[sid]

    def pos(self, sid):
        if sid not in self._station_pos:
            row = self.con.execute("select lat, lng from stations where station_id=?", (sid,)).fetchone()
            ok = row and row["lat"] is not None and row["lng"] is not None
            self._station_pos[sid] = (row["lat"], row["lng"]) if ok else None
        return self._station_pos[sid]

    def seq(self, line_id):
        return list(self.con.execute(
            "select seq, station_id, km_price from line_stations where line_id=? order by seq",
            (line_id,)))

    def line_meta(self, line_id):
        for table in ("lines", "connector_lines", "special_lines"):
            row = self.con.execute(
                "select * from " + table + " where line_id=?", (line_id,)).fetchone()
            if row is not None:
                return table, row
        return None, None

    def rails(self, line_id, station_seq):
        """该站所在位置的正线数目（1 单线 / 2 双线）。"""
        table, meta = self.line_meta(line_id)
        if meta is None:
            return 1
        v = meta["main_tracks"]
        if v in ("1", "2"):
            return int(v)
        if v == "multi":
            return 2
        for r in self.con.execute(
                "select from_station_id f, to_station_id t, main_tracks m from line_ranges "
                "where line_id=? and main_tracks is not null", (line_id,)):
            if r["m"] in ("1", "2", "multi"):
                lo, hi = self.seq_span(line_id, r["f"], r["t"])
                if lo is not None and lo <= station_seq <= hi:
                    return 2 if r["m"] == "multi" else int(r["m"])
        note = meta["note"] or ""
        if "单线" in note and "双线" not in note:
            return 1
        if "双线" in note:
            return 2
        return 1

    def seq_span(self, line_id, a, b):
        rows = self.seq(line_id)
        ia = next((r["seq"] for r in rows if r["station_id"] == a), None)
        ib = next((r["seq"] for r in rows if r["station_id"] == b), None)
        if ia is None or ib is None:
            return None, None
        return min(ia, ib), max(ia, ib)


def clean_name(name):
    """去掉库里的三态前缀：^=已关闭、*=工程名。"""
    return re.sub(r"^[\^*]+", "", name or "").strip()


def km(v):
    return "%.1fkm" % v if v is not None else None


def end_html(distance, stn, side, pending=False):
    """一个端头（距起讫站／距相邻站单侧）。"""
    if stn is None:
        return "<div></div>"
    arrow = "&#8592; " if side == "left" else ""
    tail = "" if side == "left" else " &#8594;"
    if distance is None:
        dist = '<span class="ibadj-km pending">%s待核%s</span>' % (arrow, tail)
    else:
        dist = '<span class="ibadj-km">%s%s%s</span>' % (arrow, km(distance), tail)
    stn_span = '<span class="ibadj-stn">%s</span>' % stn
    inner = dist + " " + stn_span if side == "left" else stn_span + " " + dist
    return '<div class="ibadj-end %s">%s</div>' % (side, inner)


def block(line_name, rails, up_is_left, left_end, right_end, left_adj, right_adj,
          has_left=True, has_right=True):
    left_rail_cls = "ibadj-rail" if has_left else "ibadj-rail placeholder"
    right_rail_cls = "ibadj-rail" if has_right else "ibadj-rail placeholder"
    left_dir = "上 行" if up_is_left else "下 行"
    right_dir = "下 行" if up_is_left else "上 行"
    left_dir_cls = "ibadj-dir" if has_left else "ibadj-dir placeholder"
    right_dir_cls = "ibadj-dir" if has_right else "ibadj-dir placeholder"
    unit = '<span class="ibadj-unit"><i class="rail"></i></span>'
    out = ['<div class="ibadj-block">']
    out.append('<div class="ij-row">%s<span class="ij-cap">距起讫站</span>%s</div>'
               % (left_end, right_end))
    out.append('<div class="ibadj-mid">')
    out.append('<span class="%s">%s</span>' % (left_dir_cls, left_dir))
    out.append('<span class="%s">%s</span>' % (left_rail_cls, unit * rails))
    out.append('<span class="ibadj-here"><div class="nm">%s</div></span>' % line_name)
    out.append('<span class="%s">%s</span>' % (right_rail_cls, unit * rails))
    out.append('<span class="%s">%s</span>' % (right_dir_cls, right_dir))
    out.append('</div>')
    out.append('<div class="ij-row">%s<span class="ij-cap">距相邻站</span>%s</div>'
               % (left_adj, right_adj))
    out.append('</div>')
    return "\n".join(out)


def station_blocks(net, sid, overrides=None):
    sid = int(sid)
    overrides = overrides or {}
    blocks = []
    rows = net.con.execute(
        "select line_id, seq, km_price from line_stations where station_id=? order by line_id",
        (sid,)).fetchall()
    for row in rows:
        line_id = row["line_id"]
        seqs = net.seq(line_id)
        here = [s for s in seqs if s["station_id"] == sid]
        if not here:
            continue
        idx = seqs.index(here[0])
        kp = here[0]["km_price"]
        first, last = seqs[0], seqs[-1]
        prev = seqs[idx - 1] if idx > 0 else None
        nxt = seqs[idx + 1] if idx + 1 < len(seqs) else None

        def diff(a, b):
            return None if a is None or b is None else abs(float(a) - float(b))

        def value(name, db_km):
            """笔记里已考据的工务里程优先，缺失回落到库内计价里程差。"""
            return overrides.get(name, db_km)

        p1, p2 = net.pos(first["station_id"]), net.pos(last["station_id"])
        if p1 and p2:
            d1 = (p1[0] - BEIJING[0]) ** 2 + (p1[1] - BEIJING[1]) ** 2
            d2 = (p2[0] - BEIJING[0]) ** 2 + (p2[1] - BEIJING[1]) ** 2
            up_is_left = d1 <= d2
        else:
            up_is_left = True
        self_first = first["station_id"] == sid
        self_last = last["station_id"] == sid
        if self_first and self_last:
            continue
        blocks.append(dict(
            name=net.line_names.get(line_id, str(line_id)),
            rails=net.rails(line_id, here[0]["seq"]),
            up_is_left=up_is_left,
            left_end=end_html(None if self_first else value(
                net.name(first["station_id"]), diff(kp, first["km_price"])),
                None if self_first else net.name(first["station_id"]), "left"),
            right_end=end_html(None if self_last else value(
                net.name(last["station_id"]), diff(kp, last["km_price"])),
                None if self_last else net.name(last["station_id"]), "right"),
            left_adj=end_html(value(net.name(prev["station_id"]), diff(kp, prev["km_price"]))
                              if prev else None,
                              net.name(prev["station_id"]) if prev else None, "left"),
            right_adj=end_html(value(net.name(nxt["station_id"]), diff(kp, nxt["km_price"]))
                               if nxt else None,
                               net.name(nxt["station_id"]) if nxt else None, "right"),
            has_left=not self_first,
            has_right=not self_last,
        ))
    return blocks


def render(sid, blocks):
    parts = ['<h2 id="接入线路">接入线路</h2>', '<div class="ij-section">']
    for b in blocks:
        parts.append(block(b["name"], b["rails"], b["up_is_left"],
                           b["left_end"], b["right_end"], b["left_adj"], b["right_adj"],
                           b["has_left"], b["has_right"]))
    parts.append("</div>")
    return "\n".join(parts) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--grades", default="", help="逗号分隔的车站等级，如 特等,一等")
    ap.add_argument("--ids", default="", help="逗号分隔的车站 id")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)

    if not DB.is_file():
        raise SystemExit("railway.db not found: %s" % DB)
    con = sqlite3.connect(str(DB))
    con.row_factory = sqlite3.Row
    net = Net(con)
    notes = load_notes()

    grades = [g for g in args.grades.split(",") if g]
    ids = [i for i in args.ids.split(",") if i]
    picked = []
    for sid, meta in sorted(notes.items(), key=lambda kv: int(kv[0])):
        if ids and sid not in ids:
            continue
        if grades and meta.get("station_grade") not in grades:
            continue
        picked.append(sid)
    if not picked:
        raise SystemExit("no station matched")

    OUT.mkdir(parents=True, exist_ok=True)
    written = empty = 0
    for sid in picked:
        blocks = station_blocks(net, sid, notes[sid].get("_distances"))
        name = notes[sid].get("name", sid)
        if not blocks:
            empty += 1
            print("SKIP %s %s：库内无线路归属" % (sid, name))
            continue
        html = render(sid, blocks)
        if args.dry_run:
            print("### %s %s" % (sid, name))
            print("\n".join("   %s rails=%d up_left=%s 起讫 %s | %s 相邻 %s | %s"
                            % (b["name"], b["rails"], b["up_is_left"],
                               b["left_end"], b["right_end"], b["left_adj"], b["right_adj"])
                            for b in blocks))
        else:
            (OUT / (sid + ".html")).write_text(html, encoding="utf-8", newline="\n")
            written += 1
    print("stations=%d written=%d no-line=%d" % (len(picked), written, empty))
    return 0


if __name__ == "__main__":
    sys.exit(main())
