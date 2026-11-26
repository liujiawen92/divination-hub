#!/usr/bin/env python3
"""把一张命盘组合成单页 HTML：八字盘面 + 紫微十二宫 + 事业 + 姻缘 + 八宅。

与「一次性脚本」的区别：所有解读文案都由命盘数据按规则生成，
换一个人的出生信息，换年份，都能直接跑，不需要改代码。

用法：
    python tools/compose_page.py --birth "1990-05-15 12:00" --gender 男 \
        --longitude 116.40 --year 2026 --out chart.html

可选：
    --notes  <json>   把人工解读（plain/summary/advice/pillars/dayun/years）注入底页
    --vendor <dir>    指向含 lunar_python 的目录（默认读环境，不设则要求已 pip 安装）

依赖：lunar_python（奇门/紫微/风水择日/进阶八字），见 scripts/requirements.txt
"""

from __future__ import annotations

import argparse
import datetime as _dt
import html
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
SKILL_ROOT = TOOLS.parent
SCRIPTS = SKILL_ROOT / "scripts"

ZHIS = "子丑寅卯辰巳午未申酉戌亥"
GAN_WUXING = {"甲": "木", "乙": "木", "丙": "火", "丁": "火", "戊": "土",
              "己": "土", "庚": "金", "辛": "金", "壬": "水", "癸": "水"}
BRANCH_DIR = {"坎": "北", "艮": "东北", "震": "东", "巽": "东南",
              "离": "南", "坤": "西南", "兑": "西", "乾": "西北"}
STAR_LUCK = {"生气": "上吉", "延年": "上吉", "天医": "中吉", "伏位": "小吉",
             "祸害": "小凶", "六煞": "次凶", "五鬼": "大凶", "绝命": "大凶"}
SIHUA_ORDER = {"化禄": 1, "化权": 2, "化科": 3, "化忌": 4}

# ---------------------------------------------------------------- 规则表

STAR_TRAIT = {
    "紫微": ("掌控、要场面", "主心骨"),
    "天机": ("变动、谋略", "点子多"),
    "太阳": ("付出、显扬", "给得多"),
    "武曲": ("执行、硬朗", "说一不二"),
    "天同": ("安逸、人缘", "图舒服"),
    "廉贞": ("原则、边界", "较敏感"),
    "天府": ("稳定、储备", "守得住"),
    "太阴": ("积蓄、隐性", "慢热"),
    "贪狼": ("交际、欲望", "多线"),
    "巨门": ("口舌、辨说", "较真"),
    "天相": ("协调、体面", "讲面子"),
    "天梁": ("庇护、原则", "长辈缘"),
    "七杀": ("冲锋、独断", "硬碰"),
    "破军": ("破旧立新", "重构"),
}
MINOR_TRAIT = {
    "擎羊": "急与摩擦", "陀罗": "拖与反复", "火星": "来得突然", "铃星": "闷着的火",
    "地空": "容易落空", "地劫": "容易耗损", "禄存": "积存", "天马": "走动",
    "左辅": "有助力", "右弼": "有助力", "文昌": "文书", "文曲": "表达",
    "天魁": "贵人", "天钺": "贵人",
}
BRIGHT_LEVEL = {"庙": "力气最足", "旺": "力气足", "得地": "中等偏上",
                "利": "中等", "不得地": "偏弱", "落陷": "使不出劲"}
PALACE_THEME = {
    "命宫": "自我定型", "父母": "长辈与规矩", "福德": "心态与投入", "田宅": "家底与积累",
    "官禄": "事业主场", "交友": "圈子与合伙", "迁移": "外部与走动", "疾厄": "身体与节奏",
    "财帛": "现金流", "子女": "作品与后人", "夫妻": "关系", "兄弟": "同辈往来",
}

ZTERMS = {
    "命宫": ("整张盘的中心宫，代表「你这个人」的基本格局与底色。", "紫微斗数通行口径"),
    "身宫": ("后天实际发力、着力的方向，通常与命宫一起看。", "紫微斗数通行口径"),
    "五行局": ("决定大限从几岁起排的基数：水二、木三、金四、土五、火六。", "紫微斗数通行口径"),
    "命主": ("命盘自带的两个「主轴星」之一，看整体气质。", "紫微斗数通行口径"),
    "身主": ("另一个主轴星，偏向后天取向与行动方式。", "紫微斗数通行口径"),
    "大限": ("约十年一段的阶段，每一段由十二宫中的某一宫主管。", "紫微斗数通行口径"),
    "流年": ("以当年干支为一年的主轴，看这一年重点落在哪个宫。", "紫微斗数通行口径"),
    "生年四化": ("出生年的天干，让四颗星分别变强、变显、变松、变粘；这是紫微看事的主要抓手。", "紫微斗数通行口径"),
    "三方四正": ("看一个宫时，连带它的对宫与两个三合宫一起看，共四宫。", "紫微斗数通行口径"),
    "化禄": ("变顺、变松、机会变多。", "紫微斗数通行口径"),
    "化权": ("变强、要主控、容易扩张。", "紫微斗数通行口径"),
    "化科": ("变显、被看见，常与名声、学业、文书有关。", "紫微斗数通行口径"),
    "化忌": ("变粘、放不下，容易卡住或反复。", "紫微斗数通行口径"),
    "庙": ("亮度最高，星的力气使得最足。", "紫微斗数通行口径"),
    "旺": ("很亮，力气足。", "紫微斗数通行口径"),
    "得地": ("中上，能用。", "紫微斗数通行口径"),
    "利": ("中等，尚可。", "紫微斗数通行口径"),
    "平": ("平平，力气一般。", "紫微斗数通行口径"),
    "不得地": ("偏弱，力气使不出来。", "紫微斗数通行口径"),
    "落陷": ("最弱的一档，星的正面力气难以发挥。", "紫微斗数通行口径"),
    "空宫": ("该宫没有主星。解读时通常借对宫星曜来看，不必在盘面上补。", "紫微斗数通行口径"),
    "西四命": ("八宅的两组之一：西四＝乾、兑、艮、坤；东四＝坎、离、震、巽。", "八宅明镜 · 通行口径"),
    "东四命": ("八宅的两组之一：东四＝坎、离、震、巽；西四＝乾、兑、艮、坤。", "八宅明镜 · 通行口径"),
    "生气": ("四吉方之一，主生发、机会。", "八宅明镜 · 通行口径"),
    "延年": ("四吉方之一，主和顺、长久。", "八宅明镜 · 通行口径"),
    "天医": ("四吉方之一，主调养、修复。", "八宅明镜 · 通行口径"),
    "伏位": ("四吉方之一，主安稳、守成。", "八宅明镜 · 通行口径"),
    "祸害": ("四凶方之一，主小摩擦、口舌。", "八宅明镜 · 通行口径"),
    "六煞": ("四凶方之一，主牵扯、耗神。", "八宅明镜 · 通行口径"),
    "五鬼": ("四凶方之一，主变动、是非。", "八宅明镜 · 通行口径"),
    "绝命": ("四凶方之一，力气最不顺的一档。", "八宅明镜 · 通行口径"),
}
for _name, (_t, _b) in STAR_TRAIT.items():
    ZTERMS[_name] = (f"主{_t}。", "紫微斗数通行口径")
