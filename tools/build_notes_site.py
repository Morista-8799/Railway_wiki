#!/usr/bin/env python3
"""Build ONE Wikipedia-style static site from notes/ (notes + articles).

Output: site/. The skin folder is named by WIKI_SKIN (default ChinaRailwayWiki)
under tools/skin/; its files are flattened into site/assets/. No RDF/SPARQL,
no network at build time, no backend.
"""
from datetime import datetime
from html import escape
from pathlib import Path
import json
import os
import re
import shutil

ROOT = Path(__file__).resolve().parents[1]
NOTES = ROOT / "notes"
ARTICLES = ROOT / "notes" / "articles"
ORGANIZATIONS = ROOT / "notes" / "organizations"
SKIN_ROOT = ROOT / "tools" / "skin"
SKIN = SKIN_ROOT / os.environ.get("WIKI_SKIN", "ChinaRailwayWiki")
OUT = ROOT / "site"

EXTRA_CSS = """
#search-suggestions{font-size:13px;color:var(--wp-muted)}
/* 车站 infobox 内的邻接示意片段（tools/infobox_snippets/<id>.html） */
.ibadj-block{font-size:10px;margin:2px 0 6px;}
.ibadj-cap{text-align:center;font-style:italic;color:var(--wp-muted);font-size:9px;padding:1px 0;}
.ibadj-ends{display:flex;justify-content:space-between;gap:4px;}
.ibadj-end{padding:2px 0;white-space:nowrap;}
.ibadj-end.right{margin-left:auto;text-align:right;}
.ibadj-stn{color:var(--wp-link);font-weight:bold;font-size:11px;}
.ibadj-km{color:var(--wp-muted);font-size:11px;}
.ibadj-km.pending{color:var(--wp-faint);}
.ibadj-mid{display:flex;align-items:center;}
.ibadj-dir{writing-mode:vertical-rl;font-size:9px;color:var(--wp-muted);padding:0 3px;}
.ibadj-rail{flex:1 1 auto;display:flex;flex-direction:column;gap:2px;min-width:0;}
.ibadj-unit{display:flex;flex-direction:column;}
.ibadj-unit .rail{height:4px;width:100%;background:#e08a2e;}
.ibadj-unit .rail.bare{background:var(--wp-text);}
.ibadj-here{flex:0 0 92px;text-align:center;background:var(--wp-surface-container);padding:4px 2px;margin:0 4px;}
.ibadj-here .nm{font-weight:bold;font-size:14px;}
/* 正文「接入线路」：宽度钉死 600px，标注与两端站名同行 */
.ij-section{width:600px;max-width:none;margin:0 auto;}
.ij-section .ibadj-block{border:1px solid #000;padding:10px 14px;margin:0 0 10px;}
.ij-row{display:grid;grid-template-columns:1fr auto 1fr;align-items:center;}
.ij-cap{font-style:italic;color:var(--wp-muted);font-size:12px;text-align:center;white-space:nowrap;}
.ij-row .ibadj-stn,.ij-row .ibadj-km{font-size:14px;}
.ij-section .ibadj-here .nm{font-size:16px;}
.ij-section .ibadj-dir{font-size:12px;}
.ij-section .placeholder{visibility:hidden;}
"""

# 不发布到 HTML 的二级章节：内部考据临时区与参考文献列表。
# 笔记源文件保持原样，只在构建时剔除。
SKIP_SECTIONS = ("参考文献", "临时区")


# ---- 车站「行政区划」：按 skills/model-article/references/撤县设区车站位置写法名单.md ----
# 名单是讨论稿，直接读源文件，名单修订后重建即生效，不在脚本里另抄一份。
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


def strip_private(body):
    """剔除正文中不发布的整节，以及散落各处的 `* [n] ...` 引用定义行。"""
    out, skipping = [], False
    for line in body.splitlines():
        if line.startswith("## "):
            skipping = line[3:].strip() in SKIP_SECTIONS
            if skipping:
                continue
        if skipping or re.match(r"^\*\s*\[\d+\]\s*", line):
            continue
        out.append(line)
    return "\n".join(out)


# 首页专用样式：标题 + 搜索框的落地页，不渲染条目列表
HOME_CSS = """
.home-hero{max-width:760px;margin:7vh auto 0;text-align:center}
.home-mark{margin-bottom:12px}
.home-mark img{width:72px;height:72px}
.home-title{font-family:var(--wp-serif);font-size:3.2em;font-weight:700;letter-spacing:.04em;color:var(--wp-text);border:0;padding:0;margin:0 0 8px}
.home-tagline{font-size:15px;color:var(--wp-muted);margin:0 0 34px}
.home-search-wrap{position:relative;max-width:640px;margin:0 auto}
.home-search{display:flex;box-shadow:var(--wp-elev)}
.home-search-input{flex:1 1 auto;min-width:0;padding:14px 18px;font-size:17px;font-family:inherit;color:var(--wp-text);background:var(--wp-surface);border:2px solid var(--wp-primary);border-right:0;border-radius:var(--wp-radius-sm) 0 0 var(--wp-radius-sm);outline:0}
.home-search-input:focus{box-shadow:inset 0 0 0 1px var(--wp-primary)}
.home-search-btn{flex:0 0 auto;padding:0 28px;font-size:16px;font-family:inherit;font-weight:600;color:var(--wp-on-primary);background:var(--wp-primary);border:2px solid var(--wp-primary);border-radius:0 var(--wp-radius-sm) var(--wp-radius-sm) 0;cursor:pointer;transition:background-color .2s}
.home-search-btn:hover{background:var(--wp-primary-hover);border-color:var(--wp-primary-hover)}
.home-search-btn:active{background:var(--wp-primary-hover);border-color:var(--wp-primary-hover);filter:brightness(.92)}
.home-suggestions{position:absolute;top:calc(100% + 2px);left:0;right:0;background:var(--wp-surface);border:1px solid var(--wp-border);border-radius:var(--wp-radius-sm);box-shadow:var(--wp-elev);z-index:50;text-align:left}
.home-suggestions .suggestion-item{padding:10px 16px;font-size:14px}
.home-stats{margin:26px 0 0;font-size:14px;color:var(--wp-muted)}
.home-stats b{color:var(--wp-text);font-size:16px}
.home-quick{display:flex;flex-wrap:wrap;justify-content:center;gap:8px 22px;margin-top:20px;font-size:14px}
.home-results{max-width:800px;margin:48px auto 0;text-align:left}
.home-result-list{list-style:none;margin-left:0}
.home-result-list li{display:flex;align-items:baseline;justify-content:space-between;gap:12px;padding:6px 0;border-bottom:1px solid var(--wp-panel-strong)}
.home-result-type{font-size:12px;color:var(--wp-muted);white-space:nowrap}
.home-empty{color:var(--wp-muted);font-size:14px}
/* 首页配色全部由 :root / body.wp-color-dark 的变量驱动，无需单独覆盖 */
@media(max-width:900px){
  .home-hero{margin-top:24px}
  .home-title{font-size:2.4em}
  .home-search-input{font-size:15px;padding:12px 14px}
  .home-search-btn{padding:0 18px;font-size:14px}
}
"""

