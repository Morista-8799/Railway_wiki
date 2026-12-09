#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OpenRailwayMap / OSM 铁路股道 -> 矢量 SVG（数据直出，零失真）。

两个子命令：
  locate  用截图里的线路编号(ref)或地标名反查真实经纬度，确定 bbox
  export  用 bbox 抓 OSM 铁路股道，局部等距投影，输出 stroke 路径 SVG

只用标准库；Overpass 镜像带重试。典型流程见 ../SKILL.md。
"""
import argparse
import json
import math
import os
import ssl
import sys
import time
import urllib.parse
import urllib.request

MIRRORS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
]
UA = {"User-Agent": "RailwayWiki/1.0"}


def overpass(query, timeout=150, tries=6):
    """多镜像 + 退避重试；Overpass 经常 502/超时。"""
    ctx = ssl.create_default_context()
    data = urllib.parse.quote(query, safe="")
    last = None
    for attempt in range(tries):
        mirror = MIRRORS[attempt % len(MIRRORS)]
        try:
            req = urllib.request.Request(mirror + "?data=" + data, headers=UA)
            with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
                return json.load(r)["elements"]
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(min(4 * (attempt + 1), 20))
    raise RuntimeError("Overpass failed after %d tries: %s" % (tries, last))


def parse_bbox(s):
    a, b, c, d = [float(x) for x in s.split(",")]
    return a, b, c, d  # minlat, minlon, maxlat, maxlon


def cmd_locate(args):
    """反查线路编号/地标落点：打印每个 ref 的经纬度范围，用来定正确 bbox。"""
    q = ('[out:json][timeout:90];'
         'way["railway"]["ref"](%s);out tags center;' % args.area)
    els = overpass(q)
    from collections import defaultdict
    groups = defaultdict(list)
    for e in els:
        t = e.get("tags", {})
        c = e.get("center")
        if c:
            groups[t.get("ref")].append((c["lat"], c["lon"], t.get("name", "")))
    for ref in args.refs:
        rows = groups.get(ref, [])
        if not rows:
            print("ref %s: NOT FOUND" % ref)
            continue
        print("ref %s: count=%d lat %.5f..%.5f lon %.5f..%.5f" % (
            ref, len(rows),
            min(r[0] for r in rows), max(r[0] for r in rows),
            min(r[1] for r in rows), max(r[1] for r in rows)))
    if args.name:
        els2 = overpass('[out:json][timeout:60];'
                        'nwr["name"~"%s"](%s);out center tags;' % (args.name, args.area))
        for e in els2[:10]:
            c = e.get("center", {})
            print("name hit: lat %.5f lon %.5f" % (c.get("lat", 0), c.get("lon", 0)))


def cmd_export(args):
    bbox = parse_bbox(args.bbox)
    minla, minlo, maxla, maxlo = bbox
    selector = 'way["railway"="rail"]["service"="%s"](%s);out geom;' % (args.service, args.bbox)
    els = overpass("[out:json][timeout:120];" + selector)
    ways = [[(p["lon"], p["lat"]) for p in e.get("geometry", [])]
            for e in els if len(e.get("geometry", [])) >= 2]
    print("bbox=%s  yard ways=%d" % (args.bbox, len(ways)))
    if not ways:
        raise SystemExit("no ways; check bbox/service")

    los = [x for w in ways for x, y in w]
    las = [y for w in ways for x, y in w]
    lon0, lat0 = (min(los) + max(los)) / 2, (min(las) + max(las)) / 2
    # 局部等距投影：x 向东(米)，y 向下为正(米)
    kx = 111320 * math.cos(math.radians(lat0))
    ky = 110540

    def pr(x, y):
        return ((x - lon0) * kx, -(y - lat0) * ky)

    allp = [pr(x, y) for w in ways for x, y in w]
    xs = [p[0] for p in allp]
    ys = [p[1] for p in allp]
    pad = args.pad
    minx, maxx = min(xs) - pad, max(xs) + pad
    miny, maxy = min(ys) - pad, max(ys) + pad
    W, H = maxx - minx, maxy - miny
    s = min(args.width_px / W, args.height_px / H)
    Wp, Hp = int(W * s), int(H * s)
    sx = lambda x: (x - minx) * s
    sy = lambda y: (y - miny) * s

    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d">'
             % (Wp, Hp, Wp, Hp),
             '<rect width="100%" height="100%" fill="#ffffff"/>',
             '<g fill="none" stroke="%s" stroke-width="%s" stroke-linejoin="round" stroke-linecap="round">'
             % (args.color, args.stroke_width)]
    for w in ways:  # 一条不删：删线会丢股道、造出孤儿线
        d = "M" + " L".join("%.1f,%.1f" % (sx(pr(x, y)[0]), sy(pr(x, y)[1])) for x, y in w)
        parts.append('<path d="%s"/>' % d)
    parts += ["</g>", "</svg>"]
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(chr(10).join(parts))
    print("wrote %s  viewBox=%dx%d  extent lat %.5f..%.5f lon %.5f..%.5f"
          % (args.out, Wp, Hp, min(las), max(las), min(los), max(los)))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    loc = sub.add_parser("locate", help="用线路 ref/地标反查经纬度")
    loc.add_argument("--area", required=True, help="查询范围 minla,minlo,maxla,maxlon")
    loc.add_argument("--refs", nargs="*", default=[], help="线路编号，如 0028 1373 1374")
    loc.add_argument("--name", help="地标名(正则)，如 北辰西苑")
    loc.set_defaults(func=cmd_locate)

    exp = sub.add_parser("export", help="抓 yard 股道导出矢量 SVG")
    exp.add_argument("--bbox", required=True, help="minlat,minlon,maxlat,maxlon")
    exp.add_argument("--out", required=True, help="输出 SVG 路径")
    exp.add_argument("--service", default="yard", help="railway service 标签，默认 yard")
    exp.add_argument("--color", default="#1a1a1a")
    exp.add_argument("--stroke-width", default="1")
    exp.add_argument("--width-px", type=int, default=1000)
    exp.add_argument("--height-px", type=int, default=1600)
    exp.add_argument("--pad", type=int, default=15)
    exp.set_defaults(func=cmd_export)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