for _name, _t in MINOR_TRAIT.items():
    ZTERMS[_name] = (f"辅星，主{_t}。", "紫微斗数通行口径")


# ---------------------------------------------------------------- 小工具

def esc(s: object) -> str:
    return html.escape(str(s), quote=False)


def term(label: str) -> str:
    if label not in ZTERMS:
        return esc(label)
    return f'<button type="button" class="term" data-zterm="{esc(label)}">{esc(label)}</button>'


def zage(palace: str, text: str, fmt: str = "range", prefix: str = "") -> str:
    extra = f' data-fmt="{fmt}"' if fmt != "range" else ""
    extra += f' data-prefix="{esc(prefix)}"' if prefix else ""
    shown = f"{prefix} {text}" if prefix else text
    return f'<span class="z-age" data-palace="{esc(palace)}"{extra}>{esc(shown)}</span>'


def star_html(s: dict) -> str:
    bits = []
    if s.get("brightness"):
        bits.append(term(s["brightness"]))
    if s.get("sihua"):
        bits.append(term(s["sihua"]))
    tail = "·".join(bits)
    return term(s["name"]) + (f"（{tail}）" if tail else "")


def palace_stars(p: dict) -> str:
    return "　".join(star_html(s) for s in p["major_stars"]) or term("空宫")


def palace_minor(p: dict) -> str:
    return "、".join(term(s["name"]) for s in p.get("minor_stars") or [])


def stars_plain(p: dict) -> str:
    return "、".join(
        s["name"] + (f"（{s['brightness']}）" if s.get("brightness") else "")
        for s in p["major_stars"]) or "空宫"


def card(title: str, p: dict) -> str:
    rows = ['<div class="pcard">', f"<h3>{esc(title)}</h3>",
            f'<p>{p["ganzhi"]}　{palace_stars(p)}</p>']
    m = palace_minor(p)
    if m:
        rows.append(f'<p class="hint">辅星：{m}</p>')
    rows.append("</div>")
    return "\n".join(rows)


# ---------------------------------------------------------------- 数据装载

def run_script(args: list[str], vendor: str | None) -> str:
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    if vendor:
        env["PYTHONPATH"] = vendor + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    r = subprocess.run([sys.executable, *args], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=env)
    if r.returncode != 0:
        err = (r.stderr or r.stdout or "").strip().splitlines()
        raise SystemExit("命令失败：{}\n{}".format(" ".join(args), err[-1] if err else "（无输出）"))
    return r.stdout


def load_ziwei(birth: str, gender: str, year: int, vendor: str | None, workdir: Path) -> dict:
    inp = workdir / "ziwei_in.json"
    out = workdir / "ziwei_out.json"
    inp.write_text(json.dumps({
        "calendar_type": "solar", "birth_time": birth, "is_leap_month": False,
        "gender": gender, "late_zi_rule": "next_day", "leap_month_rule": "split_15",
        "query_year": year,
    }, ensure_ascii=False), encoding="utf-8")
    run_script([str(SCRIPTS / "ziwei/ziwei_cli.py"), "--input", str(inp), "--output", str(out)], vendor)
    return json.loads(out.read_text(encoding="utf-8"))


def load_mingua(birth_date: str, gender: str, vendor: str | None) -> dict:
    flag = "m" if gender in ("男", "m", "M", "male") else "f"
    txt = run_script([str(SCRIPTS / "fengshui/fengshui.py"), "mingua",
                      "--birth", birth_date, "--gender", flag, "--json"], vendor)
    return json.loads(txt)


# ---------------------------------------------------------------- 章节生成

def decadal_list(c: dict) -> list[dict]:
    return sorted(c["palaces"], key=lambda p: p["decadal"]["start_age"])


def stage_window(c: dict, h: dict) -> tuple[list[dict], dict]:
    """取「上一段 / 当前 / 下一段」三个大限。

    按位置取，不按宫名——顺行逆行都适用。
    若当前虚岁超出十二大限的覆盖范围（很老的出生年），退回最后一步，不报错。
    """
    seq = decadal_list(c)
    cur_name = (h.get("decadal") or {}).get("natal_palace")
    idx = next((i for i, p in enumerate(seq) if p["name"] == cur_name), None)
    if idx is None:
        age = h.get("nominal_age")
        if age:
            idx = next((i for i, p in enumerate(seq)
                        if p["decadal"]["start_age"] <= age <= p["decadal"]["end_age"]), None)
        if idx is None:
            idx = len(seq) - 1 if (age or 0) > seq[-1]["decadal"]["end_age"] else 0
    lo, hi = max(0, idx - 1), min(len(seq) - 1, idx + 1)
    return seq[lo:hi + 1], seq[idx]


def trine_branches(c: dict, palace_name: str) -> set[str]:
    """某宫的三方四正（本宫 + 对宫 + 两个三合）地支集合。"""
    p = next(x for x in c["palaces"] if x["name"] == palace_name)
    i = ZHIS.index(p["branch"])
    return {p["branch"], ZHIS[(i + 4) % 12], ZHIS[(i + 8) % 12], ZHIS[(i + 6) % 12]}


