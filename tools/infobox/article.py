"""考据文章信息框。

文章（notes/articles/*.md）的 frontmatter 只有 schema:articleSection（栏目）一项，
信息框固定给出「栏目 / 源」两行，与改造前的输出一致。
"""
from html import escape

from . import render as render_table


def render(title, meta):
    src = f"notes/articles/{meta['id']}.md"
    groups = [(None, [("栏目", escape(meta.get("schema:articleSection", ""))),
                      ("源", f"<code>{escape(src)}</code>")])]
    return render_table(title, groups)
