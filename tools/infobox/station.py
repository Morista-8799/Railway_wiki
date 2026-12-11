"""车站信息框：基本信息 / 信息代码 / 其他信息。

【字段来源】notes/stations/<站名>.md 的 frontmatter：address、station_type、station_grade、
build_year、open_year、close_year、status、telecode、pinyin_abbr、tmis、lat、lng。
open_year 存在时「始建年份」行改作「开业」，close_year 另起「关停」行。邮编不在 frontmatter 里，
按正文「邮政编码：」字样现取，仅在正文写明时显示。

【行政区划】把详细地址归纳为「省 + 市/县/区(+镇)」的规则来自
skills/model-article/references/撤县设区车站位置写法名单.md；该名单是讨论稿，
运行时直接读源文件，名单修订后重建即生效，不在代码里另抄一份。
这段逻辑只有车站信息框使用，故随模板一并放在本模块。

【邻接示意片段】tools/infobox_snippets/<id>.html，按条目 id 取；文件不存在则整段跳过，
不影响其余条目。片段由维护者手写，构建时不转义直接嵌入。
"""
import re
from html import escape
from pathlib import Path

from . import present, render as render_table

ROOT = Path(__file__).resolve().parents[2]

_ADMIN_REF = ROOT / "skills" / "model-article" / "references" / "撤县设区车站位置写法名单.md"

_PROV_PATTERN = ("(?:内蒙古自治区|广西壮族自治区|西藏自治区|宁夏回族自治区|新疆维吾尔自治区|"
                 "黑龙江省|吉林省|辽宁省|河北省|河南省|山东省|山西省|陕西省|甘肃省|青海省|"
                 "四川省|贵州省|云南省|湖南省|湖北省|安徽省|江苏省|浙江省|福建省|江西省|"
                 "广东省|海南省|台湾省|北京市|天津市|上海市|重庆市)")
_SHORT_REGION = {"内蒙古自治区": "内蒙古", "广西壮族自治区": "广西", "西藏自治区": "西藏",
                 "宁夏回族自治区": "宁夏", "新疆维吾尔自治区": "新疆"}
_MUNICIPAL = {"北京": "北京市", "天津": "天津市", "上海": "上海市", "重庆": "重庆市"}
_NATIONS = ("蒙古族|回族|藏族|维吾尔族|苗族|彝族|壮族|布依族|朝鲜族|满族|侗族|瑶族|白族|"
            "土家族|哈尼族|哈萨克族|傣族|黎族|傈僳族|佤族|畲族|高山族|拉祜族|水族|东乡族|"
            "纳西族|景颇族|柯尔克孜族|土族|达斡尔族|仫佬族|羌族|布朗族|撒拉族|毛南族|仡佬族|"
            "锡伯族|阿昌族|普米族|塔吉克族|怒族|乌孜别克族|俄罗斯族|鄂温克族|德昂族|保安族|"
            "裕固族|京族|塔塔尔族|独龙族|鄂伦春族|赫哲族|门巴族|珞巴族|基诺族")


def _load_district_lists():
    """读名单的甲（独立型）与乙（粘连型·被吞并片区）两节，返回按省份索引的映射。"""
    if not _ADMIN_REF.exists():
        return {}, {}
    text = _ADMIN_REF.read_text(encoding="utf-8")

    def section(start, end):
        i = text.index(start)
        j = text.index(end, i)
        return text[i:j]

    jia, yi = {}, {}
    for line in section("## 三、甲（独立型）", "## 四、乙（粘连型）").splitlines():
        m = re.match(r"- ([^：]+)：(.+)", line.strip())
        if m and m.group(2) != "无":
            jia[m.group(1)] = set(re.findall(r"[一-龥]+", m.group(2)))
    for line in section("## 四、乙（粘连型）", "### 仍为县的").splitlines():
        m = re.match(r"- ([^：]+)：(.+)", line.strip())
        if m and m.group(2) != "无":
            districts = {}
            for part in re.split(r"[；;]", m.group(2)):
                name = re.match(r"s*([^（；;]+)", part)
                if not name or not name.group(1).strip():
                    continue
                merged = re.search(r"（([^）]*)）", part)
                districts[name.group(1).strip()] = (
                    set(re.findall(r"[一-龥]+", merged.group(1))) if merged else set())
            yi[m.group(1)] = districts
    return jia, yi


_JIA_DISTRICTS, _YI_DISTRICTS = _load_district_lists()
# 名单是讨论稿，滨海新区（塘沽/汉沽/大港合并、独立于天津主城）尚未列入，按甲处理。
_JIA_DISTRICTS.setdefault("天津", set()).add("滨海新")


def _short_autonomous_county(county):
    """峨边彝族自治县 → 峨边县：剥掉结尾的民族名再补「县」。"""
    m = re.match(r"^(.+?)自治县$", county)
    if not m:
        return county
    name = re.sub(r"(?:" + _NATIONS + r")+$", "", m.group(1))
    return name + "县"


