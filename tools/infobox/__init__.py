"""条目信息框（infobox）模板，按条目类型分文件。

    station.py        车站（notes/stations/<站名>.md）
    line.py           线路（notes/lines/<id//1000>/<id>.md）
    organization.py   组织机构（notes/organizations/<单位名>.md）

四个页面类型里，考据文章（article）与消歧义（disambiguation）的信息框不在本包内：
前者只有「栏目 / 源」两行，直接由 build_notes_site.page_inner 拼；后者不配信息框。

各模块只负责把本类型的字段整理成 groups，并处理本类型的特例（如车站的邻接示意片段）；
表格骨架——标题行、图片位、分栏标题、项目／值行——统一由本模块的 render() 拼装，
保证三类信息框的 HTML 结构与 CSS 类名一致。

groups 的形态：[(栏标题 或 None, [(项目, 值 HTML), ...]), ...]。
「值」有两种写法：
  - 字符串：按 <br> 拆成多行，每行占一个 <tr>，项目名用 rowspan 合并（旧写法，兼容）；
  - 序列：每个元素占一个 <tr>，元素内部的 <br> 是格内换行，不拆行。
后一种用于「值」本身要折行的场合（如「200km/h<br>（林场-南通）」）。
"""
from html import escape

__all__ = ["present", "render"]

# frontmatter 里表示「没有值」的写法，与 export_notes.py 的 NULL 约定一致。
_MISSING = (None, "", "NULL")


def present(meta, key):
    """取 frontmatter 值；空串与 NULL 一律视为缺失，返回 None。"""
    val = meta.get(key)
    if val is None:
        return None
    text = str(val)
    return None if text in _MISSING else text


def render(title, groups, extra=""):
    """拼出信息框 HTML。

    title  条目标题，转义后作通栏标题行。
    groups 见模块文档。
    extra  插在 </tbody> 之前的自定义 HTML 片段，由调用方保证已是合法单元格／行。
    """
    out = ['<table class="infobox"><tbody>']
    out.append(f'<tr><th colspan="2" class="infobox-title">{escape(title)}</th></tr>')
    out.append('<tr><td colspan="2" class="infobox-image">'
               '<div class="infobox-image-placeholder">暂无图片</div></td></tr>')
    for section, rows in groups:
        if section:
            out.append(f'<tr><th colspan="2" class="infobox-section">{escape(section)}</th></tr>')
        for key, value in rows:
            if isinstance(value, (list, tuple)):
                parts = list(value)
            else:
                parts = value.split("<br>")
            if len(parts) > 1:
                out.append(f'<tr><th rowspan="{len(parts)}" class="infobox-key">{escape(key)}</th>'
                           f'<td>{parts[0]}</td></tr>')
                for part in parts[1:]:
                    out.append(f'<tr><td>{part}</td></tr>')
            else:
                out.append(f'<tr><th class="infobox-key">{escape(key)}</th><td>{parts[0]}</td></tr>')
    if extra:
        out.append(extra)
    out.append("</tbody></table>")
    return "".join(out)