def stage_block(p: dict, kind: str, core: set[str]) -> tuple[str, str]:
    """返回 (标题, 正文)。core 是该主题的三方四正地支集合。"""
    s, e = p["decadal"]["start_age"], p["decadal"]["end_age"]
    theme = PALACE_THEME.get(p["name"], p["name"])
    lens = {"career": "事业与钱", "marriage": "关系"}[kind]
    minor = "、".join(q["name"] for q in p.get("minor_stars") or [])
    tail = f"；辅星有{minor}" if minor else ""
    title = f"{theme}（{zage(p['name'], f'{s}–{e} 岁')}）"
    if p["branch"] in core:
        body = (f"这十年正压在{lens}的三方四正上：{lens}会被推成主线，"
                f"主星是{stars_plain(p)}{tail}。")
    else:
        body = (f"这十年行{p['name']}宫，{lens}不唱主角，而是被「{theme}」牵着走，"
                f"主星是{stars_plain(p)}{tail}。")
    return title, body


SS_TRAIT = {
    "比肩": "同辈并肩，也主分账", "劫财": "竞争与被分走", "食神": "表达与输出",
    "伤官": "想法多、要出头", "正财": "稳定收入", "偏财": "波动进项",
    "正官": "规则与责任", "七杀": "压力与硬碰", "正印": "学习与靠山",
    "偏印": "钻研与想得多",
}
PILLAR_MEANING = {"年": "早年环境与长辈一方", "月": "成长与工作环境",
                  "日": "你本人与伴侣位", "时": "晚景、子女与收尾方式"}


def auto_notes(facts: dict, year: int) -> dict:
    """按十神与流年关系生成机械批注（只补 years / pillars，不碰 summary / advice）。"""
    notes: dict = {"pillars": {}, "years": {}}

    for p in facts.get("pillars") or []:
        pos = p.get("name")
        ss = p.get("gan_shishen")
        if pos not in PILLAR_MEANING or not ss:
            continue
        txt = f"{PILLAR_MEANING[pos]}；本柱{ss}"
        if ss in SS_TRAIT:
            txt += f"，{SS_TRAIT[ss]}"
        txt += "。"
        if p.get("nayin"):
            txt += f"纳音{p['nayin']}。"
        notes["pillars"][pos] = txt

    by_year: dict[int, dict] = {}
    for g in facts.get("dayun") or []:
        for y in g.get("years") or []:
            by_year[y.get("year")] = y
    for yr in range(year - 2, year + 3):
        item = by_year.get(yr)
        if not item:
            continue
        ss = item.get("gan_shishen") or ""
        txt = f"{item.get('ganzhi', '')} 年，流年{ss}"
        if ss in SS_TRAIT:
            txt += f"（{SS_TRAIT[ss]}）"
        rel = item.get("relations") or []
        if rel:
            txt += "；" + rel[0]
        notes["years"][str(yr)] = txt + "。"

    return {"pillars": {k: v for k, v in notes["pillars"].items() if v},
            "years": {k: v for k, v in notes["years"].items() if v}}


def merge_notes(base: dict, extra: dict) -> dict:
    """把自动批注并进人工批注：已有的一律不覆盖。"""
    out = dict(base)
    for key in ("pillars", "years"):
        merged = dict(out.get(key) or {})
        for k, v in (extra.get(key) or {}).items():
            merged.setdefault(k, v)
        if merged:
            out[key] = merged
    return out


def build_ziwei(data: dict) -> str:
    c, h = data["chart"], data["horoscope"]
    mg, sg = c["ming_gong"], c["shen_gong"]
    d0, y0 = h.get("decadal") or {}, h.get("yearly") or {}
    direction = "顺行" if c["decadal_direction"] == "forward" else "逆行（逆时针走宫，岁数按虚岁）"

    out = ['<section class="leaf" id="ziwei">', "<h2>紫微斗数</h2>",
           '<p class="sub">同一份出生信息，换一个角度切：八字看气的流转，紫微看十二宫的格局。</p>',
           '<ul class="facts-list">',
           f'<li>{term("命宫")} {mg["ganzhi"]}　{term("身宫")} {sg["palace"]}（{sg["branch"]}）　'
           f'{term("五行局")} {c["wuxing_ju"]["name"]}</li>',
           f'<li>{term("命主")} {c["ming_zhu"]}　{term("身主")} {c["shen_zhu"]}　{term("大限")}{direction}</li>',
           f'<li>{term("生年四化")}：'
           + " · ".join(f'{esc(x["star"])} {term(x["type"])}（{esc(x["palace"])}）'
                        for x in sorted(c["year_sihua"], key=lambda i: SIHUA_ORDER.get(i["type"], 9)))
           + "</li></ul>", '<div class="plain-grid">']

    dec_palace = d0.get("natal_palace")
    year_palace = y0.get("ming_on_natal_palace")
    for p in c["palaces"]:
        cls = ""
        if p["name"] == dec_palace:
            cls += " is-decadal"
        if p["name"] == year_palace:
            cls += " is-year"
        dec = p.get("decadal") or {}
        out.append(f'<div class="pcard{cls}">')
        out.append(f'<h3>{p["name"]}　{p["ganzhi"]}</h3>')
        out.append(f'<p>{palace_stars(p)}</p>')
        m = palace_minor(p)
        if m:
            out.append(f'<p class="hint">辅星：{m}</p>')
        if dec:
            out.append('<p class="hint">'
                       + zage(p["name"], f'{dec["start_age"]}–{dec["end_age"]} 岁', prefix="大限")
                       + "</p>")
        out.append("</div>")
    out.append("</div>")

    bits = []
    if dec_palace:
        bits.append(f"朱砂边框＝当前大限所在宫（{dec_palace}）")
    if year_palace:
        bits.append(f"金色角标＝{h.get('query_lunar_year')} 流年命宫落宫（{year_palace}）")
    if bits and dec_palace:
        out.append('<p class="anchor-note">' + "；".join(bits) + "。</p>")

    seq_all = decadal_list(c)
    if not d0:
        out.append(f'<p class="note">当前虚岁 {h.get("nominal_age")}，已超出本盘十二大限覆盖的 '
                   f'{seq_all[0]["decadal"]["start_age"]}–{seq_all[-1]["decadal"]["end_age"]} 岁：'
                   "页面仍按最后一步大限展示阶段，但「当前大限」与流年高亮不再适用。</p>")

    if d0:
        out.append(
            f'<p class="note">当前大限（虚岁 <span class="z-age-cur">{h["nominal_age"]}</span>）：'
            f'{d0["ganzhi"]} · 本命{d0["natal_palace"]}宫 · '
            + zage(d0["natal_palace"], f'{d0["start_age"]}–{d0["end_age"]} 岁')
            + "<br>大限四化：" + " · ".join(f'{esc(x["star"])} {term(x["type"])}（{esc(x["palace"])}）'
                                          for x in sorted(d0.get("sihua") or [],
                                                          key=lambda i: SIHUA_ORDER.get(i["type"], 9)))
            + "</p>")
    if y0:
        out.append(f'<p class="note"><span class="z-year">{h["query_lunar_year"]}</span> 流年 {y0["ganzhi"]}：'
                   f'流年命宫在 {y0["ming_branch"]}，落本命{y0["ming_on_natal_palace"]}宫。'
                   "紫微看「这一年重点落在哪个宫」，不看吉凶。</p>")
    out.append("</section>")
    return "\n".join(out)


