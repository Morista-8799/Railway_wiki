#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""截图线路 -> 真正的矢量线条 SVG（忠实 + 平滑）。

流程：按颜色提取线路 -> 闭运算补上被文字打断的断口 -> Zhang-Suen 骨架化取中线
-> 骨架追踪成链（穿过道岔分叉、过滤文字短噪点）-> RDP 简化 + 二次贝塞尔平滑
-> 输出 stroke 路径。每条线都是连续平滑的矢量曲线，无锯齿、无位图痕迹。

用法:
  python tools/vectorize_tracks.py <输入图片> <输出.svg> [--scale N] [--min-len N]

颜色阈值按 OpenRailwayMap 配色设定，见 color_masks()。
"""
import argparse
import numpy as np
from PIL import Image

STYLE = {
    "orange": ("#e66100", 4.0, 1.0, 3),   # color, width, rdp-eps, close-iters
    "red":    ("#d40000", 2.2, 0.6, 1),
    "black":  ("#1a1a1a", 1.7, 0.8, 1),
}

def color_masks(a):
    R, G, B = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    orange = ((R > 150) & (G > 55) & (G < 175) & (B < 95)
              & ((R - G) > 60) & ((G - B) > 15))
    red = ((R > 140) & (G < 95) & (B < 95)
           & ((R - G) > 70) & ((R - B) > 70))
    black = (R < 95) & (G < 95) & (B < 95)
    return [("orange", orange), ("red", red), ("black", black)]

def dilate(mask):
    p = np.pad(mask, 1); h, w = mask.shape
    out = np.zeros_like(mask)
    for di in (-1, 0, 1):
        for dj in (-1, 0, 1):
            out |= p[1+di:1+di+h, 1+dj:1+dj+w]
    return out

def erode(mask):
    p = np.pad(mask, 1, constant_values=True); h, w = mask.shape
    out = np.ones_like(mask)
    for di in (-1, 0, 1):
        for dj in (-1, 0, 1):
            out &= p[1+di:1+di+h, 1+dj:1+dj+w]
    return out

def close_mask(mask, iters):
    for _ in range(iters):
        mask = dilate(mask)
    for _ in range(iters):
        mask = erode(mask)
    return mask

def _subiter(img, step):
    P = np.pad(img, 1)
    p2 = P[0:-2, 1:-1]; p3 = P[0:-2, 2:]; p4 = P[1:-1, 2:]; p5 = P[2:, 2:]
    p6 = P[2:, 1:-1]; p7 = P[2:, 0:-2]; p8 = P[1:-1, 0:-2]; p9 = P[0:-2, 0:-2]
    B = p2 + p3 + p4 + p5 + p6 + p7 + p8 + p9
    seq = [p2, p3, p4, p5, p6, p7, p8, p9, p2]
    A = np.zeros_like(img, dtype=np.uint8)
    for k in range(8):
        A += ((seq[k] == 0) & (seq[k + 1] == 1)).astype(np.uint8)
    base = (img == 1) & (B >= 2) & (B <= 6) & (A == 1)
    if step == 1:
        dele = base & (p2 * p4 * p6 == 0) & (p4 * p6 * p8 == 0)
    else:
        dele = base & (p2 * p4 * p8 == 0) & (p2 * p6 * p8 == 0)
    return dele

def skeletonize(binary):
    img = binary.astype(np.uint8).copy()
    for _ in range(300):
        d1 = _subiter(img, 1); img[d1] = 0
        d2 = _subiter(img, 2); img[d2] = 0
        if not d1.any() and not d2.any():
            break
    return img.astype(bool)

def trace_chains(skel, min_len):
    active = set(zip(*np.nonzero(skel)))
    def ng(p):
        i, j = p
        return [(i+di, j+dj) for di in (-1, 0, 1) for dj in (-1, 0, 1)
                if not (di == 0 and dj == 0) and (i+di, j+dj) in active]
    chains = []
    def walk(start):
        chain = [start]; active.discard(start); prev = None; cur = start
        while True:
            ns = ng(cur)
            if not ns:
                break
            if prev is None:
                nxt = ns[0]
            else:
                dv = (cur[0]-prev[0], cur[1]-prev[1])
                def score(q):
                    w = (q[0]-cur[0], q[1]-cur[1])
                    n = (w[0]*w[0]+w[1]*w[1]) ** 0.5
                    return (dv[0]*w[0]+dv[1]*w[1]) / (n if n else 1)
                nxt = max(ns, key=score)
            active.discard(nxt); chain.append(nxt); prev, cur = cur, nxt
        return chain
    ends = [p for p in list(active) if len(ng(p)) == 1]
    for s in ends:
        if s in active:
            chains.append(walk(s))
    while active:
        s = next(iter(active)); chains.append(walk(s))
    return [c for c in chains if len(c) >= min_len]

def rdp(points, eps):
    if len(points) < 3:
        return points
    ax, ay = points[0]; bx, by = points[-1]
    dx, dy = bx-ax, by-ay
    norm = (dx*dx+dy*dy) ** 0.5
    best, idx = -1, 0
    for i in range(1, len(points)-1):
        px, py = points[i]
        d = (abs(dy*px-dx*py+bx*ay-by*ax)/norm) if norm else ((px-ax)**2+(py-ay)**2)**0.5
        if d > best:
            best, idx = d, i
    if best > eps:
        return rdp(points[:idx+1], eps)[:-1] + rdp(points[idx:], eps)
    return [points[0], points[-1]]

def smooth_path(pts, fmt):
    if len(pts) < 2:
        return ""
    if len(pts) == 2:
        return "M" + fmt(pts[0]) + " L" + fmt(pts[1])
    mids = [((pts[i][0]+pts[i+1][0])/2.0, (pts[i][1]+pts[i+1][1])/2.0)
            for i in range(len(pts)-1)]
    d = "M" + fmt(mids[0])
    for i in range(1, len(pts)-1):
        d += " Q" + fmt(pts[i]) + " " + fmt(mids[i])
    return d + " L" + fmt(pts[-1])

def red_cross_paths(mask, fmt):
    """红色拆除道岔标记：按连通域外接框画标准 X（骨架会把 X 扭成弧，故特判）。"""
    H, W = mask.shape
    seen = np.zeros_like(mask)
    paths = []
    ys, xs = np.nonzero(mask)
    for y0, x0 in zip(ys, xs):
        if seen[y0, x0]:
            continue
        stack = [(y0, x0)]; seen[y0, x0] = True
        minx = maxx = x0; miny = maxy = y0
        area = 0
        while stack:
            y, x = stack.pop()
            area += 1
            minx, maxx = min(minx, x), max(maxx, x)
            miny, maxy = min(miny, y), max(maxy, y)
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    ny, nx = y+dy, x+dx
                    if 0 <= ny < H and 0 <= nx < W and mask[ny, nx] and not seen[ny, nx]:
                        seen[ny, nx] = True; stack.append((ny, nx))
        if area < 12:   # 过滤橙色线边缘抗锯齿造成的零散红点
            continue
        x1, x2, y1, y2 = float(minx), float(maxx), float(miny), float(maxy)
        if x2 - x1 < 8:
            c = (x1+x2)/2; x1, x2 = c-5, c+5
        if y2 - y1 < 8:
            c = (y1+y2)/2; y1, y2 = c-5, c+5
        paths.append("M" + fmt((x1, y1)) + " L" + fmt((x2, y2)))
        paths.append("M" + fmt((x2, y1)) + " L" + fmt((x1, y2)))
    return paths

def vectorize(src, dst, scale=1.0, min_len=24):
    a = np.asarray(Image.open(src).convert("RGB")).astype(int)
    H, W = a.shape[:2]
    def fmt(p):
        return format(p[0]*scale, '.1f') + ',' + format(p[1]*scale, '.1f')
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 '
             + format(W*scale, '.1f') + ' ' + format(H*scale, '.1f') + '">',
             '<rect width="100%" height="100%" fill="#ffffff"/>']
    counts = {}
    for name, mask in color_masks(a):
        color, width, eps, ci = STYLE[name]
        if name == "red":
            paths = red_cross_paths(mask, fmt)
        else:
            mask = close_mask(mask, ci)
            skel = skeletonize(mask)
            paths = []
            for ch in trace_chains(skel, min_len):
                pts = [(j, i) for (i, j) in ch]
                pts = rdp(pts, eps)
                d = smooth_path(pts, fmt)
                if d:
                    paths.append(d)
        counts[name] = len(paths)
        parts.append('<g fill="none" stroke="' + color + '" stroke-width="'
                     + format(width*scale, '.2f')
                     + '" stroke-linecap="round" stroke-linejoin="round">')
        for d in paths:
            parts.append('<path d="' + d + '"/>')
        parts.append('</g>')
    parts.append('</svg>')
    text = chr(10).join(parts)
    with open(dst, 'w', encoding='utf-8') as f:
        f.write(text)
    return counts, len(text)

if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('src'); ap.add_argument('dst')
    ap.add_argument('--scale', type=float, default=1.0)
    ap.add_argument('--min-len', type=int, default=12)
    args = ap.parse_args()
    c, size = vectorize(args.src, args.dst, args.scale, args.min_len)
    print('paths:', c, 'svg_bytes:', size, '->', args.dst)