_SVG_OPEN = ('<svg class="mw-nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
             'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">')
ICON_HOME = _SVG_OPEN + '<path d="M3 10.5 12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-7H9v7H4a1 1 0 0 1-1-1z"/></svg>'
ICON_RANDOM = (_SVG_OPEN + '<rect x="3" y="3" width="18" height="18" rx="3"/>'
               '<circle cx="8.5" cy="8.5" r="1.1" fill="currentColor" stroke="none"/>'
               '<circle cx="15.5" cy="8.5" r="1.1" fill="currentColor" stroke="none"/>'
               '<circle cx="12" cy="12" r="1.1" fill="currentColor" stroke="none"/>'
               '<circle cx="8.5" cy="15.5" r="1.1" fill="currentColor" stroke="none"/>'
               '<circle cx="15.5" cy="15.5" r="1.1" fill="currentColor" stroke="none"/></svg>')
ICON_RECENT = (_SVG_OPEN + '<path d="M3.5 12a8.5 8.5 0 1 0 2.6-6.1L3 9"/><path d="M3 3v6h6"/>'
               '<path d="M12 7.5V12l3 2"/></svg>')
# 板块图标取自 Lucide 素材库（ISC 许可）：university / route / building-2
# 来源 https://lucide.dev/icons/ ，24x24 线性图标，与「浏览」区图标同款
ICON_STATION = (_SVG_OPEN + '<path d="M14 21v-3a2 2 0 0 0-4 0v3"/>'
                '<path d="M18 12h.01"/><path d="M18 16h.01"/>'
                '<path d="M22 7a1 1 0 0 0-1-1h-2a2 2 0 0 1-1.143-.359L13.143 2.36a2 2 0 0 0-2.286-.001L6.143 5.64A2 2 0 0 1 5 6H3a1 1 0 0 0-1 1v12a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2z"/>'
                '<path d="M6 12h.01"/><path d="M6 16h.01"/>'
                '<circle cx="12" cy="10" r="2"/></svg>')
ICON_LINE = (_SVG_OPEN + '<path d="M9 5h8.5a1 1 0 0 1 0 7h-11a1 1 0 0 0 0 7H15"/>'
             '<circle cx="18" cy="19" r="3"/><circle cx="6" cy="5" r="3"/></svg>')
ICON_ORG = (_SVG_OPEN + '<path d="M10 12h4"/><path d="M10 8h4"/>'
            '<path d="M14 21v-3a2 2 0 0 0-4 0v3"/>'
            '<path d="M6 10H4a2 2 0 0 0-2 2v7a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-2"/>'
            '<path d="M6 21V5a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v16"/></svg>')
ICON_FEEDBACK = (_SVG_OPEN + '<path d="M22 17a2 2 0 0 1-2 2H6.828a2 2 0 0 0-1.414.586l-2.202 2.202A.71.71 0 0 1 2 21.286V5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2z"/>'
                 '<path d="M12 15h.01"/><path d="M12 7v4"/></svg>')
ICON_INFO = (_SVG_OPEN + '<circle cx="12" cy="12" r="10"/>'
             '<path d="M12 16v-4"/><path d="M12 8h.01"/></svg>')
ICON_LICENSE = (_SVG_OPEN + '<circle cx="12" cy="12" r="9"/>'
                '<path d="M14.5 9.5a3.5 3.5 0 1 0 0 5"/></svg>')


def parse(path):
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        return {}, text
    end = text.index("\n---\n", 4)
    meta = {}
    for line in text[4:end].splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, _, value = line.partition(":")
        meta[key.strip()] = value.strip().strip('"')
    return meta, text[end + 5:]


def md_key(file):
    stem = file[:-3] if file.endswith(".md") else file
    parts = [p for p in stem.replace("\\", "/").split("/") if p not in ("", ".", "..")]
    norm = "/".join(parts)
    return norm[6:] if norm.startswith("notes/") else norm


def inline(text, targets):
    text = escape(text)
    text = re.sub(r"'''(.+?)'''", r"<strong>\1</strong>", text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)

    def wiki_link(match):
        title = match.group(1)
        label = match.group(3) or title
        target = targets.get(title)
        return f'<a href="{escape(target)}">{escape(label)}</a>' if target else escape(label)

    def md_link(match):
        label, file = match.group(1), match.group(2)
        stem = file[:-3] if file.endswith(".md") else file
        target = targets.get(md_key(file)) or targets.get(stem)
        return f'<a href="{escape(target)}">{escape(label)}</a>' if target else escape(label)

    text = re.sub(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]", wiki_link, text)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", md_link, text)
    # [n] 引用标记保留为纯文本，不再生成指向外部链接的上标。
    return text


def body_html(body, targets):
    out, in_list = [], False
    def close_list():
        nonlocal in_list
        if in_list:
            out.append("</ul>")
            in_list = False
    for line in body.splitlines():
        line = line.strip()
        if not line:
            close_list()
            continue
        if re.match(r"^\*\s*\[\d+\]\s*", line):
            close_list()
            continue
        if line.startswith("## "):
            close_list()
            heading = line[3:]
            out.append(f'<h2 id="{escape(heading)}">{escape(heading)}</h2>')
        elif line.startswith("### "):
            close_list()
            heading = line[4:]
            out.append(f'<h3 id="{escape(heading)}">{escape(heading)}</h3>')
        elif line.startswith("# ") or line.startswith("|-") or line.startswith("!"):
            continue
        elif line.startswith("|"):
            close_list()
            cells = [c.strip() for c in line.strip("|").split("||")]
            out.append("<tr>" + "".join("<td>" + inline(c, targets) + "</td>" for c in cells) + "</tr>")
        elif line.startswith("- "):
            if not in_list:
                out.append("<ul>")
                in_list = True
            out.append("<li>" + inline(line[2:], targets) + "</li>")
        else:
            close_list()
            out.append("<p>" + inline(line, targets) + "</p>")
    close_list()
    html = "\n".join(out)
    return re.sub(r"(<tr>.*?</tr>\n)+", lambda m: '<table class="wikitable">' + m.group(0) + "</table>", html, flags=re.S)


