"""线路信息框。

【字段来源】notes/lines/<线路中文名>.md 的 frontmatter。

分四栏：基本信息（线路编号、设计速度、运营速度、技术等级、正线数目、电气化、建成年份、运营状态）、
技术数据（正线间距、最大坡度、限制坡度、最小曲线半径、到发线有效长、牵引定数、牵引质量）、
信号数据（闭塞方式、信号系统）、其他信息（线路长度、车站数目）。

【取值约定】
- 缺省不显示：字段缺失、空串或 NULL 的行整行不输出，不写「未查到」、不推算。
- 分段口径：设计速度、正线数目、电气化（及技术等级）字段支持多段，段分隔符为 `<br>`，
  每段写「值（起点-终点）」，值在前、区间写在全角括号内（括号只是数据分隔符，不上页面），
  按线路里程顺序自上而下排列；各段值相同时只写一行总值（如「全线」「双线」），不写区间。
  每段渲染为一条表格行、项目名 rowspan 合并；段内区间前自动折行（格内），括号去掉，
  即「200km/h（林场-南通）」渲染为「200km/h⏎林场-南通」，避免单行过长。
  frontmatter 不显式写折行；若写了以「（」开头的片段，会被并入上一段，渲染结果相同。不合并、不折算。
- 运营速度只在正文写明且与设计速度不同时写入 frontmatter；与设计速度相同的条目不填，免出重复行。
- 建成年份只显示单一数字年份；分期、分段建成的条目不填（记 NULL），
  不写其中某一期的年份，免被读成「全线建成于该年」。
- 设计速度 纯数字 → 补单位 km/h；MULTI = 分段异速（旧写法，显示「多速度（分段）」）。
- 正线数目 1／2／multi → 单线／双线／多线；分段写法沿用「双线（林场-南通）」原样输出。
- 电气化 1／0 → 是／否；全线电气化写「全线」；分段时只列已电气化区段（「电气化（林场-南通）」），
  未电气化区段不列行，也不写「未电气化」。
  技术数据栏同用「值（区间）」写法：区间折行、去括号、去末尾「段」字；
  值内以「／」分隔的并列项（如「一般 3500 米／困难 2800 米」）逐项折行。
- 线路长度取工务里程（线路实际里程／中心里程表末行），值自带单位写成「9.33km」，
  不用中文「千米」；计价里程 km_price 不进信息框，避免与工务里程混同；只有计价里程时不填。
  旧写法「9.33」自动补 km，「9.33 千米」转成「9.33km」。
- 新增字段一律存自由文本，单位写进值里（如「4.4 米」「6‰」「CTCS-2」），信息框原样输出。
"""
from html import escape
import re

from . import present, render as render_table

_TRACKS = {"1": "单线", "2": "双线", "multi": "多线"}
_STATUS = {"operating": "运营中", "building": "在建"}


_SEG_RE = re.compile(r"^(.*?)(（[^（）]+）)$")


def _parts(val):
    """把 frontmatter 值切成段：`<br>` 分段；以「（」开头的片段并入上一段（段内折行写法）。"""
    if val is None:
        return []
    merged = []
    for part in (x.strip() for x in str(val).split("<br>")):
        if not part:
            continue
        if part.startswith("（") and merged:
            merged[-1] += part
        else:
            merged.append(part)
    return merged


def _lines(fn, val):
    """逐段套用 fn，转义并返回各行单元格 HTML；区间「（…）」前折行。全空返回 None。"""
    out = []
    for part in _parts(val):
        text = fn(part)
        if not text:
            continue
        match = _SEG_RE.match(text)
        if match:
            out.append(f"{escape(match.group(1))}<br>{escape(match.group(2)[1:-1])}")
        else:
            out.append(escape(text))
    return out or None


def _tech_rows(val):
    """技术数据的一格：逐段返回行 HTML；段内「／」与「（区间）」折行，区间去括号、去「段」。"""
    rows = []
    for part in _parts(val):
        match = _SEG_RE.match(part)
        lines = [match.group(1), re.sub(r"段$", "", match.group(2)[1:-1])] if match else [part]
        cells = [x.strip() for line in lines for x in line.split("／") if x.strip()]
        rows.append("<br>".join(escape(x) for x in cells))
    return rows or None


def _speed(val):
    """设计速度：纯数字补单位 km/h，MULTI 记作多速度，其余原样。"""
    if val.upper() == "MULTI":
        return "多速度（分段）"
    if re.fullmatch(r"\d+(\.\d+)?", val):
        return f"{val}km/h"
    return val


def _tracks(val):
    return _TRACKS.get(val.lower(), val)


def _electrified(val):
    return {"1": "是", "0": "否"}.get(val, val)


def _year(val):
    return val if val and re.fullmatch(r"\d{4}", val) else None


def _status(val):
    return _STATUS.get(val)


def _length(val):
    if not val:
        return None
    s = str(val).strip()
    if re.fullmatch(r"\d+(\.\d+)?", s):
        return f"{s}km"
    s = re.sub(r"\s*千米\s*$", "km", s)
    return re.sub(r"\s+km\s*$", "km", s)


def render(title, meta):
    get = lambda key: present(meta, key)
    groups = []

    basic = []
    code = get("code")
    if code:
        basic.append(("线路编号", escape(code)))
    design = _lines(_speed, get("design_speed_kmh"))
    if design:
        basic.append(("设计速度", design))
    oper = get("operating_speed_kmh")
    if oper:
        basic.append(("运营速度", escape(oper)))
    technical = get("technical")
    if technical:
        basic.append(("技术等级", _lines(lambda v: v, technical)))
    tracks = _lines(_tracks, get("main_tracks"))
    if tracks:
        basic.append(("正线数目", tracks))
    electrified = _lines(_electrified, get("electrified"))
    if electrified:
        basic.append(("电气化", electrified))
    year = _year(get("build_year"))
    if year:
        basic.append(("建成年份", escape(year)))
    status = _status(get("status"))
    if status:
        basic.append(("运营状态", status))
    if basic:
        groups.append(("基本信息", basic))

    tech = []
    for key, label in (("track_spacing_m", "正线间距"),
                       ("max_gradient", "最大坡度"),
                       ("ruling_gradient", "限制坡度"),
                       ("min_radius_m", "最小曲线半径"),
                       ("effective_length_m", "到发线有效长"),
                       ("traction_rating", "牵引定数"),
                       ("traction_mass", "牵引质量")):
        rows = _tech_rows(get(key))
        if rows:
            tech.append((label, rows))
    if tech:
        groups.append(("技术数据", tech))

    signal = []
    for key, label in (("block_system", "闭塞方式"), ("signal_system", "信号系统")):
        rows = _tech_rows(get(key))
        if rows:
            signal.append((label, rows))
    if signal:
        groups.append(("信号数据", signal))

    other = []
    length = _length(get("km"))
    if length:
        other.append(("线路长度", escape(length)))
    count = get("station_count")
    if count:
        other.append(("车站数目", escape(count)))
    if other:
        groups.append(("其他信息", other))

    return render_table(title, groups)