def admin_division(address):
    """把详细地址归纳为百科体「行政区划」：省/自治区简称 + 依甲乙丙分档的市/县/区(+镇)。"""
    if not address or address == "NULL":
        return None
    # 个别笔记地址有重复前缀（「齐齐哈尔市省泰来县」），先规整。
    address = re.sub(r"(市|区|县)省", r"\1", address)
    m = re.match(r"^(" + _PROV_PATTERN + r")", address)
    if not m:
        return None
    prov_raw = m.group(1)
    prov = _SHORT_REGION.get(prov_raw, _MUNICIPAL.get(prov_raw, prov_raw))
    pk = re.sub(r"(省|市)$", "", prov_raw)
    rest = address[m.end():]

    prefecture = None
    # 裸「州」后不接「市」= 自治州简称（湘西州、阿坝州），先截；否则截到「市」（永州市）。
    m = re.match(r"^(.+?州(?![市区])|.+?市|.+?自治州|.+?地区|.+?盟)", rest)
    if m:
        prefecture = m.group(1)
        rest = rest[m.end():]
    county = None
    m = re.match(r"^(.+?(?:自治县|县|区|旗|市))", rest)
    if m:
        county = m.group(1)
        rest = rest[m.end():]
    town = None
    m = re.match(r"^(.+?(?:镇|乡|苏木))", rest)
    if m:
        town = m.group(1)

    def city_prefix():
        return prov + prefecture if prefecture else prov

    # 市辖区：甲（独立型）写「市+区」；乙（粘连型）落在被吞并片区写市、否则写区；丙（主城型）写市。
    if county and county.endswith("区"):
        dname = county[:-1]
        if dname in _JIA_DISTRICTS.get(pk, set()):
            return city_prefix() + county
        yi = _YI_DISTRICTS.get(pk, {})
        if dname in yi:
            town_name = town[:-1] if town else ""
            if town_name and town_name in yi[dname]:
                return city_prefix()
            return city_prefix() + county
        return city_prefix()
    if county:
        # 地级市/自治州/地区/盟在县级单元前省略；自治县用简称；乡镇档补镇名。
        return prov + _short_autonomous_county(county) + (town or "")
    return city_prefix()


def _year(value):
    """四位数年份补「年」；其余原样返回（如「1903年」「约1903」）。"""
    return value + "年" if re.fullmatch(r"\d{4}", value) else value


def _postcode(body):
    """正文「邮政编码：123456」；未写明则返回 None。"""
    m = re.search(r"邮政编码[：:]\s*(\d{6})", body)
    return m.group(1) if m else None


def _extra(meta):
    """邻接示意片段。12392 不注入，沿用改造前的既有行为。"""
    if str(meta["id"]) == "12392":
        return ""
    path = ROOT / "tools" / "infobox_snippets" / f'{meta["id"]}.html'
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def render(title, meta, body):
    groups = []

    basic = []
    div = admin_division(present(meta, "address"))
    if div:
        basic.append(("行政区划", escape(div)))
    type_val = present(meta, "station_type")
    if type_val:
        basic.append(("类型", escape(type_val)))
    grade = present(meta, "station_grade")
    if grade:
        basic.append(("等级", escape(grade + "站")))
    # 始建与开业是两件事：frontmatter 只记 build_year 时显示「始建年份」；
    # 另记 open_year 时该行改作「开业」，close_year 另起「关停」一行。
    opened = present(meta, "open_year")
    if opened:
        basic.append(("开业", escape(_year(opened))))
    else:
        built = present(meta, "build_year")
        if built:
            basic.append(("始建年份", escape(built)))
    closed = present(meta, "close_year")
    if closed:
        basic.append(("关停", escape(_year(closed))))
    status = present(meta, "status")
    if status:
        basic.append(("运营状态", escape(status)))
    if basic:
        groups.append(("基本信息", basic))

    # 铁路信息代码：电报略码按路内习惯全大写，拼音码须为 3 位小写字母
    # （源数据里 2/4/5 位是异常的，不输出），TMIS 取专门字段、缺省用 id。
    codes = []
    tele = present(meta, "telecode")
    if tele:
        codes.append(("电报略码", escape(tele.upper())))
    py = present(meta, "pinyin_abbr")
    py = py.lower() if py else None
    if py and re.fullmatch(r"[a-z]{3}", py):
        codes.append(("拼音码", escape(py)))
    tmis = present(meta, "tmis") or present(meta, "id")
    if tmis:
        codes.append(("TMIS", escape(tmis)))
    if codes:
        groups.append(("信息代码", codes))

    other = []
    addr = present(meta, "address")
    if addr:
        other.append(("地址", escape(addr)))
    pc = _postcode(body)
    if pc:
        other.append(("邮编", escape(pc)))
    lat, lng = present(meta, "lat"), present(meta, "lng")
    if lat and lng:
        other.append(("经纬度", f"{escape(lat)}°N<br>{escape(lng)}°E"))
    if other:
        groups.append(("其他信息", other))

    return render_table(title, groups, extra=_extra(meta))