def shell(title, here, inner, counts, source, page_kind="article", infobox=""):
    root = here + "/" if here != "." else ""
    has_info = "true" if infobox else "false"
    headings = [h for h in re.findall(r"^## (.+)$", source, re.M)
                if h.strip() not in SKIP_SECTIONS]
    if 'id="接入线路"' in inner and "接入线路" not in headings:
        headings.insert(0, "接入线路")
    if not headings:
        headings = ["车站", "线路", "考据文章"]
    # 目录第一行固定为「概述」，指向页首标题；源里的一级标题不再入目录
    toc_items = '<li><a href="#firstHeading">概述</a></li>' + "".join(
        f'<li><a href="#{escape(h)}">{escape(h)}</a></li>' for h in headings)
    right_col = (
        '<aside class="mw-right-col">'
        '<div class="mw-side-search">'
        '<div class="mw-search-box">'
        '<button type="button" class="mw-search-btn" onclick="doSearch(null)" '
        'aria-label="搜索" title="搜索">'
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
        'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<circle cx="11" cy="11" r="7"/><path d="M20 20l-4.2-4.2"/></svg>'
        '</button>'
        '<input type="search" id="searchInput" class="mw-search-input" '
        'placeholder="搜索百科词条" autocomplete="off" '
        'oninput="onSearchInput(event)" onkeydown="handleSearchKey(event)">'
        '</div>'
        '<div id="search-suggestions" class="search-suggestions" style="display:none"></div>'
        '</div>'
        + infobox +
        '<div id="toc-float" class="toc-float">'
        '<div class="mw-toc-head"><strong>目录</strong></div>'
        f'<ul id="toc-list" class="mw-toc-list">{toc_items}</ul>'
        '</div>'
        '</aside>'
    )
    js = (
        "function doSearch(e,input){if(e)e.preventDefault();var el=input||document.getElementById('searchInput');"
        "var v=el?el.value.trim():'';"
        + f"location.href='{root}index.html'+"
        "(v?'?q='+encodeURIComponent(v):'');return false;}"
        "function onSearchInput(e,sugId){var q=e.target.value.trim(),box=document.getElementById(sugId||'search-suggestions');"
        "if(!q){box.style.display='none';box.replaceChildren();return;}box.replaceChildren();"
        "var item=document.createElement('div');item.className='suggestion-item';"
        "var t=document.createElement('span');t.className='suggestion-title';t.textContent='搜索：'+q;"
        "var s=document.createElement('span');s.className='suggestion-type';s.textContent='回车';"
        "item.appendChild(t);item.appendChild(s);item.onclick=function(){doSearch(null);};"
        "box.appendChild(item);box.style.display='block';}"
        "function handleSearchKey(e,sugId){var box=document.getElementById(sugId||'search-suggestions');"
        "if(e.key==='Enter'){doSearch(e,e.target);}else if(e.key==='Escape'){box.style.display='none';}}"
        "function toggleSearch(){var open=document.body.classList.toggle('search-open');"
        "if(open){var i=document.getElementById('floatSearchInput');if(i)i.focus();}"
        "else{var s=document.getElementById('float-suggestions');if(s)s.style.display='none';}}"
        "function toggleTheme(){var dark=document.body.classList.toggle('wp-color-dark');"
        "try{localStorage.setItem('wp_color',dark?'dark':'light');}catch(e){}updateThemeIcon();}"
        "function updateThemeIcon(){var b=document.getElementById('themeToggle');"
        "if(b){var dark=document.body.classList.contains('wp-color-dark');"
        "b.setAttribute('aria-label',dark?'切换为浅色模式':'切换为深色模式');}}"
        "function toggleNav(){var open=document.body.classList.toggle('nav-open');"
        "var b=document.getElementById('navToggle');"
        "if(b){var t=open?'收起左栏':'展开左栏';b.setAttribute('aria-label',t);b.setAttribute('title',t);}}"
        "document.addEventListener('keydown',function(e){"
        "if(e.key==='Escape'){"
        "if(document.body.classList.contains('search-open'))toggleSearch();"
        "else if(document.body.classList.contains('nav-open'))toggleNav();}});"
        "window.addEventListener('resize',function(){"
        "if(window.innerWidth>1370){"
        "if(document.body.classList.contains('nav-open'))toggleNav();"
        "if(document.body.classList.contains('search-open'))toggleSearch();}},{passive:true});"
        "(function(){var c='light';try{c=localStorage.getItem('wp_color')||'light';}catch(e){}"
        "if(c==='dark')document.body.classList.add('wp-color-dark');updateThemeIcon();})();"
        "(function(){var f=document.getElementById('toc-float');if(!f)return;"
        "var links=f.querySelectorAll('a'),targets=[];"
        "for(var i=0;i<links.length;i++){var id=decodeURIComponent(links[i].getAttribute('href').slice(1));"
        "var el=document.getElementById(id);if(el)targets.push({a:links[i],el:el});}"
        "function upd(){"
        "var ib=document.querySelector('.mw-right-col .infobox');"
        "var ibBottom=ib?ib.getBoundingClientRect().bottom+window.scrollY:0;"
        "var maxScroll=Math.max(0,document.documentElement.scrollHeight-window.innerHeight);"
        "f.classList.toggle('toc-visible',!ib||window.scrollY>=ibBottom+200||window.scrollY>=maxScroll-120);"
        "var cur=null;for(var j=0;j<targets.length;j++){"
        "if(targets[j].el.getBoundingClientRect().top<=180)cur=targets[j].a;}"
        "for(var j=0;j<links.length;j++){links[j].classList.toggle('active',links[j]===cur);}}"
        "var tick=false;window.addEventListener('scroll',function(){if(!tick){tick=true;"
        "requestAnimationFrame(function(){upd();tick=false;});}},{passive:true});"
        "window.addEventListener('resize',upd,{passive:true});upd();})();"
    )
    return (
        '<!doctype html><html lang="zh-Hans"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1.0">'
        f'<title>{escape(title)}</title>'
        f'<link rel="stylesheet" href="{root}assets/wikipedia-modern.css?v=54">'
        f'<link rel="icon" href="{root}assets/logo.svg">'
        f'<style>{EXTRA_CSS}</style></head>'
        f'<body class="wiki-page layout-wikipedia" data-page-kind="{page_kind}" data-has-infobox="{has_info}">'
        '<div class="mw-layout">'
        '<aside id="mw-navigation" class="mw-toc-sidebar">'
        f'<a class="mw-brand" href="{root}index.html">'
        f'<img src="{root}assets/logo.svg" alt="" width="80" height="80">'
        '<span class="mw-brand-text"><strong>中国铁路百科</strong></span></a>'
        '<div class="portal mw-side-nav"><h3>浏览</h3><ul>'
        f'<li><a href="{root}index.html">{ICON_HOME}首页</a></li>'
        f'<li><a href="{root}random.html">{ICON_RANDOM}随机条目</a></li>'
        f'<li><a href="{root}recent.html">{ICON_RECENT}最近更改</a></li></ul></div>'
        '<div class="portal mw-side-nav"><h3>板块</h3><ul>'
        f'<li><a href="{root}index.html?cat=station">{ICON_STATION}车站</a></li>'
        f'<li><a href="{root}index.html?cat=line">{ICON_LINE}线路</a></li>'
        f'<li><a href="{root}index.html?cat=organization">{ICON_ORG}组织</a></li></ul></div>'
        '<div class="portal mw-side-nav"><h3>工具</h3><ul>'
        f'<li><a href="{root}feedback.html">{ICON_FEEDBACK}反馈问题</a></li>'
        f'<li><a href="{root}about.html">{ICON_INFO}关于本站</a></li>'
        f'<li><a href="{root}license.html">{ICON_LICENSE}版权声明</a></li></ul></div></aside>'
        '<main id="content" class="mw-body" role="main"><div class="page-shell layout-wikipedia">'
        '<div id="view-read-content" class="wiki-view-pane">'
        + inner +
        '</div>'
        '<footer class="wiki-footer"><p>Powered by the <a href="https://github.com/wazootech/wiki">Wiki CLI</a>'
        f' · 本网站内容受 <a href="{root}license.html">CC BY-NC-SA 4.0</a> 协议保护</p></footer>'
        '</div></main>'
        + right_col
        + '<button id="navToggle" class="nav-toggle" type="button" onclick="toggleNav()" '
        'aria-label="展开左栏" title="展开左栏">'
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" aria-hidden="true">'
        '<path d="M4 6h16M4 12h16M4 18h16"/></svg>'
        '</button>'
        + '<button id="searchToggle" class="search-toggle" type="button" onclick="toggleSearch()" '
        'aria-label="打开搜索" title="搜索">'
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" aria-hidden="true">'
        '<circle cx="11" cy="11" r="7"/><path d="M20 20l-4.2-4.2"/></svg>'
        '</button>'
        + '<div id="floatSearch" class="float-search">'
        '<div class="mw-search-box">'
        '<input type="search" id="floatSearchInput" class="mw-search-input" '
        'placeholder="搜索百科词条" autocomplete="off" '
        'oninput="onSearchInput(event,`float-suggestions`)" '
        'onkeydown="handleSearchKey(event,`float-suggestions`)">'
        '<button type="button" class="mw-search-btn" '
        'onclick="doSearch(null,document.getElementById(`floatSearchInput`))" '
        'aria-label="搜索">'
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" aria-hidden="true">'
        '<circle cx="11" cy="11" r="7"/><path d="M20 20l-4.2-4.2"/></svg>'
        '</button></div>'
        '<div id="float-suggestions" class="search-suggestions" style="display:none"></div>'
        '</div>'
        + '<button id="themeToggle" class="theme-toggle" type="button" onclick="toggleTheme()" '
        'aria-label="切换为深色模式" title="切换深色 / 浅色">'
        '<svg class="icon-moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<path d="M20 14.5A8.5 8.5 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"/></svg>'
        '<svg class="icon-sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" aria-hidden="true">'
        '<circle cx="12" cy="12" r="4.2"/>'
        '<path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2'
        'M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>'
        '</button></div>'
        f'<script>{js}</script>'
        '</body></html>')