def build_career(data: dict) -> str:
    c, h = data["chart"], data["horoscope"]
    by_name = {p["name"]: p for p in c["palaces"]}
    guan = by_name["官禄"]
    i = ZHIS.index(guan["branch"])
    opp = next(p for p in c["palaces"] if p["branch"] == ZHIS[(i + 6) % 12])
    seq, cur = stage_window(c, h)

    out = ['<section class="leaf" id="career">', "<h2>事业 · 财富</h2>",
           '<p class="sub">命宫、财帛、官禄在紫微里是一个三角，事业和钱要一起看。'
           "只用你本人的盘看「适合用什么方式做事与攒钱」，不做「能赚多少」的判断。"
           "下方四张卡是官禄宫的" + term("三方四正") + "。</p>",
           '<div class="plain-grid">',
           card("官禄宫", guan),
           card("三合 · 命宫", by_name["命宫"]),
           card("三合 · 财帛", by_name["财帛"]),
           card("对宫 · 夫妻", opp),
           "</div>"]

    guan_stars = stars_plain(guan)
    cai_stars = stars_plain(by_name["财帛"])
    fu_stars = stars_plain(by_name["福德"])
    tian_stars = stars_plain(by_name["田宅"])
    out.append(
        f'<p class="note">{guan_stars}坐在官禄，命宫是{stars_plain(by_name["命宫"])}，'        f"财帛是{cai_stars}：这一组三合决定你做事的方式与进项的结构。"
        f"财帛的对宫是福德（{fu_stars}），花起钱来会带上这一宫的性子；"
        f"田宅是{tian_stars}，家底与资产看这里。官禄的对宫是夫妻——事业与家庭本来就共用一条线。</p>")

    for p in seq:
        title, body = stage_block(p, "career", trine_branches(c, "官禄"))
        cur_attr = ' data-current="1"' if p is cur else ""
        flag = '，<span class="z-cur-flag">当前大限</span>' if p is cur else ""
        out.append(f'<div class="stage" data-palace="{p["name"]}"{cur_attr}>'
                   f"<h4>{title}{flag}</h4><p class=\"note\">{body}</p></div>")

    y = h.get("yearly") or {}
    y_palace = {q["name"]: q["natal_palace"] for q in (y.get("palaces") or [])}
    if y_palace.get("官禄") and y_palace.get("财帛"):
        out.append(f'<p class="note"><span class="z-year">{h["query_lunar_year"]}</span> 流年官禄落本命'
                   f'{esc(y_palace["官禄"])}宫、流年财帛落本命{esc(y_palace["财帛"])}宫：'
                   "这一年事业与钱的重点，就看这两宫被怎么牵动。</p>")
    out.append("</section>")
    return "\n".join(out)


def build_yinyuan(data: dict) -> str:
    c, h = data["chart"], data["horoscope"]
    by_name = {p["name"]: p for p in c["palaces"]}
    fu = by_name["夫妻"]
    i = ZHIS.index(fu["branch"])
    opp = next(p for p in c["palaces"] if p["branch"] == ZHIS[(i + 6) % 12])
    tri = [next(p for p in c["palaces"] if p["branch"] == ZHIS[(i + k) % 12]) for k in (4, 8)]
    seq, cur = stage_window(c, h)

    out = ['<section class="leaf" id="yinyuan">', "<h2>姻缘 · 夫妻宫</h2>",
           '<p class="sub">只用你本人的盘看「关系里的习惯与节奏」，不做「配不配」的判断'
           "——那需要对方的生日。下方四张卡是夫妻宫的" + term("三方四正") + "。</p>",
           '<div class="plain-grid">',
           card("夫妻宫", fu), card(f"对宫 · {opp['name']}", opp),
           card(f"三合 · {tri[0]['name']}", tri[0]), card(f"三合 · {tri[1]['name']}", tri[1]),
           "</div>"]

    minors = "、".join(s["name"] for p in [opp, tri[0], tri[1]] for s in p.get("minor_stars") or [])
    out.append(
        f'<p class="note">夫妻宫是{stars_plain(fu)}。对宫（{opp["name"]}）与两个三合宫决定了这条线的外部拉力'
        + (f"，这一组里还带着{minors}" if minors else "")
        + "。合起来看的是「关系怎么被日常牵着走」，不是「会不会成」。</p>")

    for p in seq:
        title, body = stage_block(p, "marriage", trine_branches(c, "夫妻"))
        cur_attr = ' data-current="1"' if p is cur else ""
        flag = '，<span class="z-cur-flag">当前大限</span>' if p is cur else ""
        out.append(f'<div class="stage" data-palace="{p["name"]}"{cur_attr}>'
                   f"<h4>{title}{flag}</h4><p class=\"note\">{body}</p></div>")

    y = h.get("yearly") or {}
    if y.get("ming_on_natal_palace"):
        out.append(f'<p class="note"><span class="z-year">{h["query_lunar_year"]}</span> 这一年的{term("流年")}'
                   f'命宫落本命{esc(y["ming_on_natal_palace"])}宫：今年的主线会先落在这一宫的主题上。</p>')
    out.append("</section>")
    return "\n".join(out)


