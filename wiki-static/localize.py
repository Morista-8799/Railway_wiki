# -*- coding: utf-8 -*-
"""把 wikipedia 模板产物里的根绝对路径改成相对路径，便于 file:// 直接打开。

用法：python wiki-static/localize.py <输出目录>
模板本身面向网站根目录（/assets/...），本地双击 HTML 会跑到磁盘根。
"""
import re
import sys
from pathlib import Path


def main() -> int:
    if len(sys.argv) != 2:
        print("用法: python wiki-static/localize.py <输出目录>")
        return 2
    root = Path(sys.argv[1]).resolve()
    if not root.is_dir():
        print(f"[错误] 目录不存在: {root}")
        return 1

    count = 0
    for html in root.rglob("*.html"):
        depth = len(html.relative_to(root).parts) - 1
        up = "../" * depth
        base = up.rstrip("/") or "."
        s = html.read_text(encoding="utf-8")
        s = s.replace('href="/assets/', f'href="{up}assets/')
        s = s.replace('src="/assets/', f'src="{up}assets/')
        s = s.replace('href="/"', f'href="{up}index.html"')
        s = s.replace('href="/?', f'href="{up}index.html?')
        s = re.sub(
            r'href="/([A-Za-z0-9_()-]+)/"',
            lambda m: f'href="{up}{m.group(1)}/index.html"',
            s,
        )
        s = s.replace('const WIKI_BASE_URL = "";', f'const WIKI_BASE_URL = "{base}";')
        if depth == 0:
            s = s.replace("All Pages", "首页")
        html.write_text(s, encoding="utf-8")
        count += 1

    print(f"[完成] 相对化 {count} 个页面 -> {root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
