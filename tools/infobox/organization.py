"""组织机构信息框。

组织机构笔记的 frontmatter 只有 type 与 name（notes/organizations/<单位名>.md 无字段区），
所以信息框固定给出「类型 / 源」两行，指向源文件，便于核对。
"""
from html import escape

from . import render as render_table


def render(title, meta):
    src = f"notes/organizations/{meta['id']}.md"
    groups = [(None, [("类型", "组织机构"), ("源", f"<code>{escape(src)}</code>")])]
    return render_table(title, groups)