def build_mingua(d: dict) -> str:
    out = ['<section class="leaf" id="mingua">', "<h2>八宅命卦</h2>",
           f'<p class="sub">按立春计年 {d["year"]}：<b>{d["number"]} {d["gua"]}卦 · {term(d["group"] + "命")}</b>。'
           "讲的是「你这个人对哪个方位更顺」，和玄空飞星看房子不是一回事。</p>",
           '<div class="plain-grid">']
    for star in ("生气", "延年", "天医", "伏位", "祸害", "六煞", "五鬼", "绝命"):
        gua = d["younian"].get(star)
        if not gua:
            continue
        out.append(f'<div class="pcard"><h3>{term(star)}　{esc(gua)}（{BRANCH_DIR.get(gua, "")}）</h3>'
                   f"<p>{STAR_LUCK[star]}</p></div>")
    out.append("</div>")
    out.append('<p class="note">四吉方宜久坐、办公、床头朝此；四凶方宜静不宜动，不必刻意「化解」。'
               "朝向本身不是决定因素，实际居住条件优先。</p>")
    out.append("</section>")
    return "\n".join(out)


def build_phases(data: dict) -> list[tuple[str, str]]:
    """盘断三段：按大限序列 + 当前大限切出 之前 / 当前 / 之后。"""
    c, h = data["chart"], data["horoscope"]
    window, _ = stage_window(c, h)
    year = h.get("query_lunar_year")
    y = h.get("yearly") or {}

    def describe(p: dict) -> str:
        s, e = p["decadal"]["start_age"], p["decadal"]["end_age"]
        minor = "、".join(q["name"] for q in p.get("minor_stars") or [])
        tail = f"，辅星见{minor}" if minor else ""
        return (f"{s}–{e} 岁行{p['name']}宫，主星{stars_plain(p)}{tail}；"
                f"这十年的主题是「{PALACE_THEME.get(p['name'], p['name'])}」。")

    if len(window) < 3:
        window = (window + window)[:3]
    past, now, fut = window[0], window[1], window[2]
    return [
        (f"一、往年脉络（{year} 年之前）", describe(past)),
        (f"二、本年重心（{year}{' ' + y.get('ganzhi', '') if y else ''}）",
         describe(now) + (f" 今年流年命宫落本命{y['ming_on_natal_palace']}宫。"
                          if y.get("ming_on_natal_palace") else "")),
        (f"三、后续走势（{year} 年之后）", describe(fut)),
    ]


CSS = r"""
<style>
/* 附录两段：只调对齐与视觉锚点，不新增动效 */
#mingua .plain-grid { grid-template-columns: repeat(4, minmax(0, 1fr)); }
@media (max-width: 720px) { #mingua .plain-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
#ziwei .pcard { position: relative; }
#ziwei .pcard.is-decadal { border-color: var(--cinnabar); box-shadow: inset 0 0 0 1px var(--cinnabar); }
#ziwei .pcard.is-year::after {
  content: ""; position: absolute; top: 0; right: 0; width: 0; height: 0;
  border-top: 13px solid var(--gold); border-left: 13px solid transparent;
}
#ziwei .anchor-note { color: var(--ink-soft); font-size: 13px; margin: 8px 0 0; }

/* 阶段小标题 */
.stage { margin-top: 14px; }
.stage h4 {
  font-family: var(--font-brush); font-weight: 400; font-size: 16px;
  color: var(--ink-soft); margin: 0 0 2px;
}
.stage .note { margin-top: 2px; }

/* 盘断三段式 */
#overall .ov-sec { margin-top: 14px; }
#overall .ov-sec h4 {
  font-family: var(--font-brush); font-weight: 400; font-size: 18px;
  color: var(--cinnabar); margin: 0 0 2px;
}
#overall .ov-sec .note { margin-top: 2px; }

/* 年份陈旧提示 */
p.stale-note {
  font-size: 13px; color: var(--cinnabar); border-left: 2px solid var(--cinnabar);
  padding-left: 8px; margin: 0 0 8px;
}

/* 祥云纹底纹：内联矢量 SVG 无缝瓦片，无外部请求、无滤镜缓冲、明暗双主题自适应 */
body {
  --cloud-svg-light: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='160' height='96' viewBox='0 0 160 96'%3E%3Cg fill='none' stroke='%239a7431' stroke-width='1.15' stroke-linecap='round' opacity='0.14'%3E%3Cpath d='M10 34 H38 C46 34 51 28 50 21 C49 14 42 10 35 12 C29 14 26 20 29 25 C31 29 36 30 39 27 C42 24 41 20 38 19'/%3E%3Cpath d='M48 27 C55 24 63 26 67 32 C70 36 75 38 82 38 H108'/%3E%3Cpath d='M90 82 H118 C126 82 131 76 130 69 C129 62 122 58 115 60 C109 62 106 68 109 73 C111 77 116 78 119 75 C122 72 121 68 118 67'/%3E%3Cpath d='M128 75 C135 72 143 74 147 80 C150 84 155 86 160 86 M0 86 H14'/%3E%3C/g%3E%3C/svg%3E");
  --cloud-svg-dark: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='160' height='96' viewBox='0 0 160 96'%3E%3Cg fill='none' stroke='%23d2a856' stroke-width='1.15' stroke-linecap='round' opacity='0.11'%3E%3Cpath d='M10 34 H38 C46 34 51 28 50 21 C49 14 42 10 35 12 C29 14 26 20 29 25 C31 29 36 30 39 27 C42 24 41 20 38 19'/%3E%3Cpath d='M48 27 C55 24 63 26 67 32 C70 36 75 38 82 38 H108'/%3E%3Cpath d='M90 82 H118 C126 82 131 76 130 69 C129 62 122 58 115 60 C109 62 106 68 109 73 C111 77 116 78 119 75 C122 72 121 68 118 67'/%3E%3Cpath d='M128 75 C135 72 143 74 147 80 C150 84 155 86 160 86 M0 86 H14'/%3E%3C/g%3E%3C/svg%3E");
  --cloud-tex: var(--cloud-svg-light);
  --glow-gold: rgba(154, 116, 49, 0.12);
  --glow-cinnabar: rgba(176, 58, 46, 0.07);
  background-color: var(--paper);
  background-image:
    var(--cloud-tex),
    radial-gradient(ellipse at 20% 0%, var(--glow-gold), transparent 60%),
    radial-gradient(ellipse at 100% 100%, var(--glow-cinnabar), transparent 55%);
  background-size: 160px 96px, auto, auto;
  background-position: 0 0, 0 0, 0 0;
  background-repeat: repeat, no-repeat, no-repeat;
}
@supports (color: color-mix(in srgb, red 10%, transparent)) {
  body {
    --glow-gold: color-mix(in srgb, var(--gold) 12%, transparent);
    --glow-cinnabar: color-mix(in srgb, var(--cinnabar) 7%, transparent);
  }
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) body {
    --cloud-tex: var(--cloud-svg-dark);
    --glow-gold: rgba(210, 168, 86, 0.13);
    --glow-cinnabar: rgba(217, 96, 79, 0.08);
  }
}
:root[data-theme="dark"] body {
  --cloud-tex: var(--cloud-svg-dark);
  --glow-gold: rgba(210, 168, 86, 0.13);
  --glow-cinnabar: rgba(217, 96, 79, 0.08);
}

/* 专题页签：默认单面板 */
.topic-bar {
  display: flex; flex-wrap: wrap; gap: 8px; align-items: center;
  margin: 0 0 16px; padding: 9px 11px;
  border: 1px solid var(--rule); border-radius: 5px;
  background: var(--paper-2);
}
.topic-bar .chip {
  font-size: 14.5px; color: var(--ink);
  padding: 5px 15px; border-color: var(--rule); background: var(--paper);
}
.topic-bar .chip:hover { border-color: var(--ink-soft); }
.topic-bar .chip[aria-pressed="true"] {
  color: var(--seal-text); background: var(--cinnabar); border-color: var(--cinnabar);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.12);
}
.topic-bar .chip:focus-visible { outline: 2px solid var(--gold); outline-offset: 2px; }
.topic-bar [data-view="all"] { margin-left: auto; border-style: dashed; }
@media (max-width: 520px) { .topic-bar [data-view="all"] { margin-left: 0; } }
.topic-panel[hidden] { display: none; }
</style>
"""