def page_inner(title, meta, body, here, targets, related):
    kind = meta["type"]
    cat = ("车站" if kind == "station" else "线路" if kind == "line"
           else "组织" if kind == "organization" else "考据文章")
    # infobox 按「分栏」组织：每栏一个通栏标题，下面是若干「项目 / 值」行。
    # groups = [(栏标题 或 None, [(项目, 值 HTML), ...]), ...]
    groups = []
    if kind == "article":
        src = f"notes/articles/{meta['id']}.md"
        groups.append((None, [("栏目", escape(meta.get("schema:articleSection", ""))),
                              ("源", f"<code>{escape(src)}</code>")]))
    elif kind == "organization":
        src = f"notes/organizations/{meta['id']}.md"
        groups.append((None, [("类型", "组织机构"), ("源", f"<code>{escape(src)}</code>")]))
    elif kind == "station":
        def present(key):
            val = meta.get(key)
            return val if val and val != "NULL" else None

        # 邮编：正文里的「邮政编码：123456」，仅对已写明的车站显示。
        def postcode():
            m = re.search(r"邮政编码[：:]\s*(\d{6})", body)
            return m.group(1) if m else None

        basic = []
        div = admin_division(present("address"))
        if div:
            basic.append(("行政区划", escape(div)))
        type_val = present("station_type")
        if type_val:
            basic.append(("类型", escape(str(type_val))))
        grade = present("station_grade")
        if grade:
            basic.append(("等级", escape(str(grade) + "站")))
        for key, label in (("build_year", "始建年份"), ("status", "运营状态")):
            val = present(key)
            if val:
                basic.append((label, escape(str(val))))
        if basic:
            groups.append(("基本信息", basic))

        # 铁路信息代码：电报略码按路内习惯全大写，拼音码须为 3 位小写字母
        # （源数据里 2/4/5 位是异常的，不输出），TMIS 取专门字段、缺省用 id。
        codes = []
        tele = present("telecode")
        if tele:
            codes.append(("电报略码", escape(str(tele).upper())))
        py = present("pinyin_abbr")
        py = str(py).lower() if py else None
        if py and re.fullmatch(r"[a-z]{3}", py):
            codes.append(("拼音码", escape(str(py).lower())))
        tmis = present("tmis") or present("id")
        if tmis:
            codes.append(("TMIS", escape(str(tmis))))
        if codes:
            groups.append(("信息代码", codes))

        other = []
        addr = present("address")
        if addr:
            other.append(("地址", escape(str(addr))))
        pc = postcode()
        if pc:
            other.append(("邮编", escape(pc)))
        lat, lng = present("lat"), present("lng")
        if lat and lng:
            other.append(("经纬度", f"{escape(str(lat))}°N<br>{escape(str(lng))}°E"))
        if other:
            groups.append(("其他信息", other))
    else:  # line：沿用原来的平铺字段，不改变既有内容
        rows = []
        for key, label in (("station_grade", "车站等级"),
                           ("station_type", "车站类型"),
                           ("build_year", "始建年份"),
                           ("telecode", "电报码"),
                           ("pinyin_abbr", "拼音码"),
                           ("tmis", "TMIS"),
                           ("status", "运营状态")):
            val = meta.get(key)
            if key == "tmis" and not val:
                val = meta.get("id")
            if val and val != "NULL":
                rows.append((label, escape(str(val))))
        lat, lng = meta.get("lat"), meta.get("lng")
        if lat and lng and lat != "NULL" and lng != "NULL":
            rows.append(("经纬度", f"{escape(lat)}°N<br>{escape(lng)}°E"))
        if rows:
            groups.append((None, rows))
    infobox = '<table class="infobox"><tbody>'
    infobox += f'<tr><th colspan="2" class="infobox-title">{escape(title)}</th></tr>'
    infobox += '<tr><td colspan="2" class="infobox-image">'
    infobox += '<div class="infobox-image-placeholder">暂无图片</div></td></tr>'
    for section, rows in groups:
        if section:
            infobox += f'<tr><th colspan="2" class="infobox-section">{escape(section)}</th></tr>'
        for k, v in rows:
            parts = v.split("<br>")
            if len(parts) > 1:
                infobox += (f'<tr><th rowspan="{len(parts)}" class="infobox-key">{escape(k)}</th>'
                            f'<td>{parts[0]}</td></tr>')
                for part in parts[1:]:
                    infobox += f'<tr><td>{part}</td></tr>'
            else:
                infobox += f'<tr><th class="infobox-key">{escape(k)}</th><td>{v}</td></tr>'
    # 可选：车站 infobox 追加自定义 HTML 片段（如邻接车站示意）。
    # 片段按条目 id 命名，放在 tools/infobox_snippets/<id>.html；仅站点 id 对应文件存在时注入，
    # 缺失则完全跳过，不影响其余条目。片段由维护者手写，构建时不转义直接嵌入。
    if kind == "station" and meta["id"] != "12392":
        snippet = ROOT / "tools" / "infobox_snippets" / (str(meta["id"]) + ".html")
        if snippet.is_file():
            infobox += snippet.read_text(encoding="utf-8")
    infobox += "</tbody></table>"
    catlinks = ('<div class="catlinks"><span class="catlinks-label">分类：</span>'
                f'<ul class="catlinks-list"><li class="catlinks-item"><a href="{here}/index.html">{cat}</a></li></ul></div>')
    rel = ("<h2>相关条目</h2><ul>" + "".join(
        f'<li><a href="{escape(targets[t])}">{escape(t)}</a></li>' for t in related if t in targets) + "</ul>") if related else ""
    # 可选：车站正文按 id 注入片段（如「接入线路」示意），插到「历史」一节之前。
    article_inner = body_html(body, targets)
    if kind == "station":
        snippet = ROOT / "tools" / "article_snippets" / (str(meta["id"]) + ".html")
        if snippet.is_file():
            frag = snippet.read_text(encoding="utf-8")
            marker = '<h2 id="历史">历史</h2>'
            article_inner = article_inner.replace(marker, frag + marker, 1) if marker in article_inner else frag + article_inner
    return (
        '<div class="mw-title-row">'
        f'<h1 class="firstHeading" id="firstHeading">{escape(title)}</h1>'
        '</div>'
        '<article id="article-top">' + article_inner + rel + '</article>'
        + catlinks,
        infobox)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    assets = OUT / "assets"
    assets.mkdir(exist_ok=True)
    # 只复制 WIKI_SKIN 指定的那套皮肤，避免多套皮肤的同名文件互相覆盖。
    if not SKIN.is_dir():
        raise SystemExit(f"skin folder not found: {SKIN} "
                         f"(set WIKI_SKIN to a folder under tools/skin/)")
    for src in sorted(SKIN.rglob("*")):
        if src.is_file():
            shutil.copyfile(src, assets / src.name)
    # logo.svg 在 tools/skin/ 根目录，不在皮肤子目录里。
    logo = SKIN_ROOT / "logo.svg"
    if logo.is_file():
        shutil.copyfile(logo, assets / logo.name)

    sources = []
    md_paths = {}
    mtimes = {}
    # stations/ 已扁平化为 <站名>.md（lines/ 仍按 id//1000 分目录）；
    # 两类笔记都靠 frontmatter 的 type/id 识别，不依赖文件名或所在目录。
    for path in sorted(NOTES.glob("**/*.md")):
        if path.name == "README.md":
            continue
        meta, body = parse(path)
        kind, id_ = meta.get("type"), meta.get("id")
        if kind not in ("station", "line") or not id_:
            continue
        title = meta.get("name", "") + ("站" if kind == "station" else "")
        rel = Path(kind + "s") / str(int(id_) // 1000) / (id_ + ".html")
        md_paths[str(path.relative_to(NOTES)).replace(os.sep, "/")[:-3]] = str(rel).replace(os.sep, "/")
        sources.append((title, rel, meta, strip_private(body)))
        mtimes[title] = path.stat().st_mtime

    for path in sorted(ARTICLES.glob("*.md")):
        meta, body = parse(path)
        if meta.get("type") != "schema:Article":
            continue
        title = next((l[2:].strip() for l in body.splitlines() if l.startswith("# ")), path.stem)
        meta = dict(meta, type="article", id=path.stem, name=title)
        rel = Path("articles") / path.stem / "index.html"
        md_paths[f"articles/{path.stem}"] = str(rel).replace(os.sep, "/")
        sources.append((title, rel, meta, strip_private(body)))
        mtimes[title] = path.stat().st_mtime

    for path in sorted(ORGANIZATIONS.glob("*.md")):
        meta, body = parse(path)
        if meta.get("type") != "organization":
            continue
        title = next((l[2:].strip() for l in body.splitlines() if l.startswith("# ")), path.stem)
        meta = dict(meta, type="organization", id=path.stem, name=title)
        rel = Path("organizations") / path.stem / "index.html"
        md_paths[f"organizations/{path.stem}"] = str(rel).replace(os.sep, "/")
        sources.append((title, rel, meta, strip_private(body)))
        mtimes[title] = path.stat().st_mtime

    counts = (sum(1 for _, _, m, _ in sources if m["type"] == "station"),
              sum(1 for _, _, m, _ in sources if m["type"] == "line"),
              sum(1 for _, _, m, _ in sources if m["type"] == "article"),
              sum(1 for _, _, m, _ in sources if m["type"] == "organization"))
    targets = {t: os.path.relpath(str(OUT / r), str(OUT)).replace(os.sep, "/") for t, r, _, _ in sources}
    targets.update({m["id"]: targets[t] for t, _, m, _ in sources
                    if m["type"] in ("article", "organization")})
    targets.update(md_paths)

    article_names = {m["id"]: t for t, _, m, _ in sources if m["type"] == "article"}
    for title, rel, meta, body in sources:
        target = OUT / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        here = os.path.relpath(str(OUT), str(target.parent)).replace(os.sep, "/")
        links = [article_names.get(x.strip(), x.strip()) for x in meta.get("links", "").split(",") if x.strip()]
        def local(t):
            return os.path.relpath(str(OUT / targets[t]), str(target.parent)).replace(os.sep, "/")
        local_targets = {}
        for t in list(re.findall(r"\[\[([^\]|]+)", body)) + list(re.findall(r"\[([^\]]+)\]\(([^)]+)\)", body)):
            key = md_key(t[1]) if isinstance(t, tuple) else t
            if key in targets:
                local_targets[key] = local(key)
        local_targets.update({t: local(t) for t in links if t in targets})
        inner, infobox = page_inner(title, meta, body, here, local_targets, links)
        target.write_text(shell(title, here, inner, counts, body, infobox=infobox), encoding="utf-8", newline="\n")

    index_md = ARTICLES / "index.md"
    if index_md.exists():
        index_source = index_md.read_text(encoding="utf-8")
        _, index_body = parse(index_md)
    else:
        index_source = "# 中国铁路百科\n"
        index_body = index_source
    index_title = next((l[2:].strip() for l in index_body.splitlines() if l.startswith("# ")), "中国铁路百科")
    tagline = next((l.strip() for l in index_body.splitlines()[1:] if l.strip()), "")

    # 首页只放标题和搜索框：全部条目内嵌为搜索索引，输入时给建议，回车才出结果列表
    labels = {"station": "车站", "line": "线路", "article": "考据文章", "organization": "组织"}
    rows = sorted(((t, targets[t], labels[m["type"]]) for t, _, m, _ in sources), key=lambda r: r[0])
    search_data = "[\n" + ",\n".join(
        "[" + ",".join(json.dumps(x, ensure_ascii=False) for x in r) + "]" for r in rows) + "\n]"

    inner = (
        '<section class="home-hero">'
        '<div class="home-mark"><img src="assets/logo.svg" alt="" width="72" height="72"></div>'
        f'<h1 class="home-title" id="firstHeading">{escape(index_title)}</h1>'
        f'<p class="home-tagline">{escape(tagline)}</p>'
        '<div class="home-search-wrap"><div class="home-search">'
        '<input type="search" id="homeSearch" class="home-search-input" '
        'placeholder="搜索车站、线路或考据文章" autocomplete="off" '
        'oninput="homeOnInput(event)" onkeydown="homeOnKey(event)">'
        '<button type="button" class="home-search-btn" onclick="homeSubmit()">搜索</button>'
        '</div><div id="homeSuggestions" class="home-suggestions"></div></div>'
        '<p class="home-stats">现有 '
        f'<b>{counts[0]}</b> 座车站 · <b>{counts[1]}</b> 条线路 · <b>{counts[2]}</b> 篇考据文章 · <b>{counts[3]}</b> 个组织</p>'
        '<nav class="home-quick">'
        '<a href="index.html?cat=station">浏览车站</a>'
        '<a href="index.html?cat=line">浏览线路</a>'
        '<a href="index.html?cat=article">考据文章</a>'
        '<a href="index.html?cat=organization">组织</a>'
        '<a href="#" onclick="return homeRandom()">随机条目</a>'
        '<a href="recent.html">最近更改</a>'
        '</nav></section>'
        '<section id="searchResults" class="home-results" hidden></section>'
    )

    home_js = """
var HOME_DATA=__HOME_DATA__;
var _box=document.getElementById('homeSuggestions');
var _input=document.getElementById('homeSearch');
var _results=document.getElementById('searchResults');
var _hBox=document.getElementById('search-suggestions');
var _hInput=document.getElementById('searchInput');
function esc(s){return String(s).replace(/[&<>"']/g,function(c){
  return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];
});}
function findRows(q){
  q=String(q||'').trim().toLowerCase();if(!q)return [];
  var out=[];for(var i=0;i<HOME_DATA.length;i++){
    if(HOME_DATA[i][0].toLowerCase().indexOf(q)>=0){out.push(HOME_DATA[i]);if(out.length>=200)break;}
  }return out;
}
function showSuggestions(rows,target){
  target.replaceChildren();
  if(!rows.length){target.style.display='none';return;}
  rows.slice(0,10).forEach(function(r){
    var item=document.createElement('div');item.className='suggestion-item';
    var t=document.createElement('span');t.className='suggestion-title';t.textContent=r[0];
    var s=document.createElement('span');s.className='suggestion-type';s.textContent=r[2];
    item.appendChild(t);item.appendChild(s);
    item.onmousedown=function(e){e.preventDefault();location.href=r[1];};
    target.appendChild(item);
  });
  target.style.display='block';
}
function renderList(title,rows,limit){
  limit=limit||500;var shown=rows.slice(0,limit);var html='<h2>'+esc(title)+'</h2>';
  if(!shown.length){html+='<p class="home-empty">没有找到匹配的条目。</p>';}
  else{
    html+='<ul class="home-result-list">';
    shown.forEach(function(r){html+='<li><a href="'+esc(r[1])+'">'+esc(r[0])+'</a><span class="home-result-type">'+esc(r[2])+'</span></li>';});
    html+='</ul>';
    if(rows.length>limit)html+='<p class="home-empty">仅显示前 '+limit+' 条，请输入关键词缩小范围。</p>';
  }
  _results.innerHTML=html;_results.hidden=false;
}
function applyQuery(){
  var params=new URLSearchParams(location.search);
  var q=params.get('q')||'',cat=params.get('cat')||'';
  if(q){
    _input.value=q;if(_hInput)_hInput.value=q;
    var rows=findRows(q);renderList('搜索“'+q+'”（'+rows.length+' 条）',rows);
  }else if(cat){
    var names={station:'车站',line:'线路',article:'考据文章',organization:'组织'},label=names[cat]||cat;
    var rows2=HOME_DATA.filter(function(r){return r[2]===label;});
    renderList(label+'（'+rows2.length+' 条）',rows2);
  }else{_results.hidden=true;_results.innerHTML='';}
}
function homeSubmit(){
  var q=_input.value.trim();location.href=q?('index.html?q='+encodeURIComponent(q)):'index.html';
}
function homeOnInput(e){
  var q=e.target.value.trim();showSuggestions(findRows(q),_box);
  if(q){var rows=findRows(q);renderList('搜索“'+q+'”（'+rows.length+' 条）',rows);}
  else{_results.hidden=true;_results.innerHTML='';}
}
function homeOnKey(e){
  if(e.key==='Enter'){e.preventDefault();homeSubmit();}
  else if(e.key==='Escape'){_box.style.display='none';}
}
function homeRandom(){
  var r=HOME_DATA[Math.floor(Math.random()*HOME_DATA.length)];if(r)location.href=r[1];return false;
}
window.onSearchInput=function(e){showSuggestions(findRows(e.target.value),_hBox);};
applyQuery();
""".replace("__HOME_DATA__", search_data)

    index = shell(index_title, ".", inner, counts, index_source, page_kind="index")
    index = index.replace("</head>", f"<style>{HOME_CSS}</style></head>")
    index = index.replace("</body></html>", f"<script>{home_js}</script></body></html>")
    (OUT / "index.html").write_text(index, encoding="utf-8", newline="\n")

    # 真正的随机入口：全站侧栏都指向 random.html，它从全部条目里抽一条并
    # location.replace 过去（不用 href，避免后退键卡在跳转页上）。
    random_js = """
var RANDOM_DATA=__HOME_DATA__;
(function(){
  var hint=document.getElementById('randomHint');
  if(!RANDOM_DATA.length){if(hint)hint.textContent='没有可用的随机条目。';return;}
  var r=RANDOM_DATA[Math.floor(Math.random()*RANDOM_DATA.length)];
  location.replace(r[1]);
})();
""".replace("__HOME_DATA__", search_data)
    fallback = (f'<a href="{escape(rows[0][1])}">{escape(rows[0][0])}</a>' if rows
                else '<a href="index.html">首页</a>')
    random_inner = (
        '<div class="mw-title-row">'
        '<h1 class="firstHeading" id="firstHeading">随机条目</h1></div>'
        '<p id="randomHint">正在随机打开一个条目…</p>'
        f'<noscript><p>随机跳转需要 JavaScript，请从 {fallback} 开始浏览。</p></noscript>'
    )
    random_page = shell("随机条目", ".", random_inner, counts, "# 随机条目\n")
    random_page = random_page.replace(
        "</body></html>", f"<script>{random_js}</script></body></html>")
    (OUT / "random.html").write_text(random_page, encoding="utf-8", newline="\n")

    recent = sorted(sources, key=lambda s: mtimes.get(s[0], 0), reverse=True)[:50]
    recent_items = "".join(
        f'<li><a href="{escape(targets[t])}">{escape(t)}</a>'
        f'<span class="mw-recent-date">{datetime.fromtimestamp(mtimes.get(t, 0)).strftime("%Y-%m-%d")}</span></li>'
        for t, _, _, _ in recent)
    recent_inner = (
        '<div class="mw-title-row">'
        '<h1 class="firstHeading" id="firstHeading">最近更改</h1></div>'
        '<h2>最近更新的条目</h2><ul class="mw-recent-list">'
        + recent_items + '</ul>')
    recent_source = "# 最近更改\n## 最近更新的条目\n"
    (OUT / "recent.html").write_text(
        shell("最近更改", ".", recent_inner, counts, recent_source), encoding="utf-8", newline="\n")

    # 站点元页面：版权声明、反馈问题、关于本站，与 recent.html 同样由脚本生成。
    license_inner = (
        '<div class="mw-title-row">'
        '<h1 class="firstHeading" id="firstHeading">版权声明</h1></div>'
        '<h2 id="授权协议">授权协议</h2>'
        '<p>本网站「中国铁路百科」（<a href="https://cnrail.wiki/">cnrail.wiki</a>）中的原创内容，'
        '包括但不限于车站与线路条目、组织机构条目、考据文章、排版与设计，'
        '除另有注明外，依 <a href="https://creativecommons.org/licenses/by-nc-sa/4.0/deed.zh-hans" '
        'target="_blank" rel="noopener">知识共享 署名-非商业性使用-相同方式共享 4.0 国际</a>'
        '（CC BY-NC-SA 4.0）协议授权。</p>'
        '<p>协议摘要见 <a href="https://creativecommons.org/licenses/by-nc-sa/4.0/deed.zh-hans" '
        'target="_blank" rel="noopener">中文说明</a>，法律文本见 '
        '<a href="https://creativecommons.org/licenses/by-nc-sa/4.0/legalcode.zh-hans" '
        'target="_blank" rel="noopener">legalcode.zh-hans</a>。</p>'
        '<h2 id="你可以做什么">你可以做什么</h2>'
        '<ul><li><b>分享</b>：复制、发布、传播本网站内容。</li>'
        '<li><b>改编</b>：翻译、节选、改写，或基于本网站内容创作新作品。</li></ul>'
        '<h2 id="你必须遵守的条件">你必须遵守的条件</h2>'
        '<ul>'
        '<li><b>署名（BY）</b>：保留原作者标识，链接到本协议，并注明是否修改了内容。'
        '推荐写法：「中国铁路百科（https://cnrail.wiki/），依 CC BY-NC-SA 4.0 授权；本文有／无修改」。</li>'
        '<li><b>非商业性使用（NC）</b>：不得以商业目的或金钱报酬使用本网站内容。</li>'
        '<li><b>相同方式共享（SA）</b>：若改编本网站内容，衍生作品须以同样的 CC BY-NC-SA 4.0 '
        '协议（或兼容协议）发布。</li>'
        '</ul>'
        '<p>此外，不得附加额外限制，不得暗示本网站授予你超出本协议的权利，'
        '也不得暗示本网站为你的使用背书。</p>'
        '<h2 id="不适用部分">不适用部分</h2>'
        '<p>以下内容不受本协议约束，其权利归各自权利人所有：</p>'
        '<ul>'
        '<li>本站引用的第三方资料、图片、表格等，版权归原作者或出版方所有，'
        '请遵循来源页面的授权条件；</li>'
        '<li>网站使用的图标（Lucide 素材，ISC 许可）与「Wiki CLI」等第三方软件、商标；</li>'
        '<li>本站链接指向的外部网站，其内容由各站自行负责。</li>'
        '</ul>'
        '<h2 id="免责声明">免责声明</h2>'
        '<p>本站内容依据公开资料整理，力求准确，但不保证完整无误，也不构成任何专业意见。'
        '涉及行车、工程、法律等实际用途时，请以官方发布为准。'
        '使用本站内容所产生的任何后果，本站不承担法律责任。</p>'
    )
    (OUT / "license.html").write_text(
        shell("版权声明", ".", license_inner, counts,
              "# 版权声明\n## 授权协议\n## 你可以做什么\n## 你必须遵守的条件\n"
              "## 不适用部分\n## 免责声明\n"),
        encoding="utf-8", newline="\n")

    feedback_inner = (
        '<div class="mw-title-row">'
        '<h1 class="firstHeading" id="firstHeading">反馈问题</h1></div>'
        '<p>发现内容错误、错别字、失效链接，或对本站有改进建议？欢迎反馈。</p>'
        '<h2 id="反馈渠道">反馈渠道</h2>'
        '<p>本站没有后端与评论区，反馈统一通过 GitHub Issues 提交：'
        '<a href="https://github.com/Morista-8799/Railway_wiki/issues" '
        'target="_blank" rel="noopener">前往 Issues 提交反馈</a>。</p>'
        '<p>提交前请先搜索已有 Issue，避免重复；如已有相同问题，可在原 Issue 下补充。</p>'
        '<h2 id="反馈前请先做">反馈前请先做</h2>'
        '<ul>'
        '<li>刷新页面（Ctrl+F5）后再确认一次，排除缓存影响。</li>'
        '<li>确认不是浏览器设置或网络环境导致的问题。</li>'
        '<li>准备好涉及的条目名称或页面链接。</li>'
        '</ul>'
        '<h2 id="怎样写一条有效的反馈">怎样写一条有效的反馈</h2>'
        '<ul>'
        '<li><b>标题</b>：一句话概括，例如「XX站 条目年份错误」。</li>'
        '<li><b>位置</b>：给出条目名称或完整链接。</li>'
        '<li><b>问题</b>：说明页面上写了什么、你认为应该是什么。</li>'
        '<li><b>依据</b>：如有，请附上方志、公报、官方资料等来源链接，便于核实。</li>'
        '<li><b>截图</b>：涉及显示异常时请附截图与浏览器信息。</li>'
        '</ul>'
        '<h2 id="处理范围">处理范围</h2>'
        '<ul>'
        '<li><b>内容问题</b>：事实错误、错别字、遗漏、失效链接、分类错误。</li>'
        '<li><b>技术问题</b>：页面显示异常、搜索或跳转失效、移动端适配问题。</li>'
        '<li><b>功能建议</b>：新条目需求、界面与交互改进建议。</li>'
        '</ul>'
        '<p>以下反馈暂不受理：与本站无关的议题、无法核实的传闻、'
        '涉及个人隐私或人身攻击的内容，以及要求删除合法公开信息的请求。</p>'
        '<h2 id="处理流程">处理流程</h2>'
        '<p>维护者核实后，会在 <code>notes/</code> 中修改对应 Markdown 源文件，'
        '重新构建站点并发布；处理结果可在原 Issue 中查看。'
        '紧急或重大错误请直接在 Issue 标题中注明。</p>'
        '<h2 id="隐私说明">隐私说明</h2>'
        '<p>Issue 是公开页面，请勿在反馈中提交身份证号、联系方式等敏感个人信息。'
        '本站不会主动收集访客信息。</p>'
    )
    (OUT / "feedback.html").write_text(
        shell("反馈问题", ".", feedback_inner, counts,
              "# 反馈问题\n## 反馈渠道\n## 反馈前请先做\n## 怎样写一条有效的反馈\n"
              "## 处理范围\n## 处理流程\n## 隐私说明\n"),
        encoding="utf-8", newline="\n")

    about_inner = (
        '<div class="mw-title-row">'
        '<h1 class="firstHeading" id="firstHeading">关于本站</h1></div>'
        '<h2 id="本站是什么">本站是什么</h2>'
        '<p>中国铁路百科（<a href="https://cnrail.wiki/">cnrail.wiki</a>）'
        '是一个中文中国铁路主题百科网站，收录车站、线路、组织机构与相关史料，'
        '目标是提供准确、可核查、便于检索的铁路资料。</p>'
        '<h2 id="内容范围">内容范围</h2>'
        f'<p>目前收录 <b>{counts[0]}</b> 座车站、<b>{counts[1]}</b> 条线路、'
        f'<b>{counts[3]}</b> 个组织机构和 <b>{counts[2]}</b> 篇考据文章。'
        '可从<a href="index.html">首页</a>搜索或按类别浏览，'
        '也可用<a href="random.html">随机条目</a>随意翻阅。</p>'
        '<h2 id="内容从哪里来">内容从哪里来</h2>'
        '<p>条目依据公开的铁路系统方志、地方志相关章节、学术论文与行业标准整理，'
        '正文只写确定事实并附编号引用。存在争议的说法、考据过程与待考内容'
        '不写入发布稿，仅保存在源码仓库的 <code>notes/history/</code> 目录中。</p>'
        '<h2 id="如何编写">如何编写</h2>'
        '<p>本站是纯静态站：所有内容以 Markdown 形式存放在 '
        '<a href="https://github.com/Morista-8799/Railway_wiki" '
        'target="_blank" rel="noopener">源码仓库</a> 的 <code>notes/</code> 下，'
        '由构建脚本生成 HTML 后直接发布，没有数据库，也没有服务端程序。</p>'
        '<h2 id="技术实现">技术实现</h2>'
        '<p>站点由 Python 标准库脚本生成，构建过程不联网；'
        '前端为原生 HTML、CSS 与 JavaScript，支持全文搜索、分类浏览、'
        '随机跳转与深色模式。页面底层基于 '
        '<a href="https://github.com/wazootech/wiki" target="_blank" rel="noopener">Wiki CLI</a>。</p>'
        '<h2 id="参与和反馈">参与和反馈</h2>'
        '<p>发现问题或有建议，请通过<a href="feedback.html">反馈问题</a>页面提交。'
        '本站内容依 <a href="license.html">CC BY-NC-SA 4.0</a> 协议授权，'
        '转载与改编请先阅读<a href="license.html">版权声明</a>。</p>'
        '<h2 id="相关链接">相关链接</h2>'
        '<ul>'
        '<li><a href="index.html">首页</a></li>'
        '<li><a href="recent.html">最近更改</a></li>'
        '<li><a href="feedback.html">反馈问题</a></li>'
        '<li><a href="license.html">版权声明</a></li>'
        '<li><a href="https://github.com/Morista-8799/Railway_wiki" target="_blank" rel="noopener">源码仓库</a></li>'
        '</ul>'
    )
    about_source = ("# 关于本站\n## 本站是什么\n## 内容范围\n## 内容从哪里来\n"
                    "## 如何编写\n## 技术实现\n## 参与和反馈\n## 相关链接\n")
    (OUT / "about.html").write_text(
        shell("关于本站", ".", about_inner, counts, about_source), encoding="utf-8", newline="\n")

    print(f"built {len(sources)} pages + index + random + recent + license + feedback + about "
          f"to {OUT.relative_to(ROOT)} "
          f"({counts[0]} stations, {counts[1]} lines, {counts[2]} articles, {counts[3]} organizations)")


if __name__ == "__main__":
    main()