def js_block(terms: dict, phases: list) -> str:
    return (
        "\n<script>\n(function () {\n  \"use strict\";\n"
        "  var D = {};\n"
        "  try { D = JSON.parse(document.getElementById(\"chart-data\").textContent) || {}; } catch (e) { D = {}; }\n"
        "  var notes = D.notes || {};\n"
        f"  var T2 = {json.dumps(terms, ensure_ascii=False)};\n"
        "  var tip = document.getElementById(\"tip\");\n"
        "  if (!tip) return;\n"
        "  function show(key) {\n"
        "    var e = T2[key]; if (!e) return;\n"
        "    tip.querySelector(\"h4\").textContent = key;\n"
        "    tip.querySelector(\".plain-text\").textContent = e[0];\n"
        "    tip.querySelector(\".basis\").textContent = \"依据：\" + e[1];\n"
        "    tip.hidden = false;\n"
        "  }\n"
        "  var btns = document.querySelectorAll(\"[data-zterm]\");\n"
        "  Array.prototype.forEach.call(btns, function (b) {\n"
        "    b.setAttribute(\"aria-label\", \"解释：\" + b.textContent);\n"
        "    b.addEventListener(\"click\", function (ev) { ev.stopPropagation(); show(b.getAttribute(\"data-zterm\")); });\n"
        "  });\n"
        "  document.addEventListener(\"keydown\", function (e) { if (e.key === \"Escape\") tip.hidden = true; });\n"
        "  document.addEventListener(\"click\", function (ev) {\n"
        "    if (tip.hidden) return;\n"
        "    var el = ev.target;\n"
        "    if (!el || !el.closest) return;\n"
        "    if (tip.contains(el)) return;\n"
        "    if (el.closest(\".term, .qmark\")) return;\n"
        "    tip.hidden = true;\n"
        "  });\n"
        "  var PH = " + json.dumps(phases, ensure_ascii=False) + ";\n"
        "  var ov = document.getElementById(\"overall\");\n"
        "  if (ov && PH.length) {\n"
        "    var anchor = ov.querySelector(\"ul.advice\");\n"
        "    PH.forEach(function (sec) {\n"
        "      var box = document.createElement(\"div\"); box.className = \"ov-sec\";\n"
        "      var h4 = document.createElement(\"h4\"); h4.textContent = sec[0];\n"
        "      var p = document.createElement(\"p\"); p.className = \"note\"; p.textContent = sec[1];\n"
        "      box.appendChild(h4); box.appendChild(p); ov.insertBefore(box, anchor);\n"
        "    });\n"
        "  }\n"
        "  var Z = D.ziwei || null;\n"
        "  var MAP = {};\n"
        "  if (Z && Z.palaces) { MAP = Z.palaces; }\n"
        "  else {\n"
        "    Array.prototype.forEach.call(document.querySelectorAll(\".z-age[data-palace]\"), function (sp) {\n"
        "      var m = /(\\d+)\\s*[\\u2013-]\\s*(\\d+)/.exec(sp.textContent || \"\");\n"
        "      if (m) MAP[sp.getAttribute(\"data-palace\")] = [Number(m[1]), Number(m[2])];\n"
        "    });\n"
        "  }\n"
        "  function fmtAge(palace, fmt, prefix) {\n"
        "    var r = MAP[palace]; if (!r) return null;\n"
        "    var s = (fmt === \"from\") ? (r[0] + \" 岁以后\") : (r[0] + \"\\u2013\" + r[1] + \" 岁\");\n"
        "    return (prefix ? prefix + \" \" : \"\") + s;\n"
        "  }\n"
        "  Array.prototype.forEach.call(document.querySelectorAll(\".z-age[data-palace]\"), function (sp) {\n"
        "    var txt = fmtAge(sp.getAttribute(\"data-palace\"), sp.getAttribute(\"data-fmt\") || \"range\",\n"
        "                     sp.getAttribute(\"data-prefix\") || \"\");\n"
        "    if (txt) sp.textContent = txt;\n"
        "  });\n"
        "  if (Z && Z.current_age) {\n"
        "    Array.prototype.forEach.call(document.querySelectorAll(\".z-age-cur\"), function (n) {\n"
        "      n.textContent = String(Z.current_age);\n"
        "    });\n"
        "  }\n"
        "  if (Z && Z.query_lunar_year) {\n"
        "    Array.prototype.forEach.call(document.querySelectorAll(\".z-year\"), function (n) {\n"
        "      n.textContent = String(Z.query_lunar_year);\n"
        "    });\n"
        "  }\n"
        "  var TABS = document.querySelectorAll(\".topic-bar [data-view]\");\n"
        "  var PANELS = document.querySelectorAll(\".topic-panel[data-panel]\");\n"
        "  function switchView(view) {\n"
        "    Array.prototype.forEach.call(TABS, function (b) {\n"
        "      b.setAttribute(\"aria-pressed\", b.getAttribute(\"data-view\") === view ? \"true\" : \"false\");\n"
        "    });\n"
        "    Array.prototype.forEach.call(PANELS, function (p) {\n"
        "      p.hidden = !(view === \"all\" || p.getAttribute(\"data-panel\") === view);\n"
        "    });\n"
        "  }\n"
        "  Array.prototype.forEach.call(TABS, function (b) {\n"
        "    b.addEventListener(\"click\", function (ev) {\n"
        "      if (ev && ev.stopPropagation) ev.stopPropagation();\n"
        "      switchView(b.getAttribute(\"data-view\"));\n"
        "    });\n"
        "  });\n"
        "  switchView(\"ziwei\");\n"
        "  var genYear = Number(D.today_year) || 0;\n"
        "  var nowYear = new Date().getFullYear();\n"
        "  if (genYear && nowYear !== genYear) {\n"
        "    var warn = document.createElement(\"p\"); warn.className = \"stale-note\";\n"
        "    warn.textContent = \"本页按 \" + genYear + \" 年生成，当前已是 \" + nowYear +\n"
        "      \" 年——大运、紫微大限与流年落宫都是 \" + genYear + \" 年的口径，建议重新生成后再看。\";\n"
        "    var foot = document.querySelector(\"footer\");\n"
        "    if (foot) foot.insertBefore(warn, foot.firstChild);\n"
        "  }\n"
        "})();\n</script>\n"
    )


def inject_payload(page: str, payload: dict) -> str:
    m = re.search(r'(<script id="chart-data" type="application/json">)(.*?)(</script>)', page, re.S)
    if not m:
        raise SystemExit("底页里找不到 chart-data")
    data = json.loads(m.group(2))
    data["ziwei"] = payload
    return page[:m.start(2)] + json.dumps(data, ensure_ascii=False) + page[m.end(2):]


def assert_ages(page: str, payload: dict) -> None:
    bad = []
    for m in re.finditer(r'<span class="z-age" data-palace="([^"]+)"([^>]*)>(.*?)</span>', page, re.S):
        palace, attrs, text = m.group(1), m.group(2), m.group(3)
        r = payload["palaces"].get(palace)
        if not r:
            bad.append((palace, text, "未知宫位"))
            continue
        want = f"{r[0]} 岁以后" if 'data-fmt="from"' in attrs else f"{r[0]}–{r[1]} 岁"
        if 'data-prefix="大限"' in attrs:
            want = "大限 " + want
        if text != want:
            bad.append((palace, text, want))
    if bad:
        raise SystemExit("岁数与数据不一致：" + "; ".join(f"{p}:{g}/{w}" for p, g, w in bad))


def workdir_for(out: Path):
    """在输出目录旁开一个工作目录；清理失败不报错（受限环境常见）。"""
    from contextlib import contextmanager

    @contextmanager
    def _cm():
        d = out.parent / f"_compose_{out.stem}"
        d.mkdir(parents=True, exist_ok=True)
        try:
            yield d
        finally:
            try:
                import shutil
                shutil.rmtree(d, ignore_errors=True)
            except Exception:
                pass

    return _cm()


def write_brief(path: Path, facts: dict, ziwei: dict, year: int) -> None:
    """写一份交接清单：明确哪些内容工具不代写、必须模型补。"""
    pillars = " ".join(p.get("ganzhi", "") for p in facts.get("pillars") or [])
    h = ziwei.get("horoscope") or {}
    d0, y0 = h.get("decadal") or {}, h.get("yearly") or {}
    five = []
    for g in facts.get("dayun") or []:
        for y in g.get("years") or []:
            if year - 2 <= (y.get("year") or 0) <= year + 2:
                five.append(f"{y['year']} {y.get('ganzhi', '')}")
    five.sort()

    lines = [
        "# 待补解读清单（工具不代写）",
        "",
        "本页的**事实层**已由脚本生成。下列内容必须由模型或人补写，"
        "工具只提供原料，不代写判断。",
        "",
        "## 一、必须补写的字段",
        "",
        "| 字段 | 位置 | 要求 |",
        "|---|---|---|",
        "| `plain` | 一眼看懂 | 一句话结论，纯白话，≤2 句，点出最具体的一个落点 |",
        "| `summary` | 盘断总述 | 先说结论再说依据，不堆术语 |",
        "| `advice` | 能做的事 | 2–4 条，带时间、动作与「做到什么算做到了」 |",
        "| `years[YYYY]` | 流年批注 | 时间锚 + 场景锚 + 可观察信号 + 触发条件 |",
        "| `pillars[年/月/日/时]` | 各柱批注 | 说明这一柱在讲什么，不写换张盘也成立的话 |",
        "",
        "## 二、事实速览（可引用，勿改写）",
        "",
        f"- 四柱：{pillars or '（三柱）'}",
        f"- 当前大限：{d0.get('ganzhi', '—')} · 本命{d0.get('natal_palace', '—')}宫 · "
        f"{d0.get('start_age', '—')}–{d0.get('end_age', '—')} 岁",
        f"- 流年：{h.get('query_lunar_year', year)} {y0.get('ganzhi', '')}，"
        f"流年命宫落本命{y0.get('ming_on_natal_palace', '—')}宫",
        f"- 近五年：{' / '.join(five) if five else '—'}",
        "",
        "## 三、填好后怎么用",
        "",
        "把内容写进一个 JSON（只填上表字段），再重新生成：",
        "",
        "```bash",
        'python tools/compose_page.py --birth "YYYY-MM-DD HH:MM" --gender 男 \\',
        "  --notes reading.json --out chart.html",
        "```",
        "",
        "`--notes` 与 `--auto-notes` 同用时，人工内容优先，自动的只补空缺。",
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="把一张命盘组合成单页 HTML")
    ap.add_argument("--birth", required=True, help="出生钟表时间 'YYYY-MM-DD HH:MM'，或只给日期排三柱")
    ap.add_argument("--gender", required=True, help="男 / 女")
    ap.add_argument("--longitude", type=float, default=None, help="出生地经度（东经为正），给出则按真太阳时排时柱")
    ap.add_argument("--year", type=int, default=None, help="要看哪一年，默认取系统当前年")
    ap.add_argument("--notes", default=None, help="人工解读 JSON（plain/summary/advice/...），可选")
    ap.add_argument("--auto-notes", action="store_true",
                    help="自动生成 pillars 与近五年 years 的机械批注（不生成 summary/advice）")
    ap.add_argument("--vendor", default=None, help="含 lunar_python 的目录，可选")
    ap.add_argument("--out", required=True, help="输出 HTML 路径")
    ap.add_argument("--brief", action="store_true",
                    help="同时输出 <out>.brief.md：列出必须由模型补写的解读项")
    a = ap.parse_args(argv)

    year = a.year or _dt.date.today().year
    out_path = Path(a.out).resolve()

    if " " not in a.birth.strip():
        raise SystemExit(
            "紫微排盘需要出生时刻（HH:MM）。只有日期时，这条页面无法排紫微盘；"
            "请补上时辰，或改用 scripts/fengshui/bazi.py 单独出三柱页面。")

    with workdir_for(out_path) as work:
        notes_path = a.notes
        facts = None
        if a.auto_notes or a.brief:
            fact_args = [str(SCRIPTS / "fengshui/bazi.py"), "--birth", a.birth,
                         "--gender", a.gender, "--json"]
            if a.longitude is not None:
                fact_args += ["--longitude", str(a.longitude)]
            facts = json.loads(run_script(fact_args, a.vendor))
        if a.auto_notes:
            auto = auto_notes(facts, year)
            base_notes = {}
            if a.notes:
                base_notes = json.loads(Path(a.notes).read_text(encoding="utf-8"))
            merged = merge_notes(base_notes, auto)
            notes_path = str(work / "notes.json")
            Path(notes_path).write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")

        base = work / "base.html"
        args = [str(SCRIPTS / "fengshui/bazi.py"), "--birth", a.birth, "--gender", a.gender, "--year", str(year)]
        if a.longitude is not None:
            args += ["--longitude", str(a.longitude)]
        if notes_path:
            args += ["--notes", notes_path]
        args += ["--html", str(base)]
        run_script(args, a.vendor)
        page = base.read_text(encoding="utf-8")

        ziwei = load_ziwei(a.birth, a.gender, year, a.vendor, work)
        birth_date = a.birth.split()[0]
        mingua = load_mingua(birth_date, a.gender, a.vendor)

        views = [("ziwei", "紫微十二宫", build_ziwei(ziwei)),
                 ("career", "事业 · 财富", build_career(ziwei)),
                 ("yinyuan", "姻缘 · 夫妻宫", build_yinyuan(ziwei)),
                 ("mingua", "八宅命卦", build_mingua(mingua))]
        bar = ('<div class="topic-bar" role="group" aria-label="切换推演视角">'
               + "".join(f'<button class="chip" type="button" data-view="{v}" aria-controls="panel-{v}" '
                         f'aria-pressed="{"true" if v == "ziwei" else "false"}">{esc(l)}</button>'
                         for v, l, _ in views)
               + '<button class="chip" type="button" data-view="all" aria-controls="sub-views" '
                 'aria-pressed="false">全部展开</button></div>')
        panels = "".join(f'<div class="topic-panel" id="panel-{v}" data-panel="{v}"'
                         + ("" if v == "ziwei" else " hidden") + ">\n" + body + "\n</div>\n"
                         for v, _, body in views)
        block = '<section id="sub-views" aria-label="专题与命卦">\n' + bar + "\n" + panels + "</section>\n\n"
        page = page.replace('<details class="glossary"', block + '<details class="glossary"', 1)

        phases = build_phases(ziwei)
        page = page.replace("</head>", CSS + "</head>", 1)
        page = page.replace("</body>", js_block(ZTERMS, phases) + "</body>", 1)

        dec0 = ziwei["horoscope"].get("decadal") or {}
        payload = {
            "palaces": {p["name"]: [p["decadal"]["start_age"], p["decadal"]["end_age"]]
                        for p in ziwei["chart"]["palaces"]},
            "current_age": ziwei["horoscope"]["nominal_age"],
            "current_decadal_palace": dec0.get("natal_palace"),
            "current_decadal_gz": dec0.get("ganzhi"),
            "query_lunar_year": ziwei["horoscope"]["query_lunar_year"],
            "year_palace": (ziwei["horoscope"].get("yearly") or {}).get("ming_on_natal_palace"),
        }
        page = inject_payload(page, payload)
        assert_ages(page, payload)

        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(page, encoding="utf-8")
        print(f"已生成：{out_path}  ({out_path.stat().st_size / 1024:.0f} KB)")
        if a.brief and facts:
            brief = out_path.with_name(out_path.stem + ".brief.md")
            write_brief(brief, facts, ziwei, year)
            print(f"待补清单：{brief}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
