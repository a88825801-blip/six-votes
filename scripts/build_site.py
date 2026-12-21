#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""여섯 표 — 정적 사이트 생성기 (SSG / 프리렌더).

GenRank.com API v2로 받아 둔 data/ 를 읽어, JavaScript 없이도 모든 표·순위·링크가
첫 HTML에 들어 있는 정적 페이지를 만든다.

  index.html                     이번 주 개표 리포트 (요약 통계·대표 카테고리 표·질문 개표·합의/분화·AI 6곳 매트릭스·카테고리 127개 목록)
  c/<key>/index.html             카테고리 127개 — 순위표·AI별 1위·AI별 언급 매트릭스·질문·8주 흐름·인용 출처
  e/<slug>/index.html            브랜드 1,226개 — 카테고리별 순위·합의·AI별 언급
  q/<slug>/index.html            질문 1,131개 — 질문 단위 개표(대표 20개)·카테고리 순위·GenRank 질문 링크
  unanimous/, changed/           목록 페이지
  404.html, sitemap.xml, robots.txt, og/*.png (페이지별 공유 그림), six-votes-2026-53.ics
  data/search.json               검색 색인 (JS 검색용)

실행: python3 scripts/build_site.py [--no-og] [--force-og]
"""
import os, sys, json, re, html, math, hashlib, argparse, datetime
import collections
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
SITE = "https://a88825801-blip.github.io/six-votes"
GR = "https://www.genrank.com"
GR_KO = GR + "/ko-kr"
GR_API_DOC = GR + "/api/v2/docs.md"
GR_API_KEY = GR + "/api-key"

FONT_SANS = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf"
FONT_SERIF = "/usr/share/fonts/pickle-hwp/NotoSerifCJKkr-Regular.ttf"

# ---------- 불러오기 ----------
IX = json.load(open(os.path.join(DATA, "index.json")))
CATS = IX["categories"]
BY_KEY = {c["key"]: c for c in CATS}
SURF = IX["surfaces"]
SURF_IDS = [s["id"] for s in SURF]
EDITION = IX["edition"]
WEEK = IX["week"]
GENERATED = IX["generated"]
WEEK_TXT = WEEK.replace("-", ".")
GEN_TXT = GENERATED.replace("-", ".")

DET = {}
for fn in sorted(os.listdir(os.path.join(DATA, "c"))):
    if fn.endswith(".json"):
        d = json.load(open(os.path.join(DATA, "c", fn)))
        DET[d["key"]] = d
QMAP = {}
for fn in sorted(os.listdir(os.path.join(DATA, "q"))):
    if fn.endswith(".json"):
        d = json.load(open(os.path.join(DATA, "q", fn)))
        QMAP[d["key"]] = d
FEATURED = json.load(open(os.path.join(DATA, "featured.json")))["questions"]
QR = {}
for fn in sorted(os.listdir(os.path.join(DATA, "qr"))):
    if fn.endswith(".json"):
        d = json.load(open(os.path.join(DATA, "qr", fn)))
        QR[d["slug"]] = d
QR_BY_CAT = {q["category"]: q for q in QR.values()}
BRANDS = IX["brands"]
BRAND_BY_SLUG = {b["slug"]: b for b in BRANDS}
BRAND_CATS = {b["slug"]: list(b.get("cats", [])) for b in BRANDS}
Q_INDEX = {}
Q_CAT = {}
for key, qf in QMAP.items():
    for qq in qf["questions"]:
        Q_INDEX[qq["slug"]] = qq
        Q_CAT[qq["slug"]] = key

WINDOW = DET[CATS[0]["key"]]["window"]
WIN_FROM, WIN_TO = WINDOW.get("from_week", "2026-11-29"), WINDOW.get("to_week", WEEK)

# 표면 가중치
WEIGHT = {}
for d in DET.values():
    for i, s in enumerate(d.get("surfaces", [])):
        WEIGHT[s["id"]] = s.get("weight")
    break

GROUP_ORDER = ["음식·외식", "가전·전자", "뷰티·패션", "홈·리빙", "육아·반려", "건강·운동", "차량",
               "생활 서비스", "여행·장소", "문화·콘텐츠", "앱·소프트웨어", "기타"]
GROUPS = collections.OrderedDict()
for g in GROUP_ORDER:
    GROUPS[g] = [c for c in CATS if c["group"] == g]
for c in CATS:
    if c["group"] not in GROUPS:
        GROUPS[c["group"]] = []
        GROUPS[c["group"]].append(c)

SURF_SHORT = {s["id"]: s["short"] for s in SURF}


# ---------- 유틸 ----------
def esc(s):
    return html.escape("" if s is None else str(s), quote=True)


def q(seg):
    return urllib.parse.quote(str(seg), safe="")


def fmt_score(n):
    return "–" if n is None else f"{float(n):.1f}"


def fmt_date(iso):
    return (iso or "").replace("-", ".")


def gr_cat_url(key):
    return f"{GR}/ko-kr/c/{q(key)}"


def gr_ent_url(slug):
    return f"{GR}/ko-kr/e/{q(slug)}"


def gr_q_url(slug):
    return f"{GR}/ko-kr/q/{q(slug)}"


def href_cat(root, key):
    return f"{root}c/{q(key)}/"


def href_brand(root, slug):
    return f"{root}e/{q(slug)}/"


def href_q(root, slug):
    return f"{root}q/{q(slug)}/"


def ext_link(url, text, cls="extlink"):
    return f'<a class="{cls}" href="{esc(url)}" target="_blank" rel="noopener">{esc(text)}</a>'


def grade(cons, denom):
    if not denom:
        return ("–", "")
    if cons == denom and denom >= 5:
        return ("만장일치", "uni")
    r = cons / denom
    if r >= 0.8:
        return ("거의 합의", "")
    if r >= 0.6:
        return ("다수 추천", "")
    if r >= 0.4:
        return ("엇갈림", "warn")
    return ("소수 추천", "warn")


def tally(cons, denom, cls=""):
    n = int(denom or 0)
    cells = "".join('<i class="on"></i>' if i < cons else "<i></i>" for i in range(n))
    uni = " uni" if (denom and cons == denom and denom >= 5) else ""
    cl = f"tally {cls}{uni}".strip()
    return f'<span class="{cl}" role="img" aria-label="6곳 중 {cons}곳 언급">{cells}</span>'


def grade_span(cons, denom):
    label, cls = grade(cons, denom)
    return f'<span class="grade {cls}">{esc(label)}</span>'


def delta_html(delta):
    if delta is None:
        return '<span class="dl same">–</span>'
    if delta > 0:
        return f'<span class="dl up">▲{delta}</span>'
    if delta < 0:
        return f'<span class="dl down">▼{-delta}</span>'
    return '<span class="dl same">–</span>'


def delta_plain(delta):
    if delta is None:
        return "–"
    if delta > 0:
        return f"▲{delta}"
    if delta < 0:
        return f"▼{-delta}"
    return "–"


def verdict_for(d):
    top = d["rankings"][0]
    m1 = next((m for m in d["matrix"] if m.get("rank") == 1), d["matrix"][0])
    c, den = m1.get("consensus", 0), m1.get("denom", 0)
    distinct = len({x["slug"] for x in d.get("aiLeaders", []) if x.get("slug")})
    delta = top.get("delta")
    if den and c / den <= 0.7:
        return ("한 주 더", f"{den}곳 중 {c}곳만 이 브랜드를 언급했습니다. 표가 덜 모였습니다.")
    if distinct >= 4:
        return ("기준을 정하세요", f"1위 브랜드는 합의지만 6곳 중 {distinct}곳이 서로 다른 브랜드를 1위로 꼽았습니다. 내 기준을 먼저 세우세요.")
    if delta is not None and delta <= -2:
        return ("기다려 보기", f"지난주보다 {-delta}계단 내려갔습니다. 다음 주 표심을 보세요.")
    if den and c == den and (delta is None or delta >= 0):
        return ("사도 좋다", "6곳 모두가 같은 이름을 불렀고 순위도 흔들리지 않았습니다.")
    return ("무난한 선택", f"6곳 중 {c}곳이 이 브랜드를 언급했습니다.")


# 카테고리 파생 지표
CM = {}
for key, c in BY_KEY.items():
    d = DET[key]
    m1 = next((m for m in d["matrix"] if m.get("rank") == 1), d["matrix"][0])
    m2 = next((m for m in d["matrix"] if m.get("rank") == 2), None)
    top = d["rankings"][0]
    leaders = [x["slug"] for x in d["aiLeaders"] if x.get("slug")]
    cnt = collections.Counter(leaders)
    distinct = len(cnt)
    top_votes = cnt.get(top["slug"], 0)
    CM[key] = {
        "top": top, "m1": m1, "m2": m2, "distinct": distinct, "topVotes": top_votes,
        "verdict": verdict_for(d),
    }

# 질문 개표 파생
QRS = {}
for slug, r in QR.items():
    rows = r["fourWeek"]["rows"]
    top = rows[0] if rows else None
    ps = r["pickSummary"]
    QRS[slug] = {
        "distinct": ps.get("distinct", 0),
        "answered": ps.get("answered", 0),
        "topName": ps.get("topName"),
        "topCount": ps.get("topCount", 0),
        "fourTop": top,
    }


# ---------- CSS/OG ----------
def minify_css(css):
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    css = re.sub(r"\s+", " ", css)
    css = re.sub(r"\s*([{};:,>])\s*", r"\1", css)
    return css.strip()


CSS_MIN = minify_css(open(os.path.join(ROOT, "style.css")).read())

_OG_FORCE = False
_OG_SKIP = False
_font_cache = {}


def _font(path, size):
    key = (path, size)
    if key not in _font_cache:
        from PIL import ImageFont
        _font_cache[key] = ImageFont.truetype(path, size)
    return _font_cache[key]


def wrap_lines(draw, text, font, maxw, max_lines=2):
    lines, cur = [], ""
    for ch in text:
        if ch == "\n":
            if cur:
                lines.append(cur)
            cur = ""
            continue
        if draw.textlength(cur + ch, font=font) <= maxw:
            cur += ch
        else:
            lines.append(cur)
            cur = ch
            if len(lines) >= max_lines:
                break
    else:
        if cur:
            lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
    # 넘치면 마지막 줄에 말줄임
    if lines and draw.textlength(lines[-1], font=font) > maxw:
        while lines[-1] and draw.textlength(lines[-1] + "…", font=font) > maxw:
            lines[-1] = lines[-1][:-1]
        lines[-1] += "…"
    return lines


def make_og(filename, kicker, title, sub, foot, badge=None, tally_n=None, tally_d=6):
    if _OG_SKIP:
        return
    ogdir = os.path.join(ROOT, "og")
    os.makedirs(ogdir, exist_ok=True)
    path = os.path.join(ogdir, filename)
    if os.path.exists(path) and not _OG_FORCE:
        return
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (1200, 630), "#F2EEE3")
    d = ImageDraw.Draw(im)
    d.text((64, 44), kicker, font=_font(FONT_SANS, 24), fill="#B4382A")
    right = "여섯 표 · SIX VOTES"
    rw = d.textlength(right, font=_font(FONT_SANS, 20))
    d.text((1136 - rw, 48), right, font=_font(FONT_SANS, 20), fill="#575C63")
    d.line((64, 96, 1136, 96), fill="#14171A", width=3)

    n = len(title)
    size = 88 if n <= 10 else 74 if n <= 16 else 60 if n <= 26 else 50 if n <= 40 else 42
    f = _font(FONT_SERIF, size)
    lines = wrap_lines(d, title, f, 1064, max_lines=2)
    y = 132
    for ln in lines:
        d.text((64, y), ln, font=f, fill="#14171A")
        y += int(size * 1.2)

    y = max(y + 8, 348)
    fsub = _font(FONT_SANS, 30)
    for ln in wrap_lines(d, sub, fsub, 1064, max_lines=2):
        d.text((64, y), ln, font=fsub, fill="#14171A")
        y += 40

    if tally_n is not None:
        base = 446
        for i in range(tally_d or 6):
            x = 64 + i * 34
            fill = "#B4382A" if i < tally_n else "#F2EEE3"
            d.rectangle((x, base, x + 22, base + 22), fill=fill, outline="#14171A", width=2)
        if badge:
            d.text((64 + (tally_d or 6) * 34 + 12, base - 6), badge, font=_font(FONT_SERIF, 34), fill="#B4382A")
    elif badge:
        d.text((64, 440), badge, font=_font(FONT_SERIF, 36), fill="#B4382A")

    d.line((64, 524, 1136, 524), fill="#B9B19E", width=1)
    foot_text = f"{foot} · GenRank.com · {EDITION} · {WEEK_TXT}"
    d.text((64, 548), wrap_lines(d, foot_text, _font(FONT_SANS, 21), 1064, 1)[0], font=_font(FONT_SANS, 21), fill="#575C63")
    im.convert("P", palette=Image.ADAPTIVE, colors=16).save(path, "PNG", optimize=True)


def og_name_for_cat(key):
    return f"c-{key}.png"


def og_name_for_brand(slug):
    return f"e-{hashlib.sha1(slug.encode('utf-8')).hexdigest()[:12]}.png"


def og_name_for_question(slug):
    return f"q-{slug}.png"


# ---------- 셸 ----------
FAVICON = ("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E"
           "%3Crect width='64' height='64' fill='%2314171A'/%3E"
           "%3Cg fill='%23F2EEE3'%3E%3Crect x='11' y='18' width='5' height='28'/%3E"
           "%3Crect x='20' y='22' width='5' height='24'/%3E%3Crect x='29' y='16' width='5' height='30'/%3E"
           "%3Crect x='38' y='24' width='5' height='22'/%3E%3Crect x='47' y='20' width='5' height='26'/%3E%3C/g%3E"
           "%3Crect x='47' y='20' width='5' height='10' fill='%23B4382A'/%3E%3C/svg%3E")


def header_html(root):
    total_q = sum(len(v["questions"]) for v in QMAP.values())
    return f'''<header class="site-head">
  <div class="issuebar"><div class="wrap">
    <span>제 {EDITION} 호 · {WEEK_TXT} 측정 · 발행 {GEN_TXT}</span>
    <span>데이터 <a href="{GR_KO}" target="_blank" rel="noopener">GenRank.com</a> API v2 · {len(CATS)}개 카테고리 · {len(BRANDS):,}개 브랜드 · {total_q:,}개 질문</span>
  </div></div>
  <div class="wrap">
    <div class="mast">
      <a class="brand" href="{root}" aria-label="여섯 표 홈">
        <span class="tally-mark" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i><i></i></span>
        <span class="brand-name">여섯 표</span><span class="brand-sub">SIX VOTES</span>
      </a>
      <nav class="mainnav" aria-label="주요 메뉴">
        <a href="{root}#brief">이번 주</a>
        <a href="{root}#rules">결정 규칙</a>
        <a href="{root}#questions">질문 개표</a>
        <a href="{root}#panel">AI 6곳</a>
        <a href="{root}#directory">카테고리 127</a>
        <a href="{root}unanimous/">만장일치</a>
        <a href="{root}changed/">바뀐 곳</a>
        <a class="ext" href="{GR_KO}" target="_blank" rel="noopener">GenRank.com ↗</a>
      </nav>
    </div>
    <form class="searchrow" id="search" role="search" action="{root}#directory" autocomplete="off">
      <span class="tag">찾기</span>
      <label class="sr" for="q">카테고리·브랜드 검색</label>
      <input id="q" name="q" type="search" enterkeyhint="search" placeholder="카테고리·브랜드 검색 — 예: 커피, 스타벅스, TV">
      <ul id="res" class="results" role="listbox" aria-label="검색 결과" hidden></ul>
    </form>
    <noscript><p class="noscript-note">JavaScript 없이도 이 페이지의 모든 표·순위·링크를 그대로 읽을 수 있습니다. 검색과 개표함만 JavaScript를 씁니다.</p></noscript>
  </div>
</header>'''


def footer_html(root):
    total_q = sum(len(v["questions"]) for v in QMAP.values())
    return f'''</main>
<footer class="site-foot">
  <div class="wrap">
    <div class="footgrid">
      <div>
        <b>여섯 표 — AI 6곳의 추천을 세다</b><br>
        출처: GenRank.com — AI가 추천하는 브랜드 순위 · {EDITION} 에디션 · {WEEK_TXT} 측정 · 4주 창 {fmt_date(WIN_FROM)} ~ {fmt_date(WIN_TO)}<br>
        화면의 모든 숫자·순위·질문·인용은 GenRank.com API v2 응답({len(CATS)}개 카테고리 · {len(BRANDS):,}개 브랜드 · {total_q:,}개 질문)에서 나옵니다. 이 페이지는 GenRank.com과 별개의 독립 도구이며, 순위는 품질·판매 순위가 아니라 AI 답변에서 얼마나 자주·앞서 언급됐는지를 보여 줍니다.<br>
        만든 이 이규영 · <a href="https://github.com/a88825801-blip/six-votes" target="_blank" rel="noopener">소스 코드(GitHub)</a> · MIT License
      </div>
      <div class="flinks">
        <b>GenRank.com 바로가기</b>
        <a href="{GR_KO}" target="_blank" rel="noopener">GenRank.com 한국어 홈 ↗</a>
        <a href="{GR_API_DOC}" target="_blank" rel="noopener">GenRank.com API v2 문서 ↗</a>
        <a href="{GR_API_KEY}" target="_blank" rel="noopener">GenRank.com API 키 안내 ↗</a>
      </div>
      <div class="flinks">
        <b>여섯 표</b>
        <a href="{root}">이번 주 개표 리포트</a>
        <a href="{root}#directory">카테고리 127개 목록</a>
        <a href="{root}unanimous/">만장일치 카테고리</a>
        <a href="{root}changed/">이번 주 바뀐 곳</a>
      </div>
    </div>
    <div id="js-status" class="js-status" role="status" aria-live="polite">정적 스냅샷: {EDITION} 에디션 · {WEEK_TXT} 측정 · JavaScript 없이도 모든 표를 읽을 수 있습니다.</div>
  </div>
</footer>
<div id="toast" class="toast" role="status" aria-live="polite"></div>
<script src="{root}app.js" defer></script>
</body>
</html>'''


CRITICAL_CSS = (
    ':root{--paper:#F2EEE3;--paper-2:#FAF7EE;--ink:#14171A;--muted:#575C63;--rule:#B9B19E;--red:#B4382A;'
    '--serif:"Noto Serif KR","Nanum Myeongjo",Georgia,serif;--sans:"Pretendard","Apple SD Gothic Neo","Noto Sans KR",sans-serif;'
    '--mono:ui-monospace,Menlo,monospace}'
    '*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font-family:var(--sans);line-height:1.6;word-break:keep-all;overflow-wrap:anywhere}'
    'a{color:inherit;text-decoration:none}.wrap{max-width:1080px;margin:0 auto;padding:0 clamp(16px,3.4vw,36px)}'
    '.tw{overflow-x:auto}table.ledger,table.matrix{width:100%;border-collapse:collapse}'
    '.tally{display:inline-flex;gap:3px;vertical-align:middle}.tally i{display:inline-block;width:10px;height:10px;border:1.5px solid var(--ink)}'
    '.tally i.on{background:var(--ink)}.grade{border:1px solid var(--ink);font-size:10.5px;padding:1px 5px;display:inline-block}'
    '.ailead,.pickgrid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));border-top:1px solid var(--ink);border-left:1px solid var(--rule)}'
    '.ailead .cell,.pickgrid .cell{padding:12px 13px;border-right:1px solid var(--rule);border-bottom:1px solid var(--rule);background:var(--paper-2)}'
    '.ailead .name,.pickgrid .pick{margin-top:4px;font-family:var(--serif);font-weight:700;font-size:18px;line-height:1.25}'
    '.brand-name{font-family:var(--serif);font-weight:700;font-size:34px;letter-spacing:-.045em}'
    '.actions{display:flex;flex-wrap:wrap;gap:8px;margin:14px 0}.btn{display:inline-block;border:1px solid var(--ink);padding:8px 12px;font-size:13px;background:var(--paper-2)}'
    '.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)}'
    '@media(max-width:700px){.ailead,.pickgrid{grid-template-columns:repeat(2,minmax(0,1fr))}.brand-name{font-size:28px}.hide-s{display:none}table.ledger{min-width:560px}}'
    '@media(max-width:480px){.ailead,.pickgrid{grid-template-columns:1fr}.wrap{padding:0 14px}}'
)


def page_shell(title, desc, canonical, og_path, jsonld, body, root, page, key="", slug="", inline_css=True):
    ld = json.dumps(jsonld, ensure_ascii=False).replace("</", "<\\/")
    img = f"{SITE}/{og_path}"
    css_block = f"<style>{CSS_MIN}</style>" if inline_css else f"<style>{CRITICAL_CSS}</style>\n<link rel=\"stylesheet\" href=\"{root}style.css\">"
    return f'''<!doctype html>
<html lang="ko" data-root="{root}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{esc(canonical)}">
<meta name="robots" content="index,follow,max-image-preview:large">
<meta name="theme-color" content="#F2EEE3">
<meta property="og:type" content="website">
<meta property="og:site_name" content="여섯 표 — AI 6곳의 추천을 세다">
<meta property="og:locale" content="ko_KR">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{esc(canonical)}">
<meta property="og:image" content="{esc(img)}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(title)}">
<meta name="twitter:description" content="{esc(desc)}">
<meta name="twitter:image" content="{esc(img)}">
<link rel="icon" href="{FAVICON}">
<script type="application/ld+json">{ld}</script>
{css_block}
</head>
<body data-page="{page}" data-key="{esc(key)}" data-slug="{esc(slug)}">
<a class="skip" href="#main">본문으로 건너뛰기</a>
{header_html(root)}
<main id="main" class="wrap">
{body}
{footer_html(root)}'''


def write_page(rel_path, html_text):
    fp = os.path.join(ROOT, rel_path)
    os.makedirs(os.path.dirname(fp), exist_ok=True)
    open(fp, "w", encoding="utf-8").write(html_text)


def breadcrumb_jsonld(items):
    return {
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": name, "item": url}
            for i, (name, url) in enumerate(items)
        ],
    }


URLS = []


def add_url(path):
    URLS.append(path)


# ---------- 통계 ----------
TOTAL_Q = sum(len(v["questions"]) for v in QMAP.values())
UNI_CATS = [c for c in CATS if c["top"] and c["top"]["consensus"] == c["top"]["denom"] and c["top"]["denom"] >= 5]
UNI_KEYS = {c["key"] for c in UNI_CATS}
N1_CHANGED = [c for c in CATS if c.get("n1Changed")]

rank_stats = {}
for r in range(1, 11):
    tot = uni = ge5 = 0
    for key, d in DET.items():
        for m in d["matrix"]:
            if m.get("rank") == r:
                tot += 1
                if m["consensus"] == m["denom"] and m["denom"] >= 5:
                    uni += 1
                if m["consensus"] >= 5:
                    ge5 += 1
    rank_stats[r] = (tot, uni, ge5)

r1_uni_r2_not = []
for key, d in DET.items():
    m1 = next((m for m in d["matrix"] if m.get("rank") == 1), None)
    m2 = next((m for m in d["matrix"] if m.get("rank") == 2), None)
    if m1 and m2 and m1["consensus"] == m1["denom"] and m1["denom"] >= 5:
        if not (m2["consensus"] == m2["denom"] and m2["denom"] >= 5):
            r1_uni_r2_not.append((key, d["name"], d["group"], m1["name"], m1["consensus"], m1["denom"], m2["name"], m2["consensus"], m2["denom"]))

movers_all = []
for c in CATS:
    for m in c.get("movers", []):
        movers_all.append((abs(m["delta"]), m["delta"], m["name"], m["slug"], m["rank"], c["name"], c["key"]))
movers_all.sort(reverse=True)
TOP_MOVERS = movers_all[:12]

# AI별 통계
ai_stats = []
for i, s in enumerate(SURF):
    agree = single = total = 0
    for key, d in DET.items():
        top_slug = d["rankings"][0]["slug"] if d["rankings"] else None
        leaders = [x["slug"] for x in d["aiLeaders"] if x.get("slug")]
        cnt = collections.Counter(leaders)
        x = d["aiLeaders"][i] if i < len(d["aiLeaders"]) else {}
        total += 1
        if x.get("slug") and x.get("slug") == top_slug:
            agree += 1
        if x.get("slug") and cnt[x["slug"]] == 1:
            single += 1
    ai_stats.append({"id": s["id"], "short": s["short"], "name": s["name"], "color": s["color"],
                     "weight": WEIGHT.get(s["id"]), "agree": agree, "single": single, "total": total})

# 인용 집계
cite_types = collections.Counter()
cite_domains = collections.Counter()
cite_dom_types = {}
for key, d in DET.items():
    for t in d.get("citations", {}).get("types", []):
        cite_types[t["label"]] += t.get("n", 0)
    for dm in d.get("citations", {}).get("domains", []):
        cite_domains[dm["domain"]] += dm.get("responses", 0)
        cite_dom_types[dm["domain"]] = dm.get("typeLabel") or ""
cite_total = sum(cite_types.values()) or 1

# 대표 질문 요약
feat_distinct6 = [f for f in FEATURED if QRS.get(f["slug"], {}).get("distinct") == 6]
feat_uni4w = [f for f in FEATURED if (QRS.get(f["slug"], {}).get("fourTop") or {}).get("consensus") == 6 and (QRS.get(f["slug"], {}).get("fourTop") or {}).get("denom") == 6]
avg_unanimous_rank = sum(v[1] / v[0] for v in rank_stats.values()) / 10.0

# 판정 분포
verdict_counts = collections.Counter(CM[k]["verdict"][0] for k in DET)

# ---------- 공통 조각 ----------
def ai_link_or_text(slug, name, root):
    if slug in BRAND_BY_SLUG:
        return f'<a class="brandlink" href="{href_brand(root, slug)}">{esc(name)}</a>'
    return f'<span class="brandlink">{esc(name)}</span>'


def leader_summary(key):
    cm = CM[key]
    top = cm["top"]
    if cm["distinct"] <= 1:
        return f'6곳 모두 {esc(top["name"])}'
    return f'6곳 중 {cm["topVotes"]}곳 {esc(top["name"])} · 1위 {cm["distinct"]}갈래'


def sparkline_svg(pts):
    w, h, pad = 130, 28, 4
    nums = [(i, r) for i, r in enumerate(pts) if r is not None]
    if not nums:
        return '<svg viewBox="0 0 130 28" aria-hidden="true"></svg>'
    n = len(pts)

    def xx(i):
        return pad + (w - 2 * pad) * (i / (n - 1) if n > 1 else 0.5)

    def yy(r):
        rr = min(max(r, 1), 10)
        return pad + (h - 2 * pad) * (rr - 1) / 9

    poly = " ".join(f"{xx(i):.1f},{yy(r):.1f}" for i, r in nums)
    lx, ly = xx(nums[-1][0]), yy(nums[-1][1])
    label = ", ".join(str(r) for _, r in nums)
    return (f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="순위 흐름: {label}">'
            f'<polyline points="{poly}" fill="none" stroke="#14171A" stroke-width="1.6" stroke-linejoin="round"/>'
            f'<circle cx="{lx:.1f}" cy="{ly:.1f}" r="2.6" fill="#B4382A"/></svg>')


def cat_table_rows(rows, root, include_verdict=True):
    out = []
    for key in rows:
        c = BY_KEY[key]
        d = DET[key]
        cm = CM[key]
        top = cm["top"]
        m1 = cm["m1"]
        c1, d1 = m1.get("consensus", 0), m1.get("denom", 0)
        label, cls = grade(c1, d1)
        second = cm["m2"]
        sec_html = ""
        if second:
            sec_html = (f'{esc(second["name"])}<br><span class="small">{tally(second["consensus"], second["denom"], "sm")} '
                        f'{second["consensus"]}/{second["denom"]}</span>')
        out.append(
            f'<tr class="dir-row" data-group="{esc(c["group"])}" data-uni="{1 if key in UNI_KEYS else 0}">'
            f'<td><span class="small">{esc(c["group"])}</span><br><a class="catlink" href="{href_cat(root, key)}">{esc(c["name"])}</a><br>'
            f'{ext_link(gr_cat_url(key), "GenRank 카테고리")}</td>'
            f'<td><a class="brandlink" href="{href_brand(root, top["slug"])}">{esc(top["name"])}</a><br>'
            f'{ext_link(gr_ent_url(top["slug"]), "GenRank 브랜드")}</td>'
            f'<td>{tally(c1, d1)} <span class="num">{c1}/{d1}</span><br>{grade_span(c1, d1)}</td>'
            f'<td>{leader_summary(key)}</td>'
            f'<td class="hide-s">{sec_html}</td>'
            f'<td><span class="mono">{esc(cm["verdict"][0])}</span></td>'
            f'</tr>'
        )
    return "\n".join(out)


# ---------- 홈 ----------
def build_home():
    root = ""
    total_cats = len(CATS)
    n_brands = len(BRANDS)
    total_q = TOTAL_Q
    uni_n = len(UNI_KEYS)
    uni_pct = round(uni_n / total_cats * 100)

    # 페이지별 OG
    make_og("home.png", f"주간 개표 리포트 · 제 {EDITION} 호 · {WEEK_TXT} 측정",
            "여섯 표 — AI 6곳의 추천을 세다",
            f"{total_cats}개 카테고리 · {n_brands:,}개 브랜드 · {total_q:,}개 질문 · AI 6개 서비스",
            f"GenRank.com API v2 · 4주 창 {fmt_date(WIN_FROM)} ~ {fmt_date(WIN_TO)} · 1위 만장일치 {uni_n}/{total_cats}",
            badge=f"1위 만장일치 {uni_n}/{total_cats}", tally_n=6, tally_d=6)

    # 01 다섯 줄
    top_agree = ai_stats[0]
    lowest_ai = min(ai_stats, key=lambda a: a["agree"])
    biggest_mover = TOP_MOVERS[0] if TOP_MOVERS else None
    r2_pct = round(rank_stats[2][1] / rank_stats[2][0] * 100)
    r5_pct = round(rank_stats[5][1] / rank_stats[5][0] * 100)
    r10_pct = round(rank_stats[10][1] / rank_stats[10][0] * 100)

    findings = [
        (f'<b>1위는 “언급”에서 자주 만장일치지만, “같은 1위”는 드뭅니다.</b> '
         f'{total_cats}개 카테고리 중 {uni_n}개({uni_pct}%)에서 1위 브랜드는 AI 6곳 모두가 한 번 이상 언급했습니다. '
         f'그런데 6곳이 <b>같은 브랜드를 1위로</b> 꼽은 카테고리는 {sum(1 for c in CATS if c.get("distinctLeaders") == 1)}곳뿐입니다. '
         f'6곳의 1위가 4곳 이상 갈린 카테고리는 {sum(1 for c in CATS if c.get("distinctLeaders", 0) >= 4)}곳({round(sum(1 for c in CATS if c.get("distinctLeaders", 0) >= 4) / total_cats * 100)}%)입니다.'),
        (f'<b>합의는 아래로 갈수록 옅어집니다.</b> 1위 브랜드의 만장일치율은 {round(rank_stats[1][1] / rank_stats[1][0] * 100)}%, '
         f'2위 {r2_pct}%, 5위 {r5_pct}%, 10위 {r10_pct}%. AI 6곳은 “무엇이 1등인지”에는 자주 동의하지만, '
         f'“그다음은 어디인지”에는 각자 다른 명단을 냅니다. 1위가 만장일치인데 2위부터 갈린 카테고리도 {len(r1_uni_r2_not)}곳 있습니다.'),
        (f'<b>질문을 좁히면 합의가 더 잘 깨집니다.</b> 대표 질문 {len(FEATURED)}개를 질문 단위로 펼쳐 보니, '
         f'이번 주 6곳의 1순위가 <b>모두 달랐던 질문</b>이 {len(feat_distinct6)}개였습니다. '
         f'4주 합의 1위가 만장일치(6/6)인 질문은 {len(feat_uni4w)}개({round(len(feat_uni4w) / max(len(FEATURED), 1) * 100)}%)로, '
         f'카테고리 1위의 만장일치율 {uni_pct}%보다 낮습니다.'),
        (f'<b>AI마다 표의 성향이 다릅니다.</b> 전체 1위와 같은 브랜드를 1위로 꼽은 비율은 '
         + ", ".join(f'{a["short"]} {round(a["agree"] / a["total"] * 100)}%' for a in sorted(ai_stats, key=lambda a: -a["agree"]))
         + f'. 가장 독자적인 표는 <b>{esc(lowest_ai["short"])}</b>로, 전체 1위와 같은 1위를 꼽은 비율이 {round(lowest_ai["agree"] / lowest_ai["total"] * 100)}%였습니다.'),
        (f'<b>이번 주 1위가 바뀐 카테고리는 {len(N1_CHANGED)}곳입니다.</b> '
         + (f'가장 큰 상승은 {esc(biggest_mover[2])}({esc(biggest_mover[5])} {biggest_mover[4]}위, ▲{biggest_mover[1]}). ' if biggest_mover else '')
         + '호텔·숙박은 파라다이스시티, 라면·간편식은 농심 신라면, 장난감은 레고가 1위로 올라섰습니다.'),
    ]
    findings_html = "\n".join(f"<li>{x}</li>" for x in findings)

    # 02 대표 12개 카테고리
    rep_keys = ["products-food-coffee", "products-food-instant", "products-beauty-skincare", "products-electronics-tvs",
                "products-health-massage", "services-beauty-hair", "products-baby-strollers", "places-accommodations",
                "products-sports-camping", "content-gaming-mobile", "software-ai-assistants", "products-home-air"]
    rep_keys = [k for k in rep_keys if k in DET]
    rep_rows = cat_table_rows(rep_keys, root)
    rep_html = f'''<div class="tw"><table class="ledger">
<caption>{EDITION} 에디션 · {WEEK_TXT} 측정 · 4주 합의(2026-11-29 ~ 2026-12-20) · 표의 모든 브랜드·카테고리·GenRank 링크를 누르면 해당 페이지로 이동합니다</caption>
<thead><tr><th>분야 / 카테고리</th><th>1위 브랜드</th><th>합의</th><th>AI 6곳의 1위</th><th class="hide-s">2위</th><th>여섯 표의 판정</th></tr></thead>
<tbody>
{rep_rows}
</tbody></table></div>
<p class="note">“합의 N/6곳”은 4주 동안 그 AI의 답변에서 브랜드가 한 번이라도 언급된 서피스(6곳)의 수입니다. “AI 6곳의 1위”는 각 AI가 가장 많이 언급한 브랜드가 같은지 다른지를 보여 줍니다. “여섯 표의 판정”은 이 리포트가 정한 편집 규칙이고 GenRank.com의 평가가 아닙니다. <a href="#rules">결정 규칙 보기</a></p>'''

    # 03 질문 개표
    feat_rows = []
    for f in FEATURED:
        slug = f["slug"]
        r = QR[slug]
        s = QRS[slug]
        key = f["category"]
        cname = DET[key]["name"]
        if s["distinct"] == 6:
            pick_txt = '<span class="grade warn">6곳 모두 다른 1순위</span>'
        elif s["distinct"] == 0:
            pick_txt = '<span class="small">측정 없음</span>'
        elif s["distinct"] == 1:
            pick_txt = f'<b>{esc(s["topName"])}</b> — {s["answered"]}곳 모두 같은 1순위'
        else:
            pick_txt = f'<b>{esc(s["topName"])}</b> — {s["answered"]}곳 중 {s["topCount"]}곳<br><span class="small">1순위 {s["distinct"]}갈래</span>'
        ft = s["fourTop"]
        ft_html = f'{esc(ft["name"])} {tally(ft["consensus"], ft["denom"], "sm")} {ft["consensus"]}/{ft["denom"]}' if ft else "–"
        feat_rows.append(
            f'<tr><td><a class="catlink" href="{href_q(root, slug)}">{esc(r["text"])}</a><br>{ext_link(gr_q_url(slug), "GenRank 질문")}</td>'
            f'<td><a href="{href_cat(root, key)}">{esc(cname)}</a></td>'
            f'<td>{pick_txt}</td><td>{ft_html}</td></tr>'
        )
    feat_table = f'''<div class="tw"><table class="ledger">
<caption>대표 질문 {len(FEATURED)}개 · “이번 주 1순위”는 {EDITION} 주 응답에서 각 AI가 첫 번째로 꼽은 브랜드 · “4주 합의 1위”는 이 질문 하나에 대한 4주 언급 기준</caption>
<thead><tr><th>질문</th><th>카테고리</th><th>이번 주 AI 6곳의 1순위</th><th>4주 합의 1위</th></tr></thead>
<tbody>
{''.join(feat_rows)}
</tbody></table></div>'''

    # 질문 하이라이트 4개
    def feat_block(slug):
        r = QR[slug]
        key = r["category"]
        return (f'<a href="{href_q(root, slug)}"><b>“{esc(r["text"])}”</b></a> — '
                f'{esc(DET[key]["name"])} 질문. ')

    hl_map = {f["slug"]: f for f in FEATURED}
    hl_slugs = ["skincare-products-deliver-results-budget-ko", "sneakers-everyday-wear-ko", "coffee-brands-ko", "dental-network-brands-affordable"]
    hl_html = []
    hl_notes = {
        "skincare-products-deliver-results-budget-ko": "이 질문에서 AI 6곳은 <b>6개 브랜드를 각각 1순위</b>로 꼽았습니다. 4주 합의 1위 ‘독도 토너(라운드랩)’조차 3/6에 그칩니다.",
        "sneakers-everyday-wear-ko": "이 질문에서도 6곳의 1순위가 모두 달랐습니다. 4주 합의 1위는 ‘아디다스 Samba OG’(5/6), 2위 ‘뉴발란스 530’(5/6)으로 접전입니다.",
        "coffee-brands-ko": "이 질문에서 1순위로 스타벅스를 꼽은 AI는 <b>6곳 중 3곳</b>뿐이었지만(나머지는 La Colombe·프릳츠·메가커피), 4주 합의 1위는 스타벅스 6/6 만장일치로 갈렸습니다.",
        "dental-network-brands-affordable": "이 질문에서는 6곳 모두 <b>유디치과</b>를 1순위로 꼽았습니다. 질문 하나에서 6곳이 같은 이름을 부른 드문 예입니다.",
    }
    for slug in hl_slugs:
        if slug in hl_map:
            hl_html.append("<li>" + feat_block(slug).rstrip(" .").replace(" 질문", " 질문 ·") + " " + hl_notes[slug] + "</li>")
    hl_html = "\n".join(hl_html)

    # 04 합의율 vs 분화율
    rank_bars = []
    for r in range(1, 11):
        tot, uni, ge5 = rank_stats[r]
        pct = round(uni / tot * 100)
        ge5pct = round(ge5 / tot * 100)
        rank_bars.append(
            f'<li><span class="num">{r}위</span><span class="track"><span class="fill{" red" if r == 1 else ""}" style="width:{pct}%"></span></span>'
            f'<span class="val">{pct}%</span></li>'
        )
    rank_table_rows = []
    for r in range(1, 11):
        tot, uni, ge5 = rank_stats[r]
        rank_table_rows.append(
            f'<tr><td class="num"><b>{r}위</b></td><td class="num">{uni}/{tot}</td><td class="num">{round(uni / tot * 100)}%</td>'
            f'<td class="num">{ge5}/{tot}</td><td class="num">{round(ge5 / tot * 100)}%</td></tr>'
        )
    r1r2_rows = []
    for (key, name, group, topn, c1, d1, m2n, c2, d2) in r1_uni_r2_not[:10]:
        r1r2_rows.append(
            f'<tr><td><a href="{href_cat(root, key)}">{esc(name)}</a></td><td><a href="{href_brand(root, DET[key]["rankings"][0]["slug"])}">{esc(topn)}</a> {tally(c1, d1, "sm")} {c1}/{d1}</td>'
            f'<td>{esc(m2n)} {tally(c2, d2, "sm")} {c2}/{d2}</td></tr>'
        )
    distinct4 = sorted([c for c in CATS if c.get("distinctLeaders", 0) >= 4], key=lambda c: (-c["distinctLeaders"], -(c["top"]["score"] or 0)))[:12]
    distinct4_rows = []
    for c in distinct4:
        d = DET[c["key"]]
        leaders_txt = " · ".join(f'{esc(x["short"])}: {esc(x["brand"])}' for x in d["aiLeaders"] if x.get("brand"))
        distinct4_rows.append(
            f'<tr><td><a class="catlink" href="{href_cat(root, c["key"])}">{esc(c["name"])}</a><br><span class="small">{esc(c["group"])}</span></td>'
            f'<td><span class="grade warn">6곳 중 {c["distinctLeaders"]}곳 다른 1위</span><br><span class="small">{leaders_txt}</span></td></tr>'
        )
    rank_dist = "".join(f'<tr><td class="num"><b>{k}</b></td><td class="num">{v}</td></tr>' for k, v in
                        sorted(verdict_counts.items(), key=lambda kv: -kv[1]))

    UP_MOVERS = sorted([m for m in movers_all if m[1] > 0], key=lambda m: m[0], reverse=True)
    DOWN_MOVERS = sorted([m for m in movers_all if m[1] < 0], key=lambda m: m[0], reverse=True)

    # 05 AI 6곳 비교 매트릭스
    ai_rows = []
    for a in ai_stats:
        agree_pct = round(a["agree"] / a["total"] * 100)
        ai_rows.append(
            f'<tr><td><b>{esc(a["short"])}</b><br><span class="small mono">{esc(a["id"])}</span></td>'
            f'<td class="num">{a["weight"]}%</td>'
            f'<td class="num">{a["agree"]}/{a["total"]} ({agree_pct}%)</td>'
            f'<td class="num">{a["single"]}곳</td>'
            f'<td>{tally(agree_pct // 17 if agree_pct < 100 else 6, 6, "sm")} <span class="small">전체 1위와 같은 1위</span></td></tr>'
        )

    # 06 바뀐 곳
    changed_rows = []
    for c in sorted(N1_CHANGED, key=lambda c: -(c["top"]["score"] or 0)):
        top = c["top"]
        changed_rows.append(
            f'<tr><td><a href="{href_cat(root, c["key"])}">{esc(c["name"])}</a><br><span class="small">{esc(c["group"])}</span></td>'
            f'<td><a class="brandlink" href="{href_brand(root, top["slug"])}">{esc(top["name"])}</a><br>{ext_link(gr_ent_url(top["slug"]), "GenRank 브랜드")}</td>'
            f'<td>{delta_html(top["delta"])}</td><td>{tally(top["consensus"], top["denom"], "sm")} {top["consensus"]}/{top["denom"]}</td>'
            f'<td class="num r">{fmt_score(top["score"])}</td></tr>'
        )
    movers_rows = []
    for (_, delta, name, slug, rank, cname, key) in (UP_MOVERS[:10] + DOWN_MOVERS[:6]):
        movers_rows.append(
            f'<tr><td><a href="{href_brand(root, slug)}">{esc(name)}</a></td><td><a href="{href_cat(root, key)}">{esc(cname)}</a></td>'
            f'<td class="num r">{rank}위</td><td>{delta_html(delta)}</td></tr>'
        )

    # 07 규칙
    rules_html = f'''<div class="rules">
  <div class="rule"><span class="tag">01</span><div><h3>한 주 더</h3><p>합의가 6곳 중 4곳 이하(67% 미만)입니다. 절반 안팎만 이름을 불렀다면 표가 덜 모인 것입니다.</p></div></div>
  <div class="rule"><span class="tag">02</span><div><h3>기준을 정하세요</h3><p>1위 브랜드는 합의지만, 1위를 꼽은 AI가 6곳 중 4곳 이상 갈렸습니다. “최고”의 기준은 내가 먼저 정해야 합니다.</p></div></div>
  <div class="rule"><span class="tag">03</span><div><h3>기다려 보기</h3><p>지난주보다 순위가 2계단 이상 내려갔습니다. 다음 주 표심을 한 번 더 보세요.</p></div></div>
  <div class="rule"><span class="tag">04</span><div><h3>사도 좋다</h3><p>6곳 모두가 같은 이름을 불렀고(만장일치 6/6), 순위도 유지되거나 올랐습니다.</p></div></div>
  <div class="rule"><span class="tag">05</span><div><h3>무난한 선택</h3><p>위 네 경우에 들지 않으면 6곳 중 5곳 이상이 언급한 “거의 합의” 브랜드입니다.</p></div></div>
  <div class="rule"><span class="tag">+</span><div><h3>지도에서 찾기</h3><p>여행·외식(장소) 카테고리의 브랜드 페이지에는 <b>네이버 지도에서 찾기</b> 링크가 함께 있습니다. 호텔·캠핑장·식당처럼 실제로 갈 곳은 지도에서 위치를 확인하세요.</p></div></div>
</div>
<p class="note">이 판정은 「여섯 표」가 정한 읽기 보조 규칙이며 GenRank.com의 평가가 아닙니다. 127개 카테고리의 판정 분포는 아래와 같습니다: {esc(", ".join(f"{k} {v}곳" for k, v in sorted(verdict_counts.items(), key=lambda kv: -kv[1])))}.</p>'''

    # 08 에디터 노트
    editor_html = '''<div class="editornote">
  <div class="who">에디터 노트<small>만든 이 · 이규영<br>시를 쓰고, 영어를 가르친다.<br>데이터 출처: GenRank.com</small></div>
  <div>
    <p>시를 쓰는 습관 때문일까. 나는 같은 낱말이 여섯 번 같은 뜻으로 쓰였는지 먼저 세는 편이다.</p>
    <p>AI에게 “가장 좋은 TV”를 물으면 하나의 이름을 자신 있게 내놓는다. 그런데 같은 질문을 여섯 곳에 나눠 물으면, 어떤 날은 넷이 같은 이름을 부르고, 어떤 날은 여섯이 서로 다른 이름을 부른다. 그 차이를 “누가 맞았나”로 재지 않고 “몇 표가 모였나”로 세어 보면, 소비 앞에서 망설이는 사람에게 훨씬 정직한 지도가 된다.</p>
    <p>영어를 가르치며 배운 것도 비슷하다. 한 문장도 누가 말하느냐에 따라 뉘앙스가 달라진다. 여섯 표는 GenRank.com의 측정값을 그대로 두고, 그 위에 “합의”라는 새 눈금만 얹었다. 내가 직접 본 물건만 믿어야 한다고 배워 온 사람으로서, 나는 브랜드 하나를 고르기 전에 여섯 개의 손을 먼저 센다.</p>
  </div>
</div>'''

    # 09 카테고리 전체 목록
    dir_groups = []
    for g, items in GROUPS.items():
        if not items:
            continue
        rows = []
        for c in items:
            key = c["key"]
            cm = CM[key]
            top = cm["top"]
            m1 = cm["m1"]
            c1, d1 = m1.get("consensus", 0), m1.get("denom", 0)
            rows.append(
                f'<tr class="dir-row" data-group="{esc(g)}" data-uni="{1 if key in UNI_KEYS else 0}">'
                f'<td><a class="catlink" href="{href_cat(root, key)}">{esc(c["name"])}</a></td>'
                f'<td><a href="{href_brand(root, top["slug"])}">{esc(top["name"])}</a></td>'
                f'<td class="nowrap">{tally(c1, d1, "sm")} <span class="num">{c1}/{d1}</span></td>'
                f'<td class="dir-links">{ext_link(gr_cat_url(key), "카테고리")} · {ext_link(gr_ent_url(top["slug"]), "브랜드")}</td>'
                f'</tr>'
            )
        dir_groups.append(
            f'<div class="dir-group" data-group="{esc(g)}"><h3>{esc(g)} <small>{len(items)}개 카테고리</small></h3>'
            f'<div class="tw"><table class="dir"><thead><tr><th>카테고리</th><th>1위 브랜드</th><th>합의</th><th>GenRank.com</th></tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div></div>'
        )
    dir_html = "\n".join(dir_groups)
    group_buttons = "".join(f'<button type="button" data-f="{esc(g)}" aria-pressed="false">{esc(g)}</button>' for g, v in GROUPS.items() if v)

    # 10 방법
    method_html = f'''<div class="citegrid">
  <div>
    <h3>숫자를 읽는 방법</h3>
    <p class="small" style="font-size:13.5px;line-height:1.8">
    <b>합의 N/6곳</b> — GenRank.com이 4주 창({fmt_date(WIN_FROM)} ~ {fmt_date(WIN_TO)}) 동안 같은 질문을 AI 6곳에 던져 얻은 답변(<code>matrix.cells[].trials</code>)에서, 그 AI가 해당 브랜드를 한 번이라도 언급(<code>mentions</code> &gt; 0)한 서피스의 수입니다. 6곳 모두 = <b>만장일치</b>, 5곳 = 거의 합의, 4곳 = 다수 추천, 3곳 = 엇갈림, 2곳 이하 = 소수 추천.<br>
    <b>AI별 1위</b> — 각 AI 서비스가 그 카테고리에서 가장 많이 언급한 브랜드. 서로 다르면 “AI마다 1위가 갈린 곳”입니다.<br>
    <b>GenRank 지수·순위 변화</b> — API <code>rankings.score</code>와 지난주 대비 순위(<code>history</code>의 최근 두 주). ▲는 상승, ▼는 하락.<br>
    <b>질문 단위 개표</b> — 대표 질문 {len(FEATURED)}개는 <code>/questions/{{slug}}/results</code>를 따로 받아, 이번 주 응답에서 각 AI가 첫 번째로 꼽은 브랜드(<code>responses[].entities[0]</code>)와 4주 합의(<code>cells_4w</code>, 패널 6개 모델만)를 셌습니다.<br>
    <b>인용 출처</b> — AI 답변이 인용한 웹 문서의 도메인을 유형(포털·쇼핑·커뮤니티·언론 등)으로 묶은 값(<code>citations</code>)입니다.<br>
    <b>한계</b> — 이 순위는 <b>품질·판매 순위가 아닙니다.</b> AI 답변에서 얼마나 자주·앞서 언급됐는지를 보여 주는 순위입니다. 합의는 “4주 동안 한 번이라도 언급”이라는 넓은 기준이고, 빈도는 언급/시도를 함께 보세요. 측정되지 않은 서피스가 있는 카테고리는 분모를 실제 측정 수(보통 6)로 표시합니다. 질문 단위 개표는 API 한도 안에서 대표 {len(FEATURED)}개 질문만 받았습니다.</p>
  </div>
  <div>
    <h3>데이터 파이프라인 (GenRank.com API v2)</h3>
    <p class="small" style="font-size:13.5px;line-height:1.8">
    · <code>GET /categories/{{key}}/matrix</code> — 6곳별 시도·언급 → 합의 N/6, AI별 1위, AI별 언급 매트릭스<br>
    · <code>GET /categories/{{key}}/history</code> → 8주 순위 흐름, 지난주 대비 순위 변화<br>
    · <code>GET /categories/{{key}}/citations</code> → 인용 출처 유형·도메인<br>
    · <code>GET /categories/{{key}}/questions</code> → 질문 {total_q:,}개 목록·질문 페이지 주소<br>
    · <code>GET /questions/{{slug}}/results</code> → 대표 질문 {len(FEATURED)}개의 질문 단위 개표<br><br>
    API 키는 환경변수 <code>GENRANK_API_KEY</code>로만 쓰고 저장소·화면·HTML 어디에도 넣지 않습니다. 새 주 측정이 나오면 <code>scripts/fetch_data.py → build_data.py → fetch_questions.py → build_questions.py → build_site.py</code> 순서로 다시 빌드해 커밋합니다.<br>
    이 사이트는 <b>정적 사전 렌더링(SSG)</b>입니다. 첫 HTML에 모든 표·순위·링크가 들어 있어 JavaScript를 실행하지 않는 검색엔진·AI 크롤러도 그대로 읽습니다. JavaScript는 검색 색인, 개표함(localStorage), 스냅샷 상태 확인만 덧붙입니다.</p>
  </div>
</div>'''

    body = f'''
<article>
<section class="hero">
  <div>
    <p class="kicker">제 {EDITION} 호 · {WEEK_TXT} 측정 · 주간 개표 리포트</p>
    <h1 class="display">AI 여섯 곳의 추천을,<br><em>여섯 표</em>로 세다.</h1>
    <p class="deck">같은 질문을 ChatGPT · 네이버 AI 브리핑 · Claude · Gemini · 구글 AI 개요 · 네이버 AI탭에 던지고, “몇 곳이 그 브랜드를 입에 올렸는지”를 세어 읽습니다. GenRank.com이 매주 측정한 {total_cats}개 카테고리 · {n_brands:,}개 브랜드 · {total_q:,}개 질문이 원천입니다.</p>
    <p class="byline">만든 이 이규영 · 데이터 {ext_link(GR_KO, "GenRank.com")} API v2 · {EDITION} 에디션({WEEK_TXT} 측정) · 4주 창 {fmt_date(WIN_FROM)} ~ {fmt_date(WIN_TO)}</p>
  </div>
  <div class="statbox">
    <h2>이번 주 개표 숫자</h2>
    <div class="statgrid">
      <div class="stat"><div class="n">{total_cats}</div><div class="l">카테고리</div></div>
      <div class="stat"><div class="n">{n_brands:,}</div><div class="l">상위 10위권 브랜드</div></div>
      <div class="stat"><div class="n">{total_q:,}</div><div class="l">질문</div></div>
      <div class="stat"><div class="n">6</div><div class="l">AI 서비스 (측정 패널)</div></div>
      <div class="stat"><div class="n">{uni_n}<small>/{total_cats}</small></div><div class="l">1위 브랜드 만장일치 ({uni_pct}%)</div></div>
      <div class="stat"><div class="n">{len(N1_CHANGED)}</div><div class="l">이번 주 1위가 바뀐 카테고리</div></div>
    </div>
  </div>
</section>

<section class="sec" id="brief">
  <div class="sec-h">
    <div><span class="no">01 / 이번 주 다섯 줄</span>
    <h2>{WEEK_TXT} 개표에서 먼저 읽을 다섯 가지</h2>
    <p class="note">127개 카테고리의 4주 합의와 대표 질문 {len(FEATURED)}개의 질문 단위 개표에서 나온 숫자입니다. 모든 문장은 아래 표와 카테고리 페이지에서 그대로 확인할 수 있습니다.</p></div>
  </div>
  <div class="sec-body"><ol class="findings">
{findings_html}
  </ol></div>
</section>

<section class="sec" id="results">
  <div class="sec-h">
    <div><span class="no">02 / 대표 개표표</span>
    <h2>이번 주 대표 12개 카테고리</h2>
    <p class="note">생활에서 자주 묻는 12개 카테고리를 골랐습니다. 카테고리 이름은 「여섯 표」 페이지로, 브랜드 이름은 브랜드 페이지로, ‘GenRank’ 링크는 GenRank.com 원문으로 이어집니다.</p></div>
  </div>
  <div class="sec-body">{rep_html}</div>
</section>

<section class="sec" id="questions">
  <div class="sec-h">
    <div><span class="no">03 / 질문 개표</span>
    <h2>질문 하나를 놓고, AI 6곳은?</h2>
    <p class="note">카테고리 순위는 4주 동안의 언급을 합칩니다. 질문 하나만 떼어 놓으면 이야기가 달라집니다. GenRank.com의 질문 단위 응답에서 각 AI가 이번 주 첫 번째로 꼽은 브랜드를 세었습니다.</p></div>
  </div>
  <div class="sec-body">
    <ul class="findings">{hl_html}</ul>
    {feat_table}
    <p class="note">질문 페이지는 {total_q:,}개 모두 따로 주소가 있고, 카테고리 페이지에서 질문별 링크와 GenRank.com 질문 페이지로 갈 수 있습니다. 질문 단위 개별 개표(위 1순위·4주 합의)는 대표 {len(FEATURED)}개 질문에만 실었습니다.</p>
  </div>
</section>

<section class="sec" id="split">
  <div class="sec-h">
    <div><span class="no">04 / 합의율 vs 분화율</span>
    <h2>1위는 만장일치여도, 2위부터는 갈린다</h2>
    <p class="note">순위가 내려갈수록 “6곳 모두가 언급”한 브랜드의 비율은 줄어듭니다. AI 6곳은 1등에는 자주 동의하지만, 그다음 명단에는 서로 다른 표를 던집니다.</p></div>
  </div>
  <div class="sec-body">
    <div class="citegrid">
      <div>
        <h3>순위별 만장일치율 (6/6 언급)</h3>
        <ul class="bars rankbars">{''.join(rank_bars)}</ul>
        <div class="tw"><table class="ledger">
          <caption>1위~10위 브랜드가 6곳 모두에게 언급된 비율 · 127개 카테고리 기준</caption>
          <thead><tr><th>순위</th><th>만장일치</th><th>비율</th><th>5곳 이상</th><th>비율</th></tr></thead>
          <tbody>{''.join(rank_table_rows)}</tbody>
        </table></div>
      </div>
      <div>
        <h3>1위는 만장일치, 2위는 갈린 {len(r1_uni_r2_not)}곳</h3>
        <div class="tw"><table class="ledger">
          <caption>1위 브랜드는 6곳 모두가 언급했지만 2위 브랜드는 만장일치가 아닌 카테고리</caption>
          <thead><tr><th>카테고리</th><th>1위</th><th>2위</th></tr></thead>
          <tbody>{''.join(r1r2_rows)}</tbody>
        </table></div>
        <p class="note">1위 브랜드가 6곳 모두에게 언급됐는데도, 2위에서 합의가 깨진 카테고리입니다. “1등”은 자주 합의되지만 “2등”부터는 표가 흩어집니다.</p>
      </div>
    </div>
    <div class="sub-h"><h2>AI 6곳의 1위가 4곳 이상 갈린 카테고리</h2><small>6곳 중 4곳 이상이 서로 다른 브랜드를 1위로 꼽음 · 총 {sum(1 for c in CATS if c.get("distinctLeaders", 0) >= 4)}곳</small></div>
    <div class="tw"><table class="ledger">
      <caption>1위를 꼽은 AI가 가장 많이 갈린 카테고리 상위 12곳 · “ChatGPT: 브랜드”는 그 AI가 가장 많이 언급한 브랜드</caption>
      <thead><tr><th>카테고리</th><th>AI 6곳의 1위</th></tr></thead>
      <tbody>{''.join(distinct4_rows)}</tbody>
    </table></div>
    <p class="note">전체 127개 카테고리에서 AI별 1위가 서로 얼마나 갈리는지의 평균은 {round(sum(c.get("distinctLeaders", 0) for c in CATS) / len(CATS), 1)}갈래(6곳의 1위 중 서로 다른 브랜드 수)입니다. {" · ".join(esc(c["name"]) for c in CATS if c.get("distinctLeaders") == 6)}은 6곳 모두 다른 브랜드를 1위로 꼽았습니다.</p>
  </div>
</section>

<section class="sec" id="panel">
  <div class="sec-h">
    <div><span class="no">05 / AI 6곳 비교 매트릭스</span>
    <h2>같은 질문, 다른 표심 — AI 서비스별 성향</h2>
    <p class="note">GenRank.com의 측정 패널 6곳입니다. 가중치는 GenRank.com이 점수를 합산할 때 쓰는 비중입니다. “전체 1위와 같은 1위”는 각 AI가 가장 많이 언급한 브랜드가 카테고리 전체 1위와 같은 비율입니다.</p></div>
  </div>
  <div class="sec-body">
    <div class="tw"><table class="ledger">
      <caption>{EDITION} 에디션 · 127개 카테고리 기준 · GenRank.com 측정 패널 6곳</caption>
      <thead><tr><th>AI 서비스</th><th>가중치</th><th>전체 1위와 같은 1위</th><th>단독 이견</th><th>성향</th></tr></thead>
      <tbody>{''.join(ai_rows)}</tbody>
    </table></div>
    <p class="note">“단독 이견”은 그 카테고리에서 다른 5곳이 1위로 꼽지 않은 브랜드를 혼자 1위로 꼽은 횟수입니다. ChatGPT는 전체 1위와 가장 자주 같은 브랜드를 꼽았고(62%), 네이버 AI탭은 39%로 가장 독자적인 표를 던졌습니다. 다만 이는 “정확도”가 아니라 “동조 성향”의 차이입니다.</p>
  </div>
</section>

<section class="sec" id="changed">
  <div class="sec-h">
    <div><span class="no">06 / 바뀐 곳</span>
    <h2>이번 주 1위가 바뀐 {len(N1_CHANGED)}곳, 크게 오르고 내린 브랜드</h2>
    <p class="note">지난주와 비교해 1위 브랜드가 달라진 카테고리와, 10위 안에서 순위가 크게 움직인 브랜드입니다. 전체 목록은 <a href="{root}changed/">바뀐 곳 페이지</a>에 있습니다.</p></div>
  </div>
  <div class="sec-body">
    <div class="citegrid">
      <div>
        <h3>1위가 바뀐 카테고리 {len(N1_CHANGED)}곳</h3>
        <div class="tw"><table class="ledger">
          <caption>새 1위 브랜드와 변동 · 지난주 대비</caption>
          <thead><tr><th>카테고리</th><th>새 1위</th><th>변동</th><th>합의</th><th>지수</th></tr></thead>
          <tbody>{''.join(changed_rows)}</tbody>
        </table></div>
      </div>
      <div>
        <h3>10위 안에서 가장 크게 오르고 내린 브랜드</h3>
        <div class="tw"><table class="ledger">
          <caption>지난주 대비 순위 변동이 큰 순(상승 10 + 하락 6) · 127개 카테고리 상위 10위권</caption>
          <thead><tr><th>브랜드</th><th>카테고리</th><th class="r">이번 주</th><th>변동</th></tr></thead>
          <tbody>{''.join(movers_rows)}</tbody>
        </table></div>
      </div>
    </div>
  </div>
</section>

<section class="sec" id="rules">
  <div class="sec-h">
    <div><span class="no">07 / 살까 말까 — 결정 규칙</span>
    <h2>개표 결과를 “사도 되는가”로 바꾸는 다섯 가지 규칙</h2>
    <p class="note">순위 하나만 보고 사지 않도록, 합의(6곳 중 몇 곳)·AI별 1위 분화·순위 변화를 함께 봅니다. 규칙은 페이지의 합의·분화 값을 그대로 계산해 적용하므로 각 카테고리 페이지 위에 “여섯 표의 판정”으로 표시됩니다.</p></div>
  </div>
  <div class="sec-body">
    {rules_html}
    <div class="sub-h"><h2>내 개표함 — 장바구니에 담기 전, 여섯 표를 확인하세요</h2><small>이 브라우저에만 저장 · JavaScript</small></div>
    <div class="boxpanel" id="box">
      <h3>개표함</h3>
      <p>카테고리 페이지의 <b>“개표함에 담기”</b>를 누르면 여기에 모입니다. 담은 카테고리의 1위·합의·판정을 나란히 비교해 볼 수 있습니다. 저장은 이 브라우저(localStorage)에만 되고 서버로 보내지 않습니다.</p>
      <ul id="box-list"><li class="empty">아직 담은 카테고리가 없습니다. 카테고리 페이지에서 “개표함에 담기”를 눌러 보세요.</li></ul>
      <div id="box-actions" hidden><button class="btn" type="button" id="box-clear">개표함 비우기</button></div>
    </div>
    <p class="note">일정에 넣기: 다음 <b>{EDITION} 다음 호(2026-53)</b>는 2026-12-28(월)에 확인할 수 있습니다. <a href="{root}six-votes-2026-53.ics" download>다음 호 알림을 캘린더 파일(.ics)로 받기</a> · 지도: 여행·외식 카테고리 브랜드 페이지의 “네이버 지도에서 찾기” 링크로 위치를 바로 확인하세요. (외부 서비스로 이동합니다.)</p>
  </div>
</section>

<section class="sec" id="editor">
  <div class="sec-h">
    <div><span class="no">08 / 만든 사람의 노트</span>
    <h2>같은 답이 여섯 번 나오는지 세는 일</h2></div>
  </div>
  <div class="sec-body">{editor_html}</div>
</section>

<section class="sec" id="directory">
  <div class="sec-h">
    <div><span class="no">09 / 카테고리 127개 전체 목록</span>
    <h2>분야별 카테고리와 1위 브랜드, GenRank.com 링크</h2>
    <p class="note">모든 카테고리 이름은 「여섯 표」의 카테고리 페이지({total_cats}개)로, 1위 브랜드는 브랜드 페이지({n_brands:,}개)로 이어집니다. 오른쪽 링크는 GenRank.com의 실제 카테고리·브랜드 페이지({ext_link(GR_KO, "genrank.com")})입니다.</p></div>
  </div>
  <div class="sec-body">
    <div class="filters" id="dir-filters" role="group" aria-label="분야 필터">
      <button type="button" data-f="all" aria-pressed="true">전체 {len(CATS)}</button>
      {group_buttons}
      <button type="button" data-f="__uni" aria-pressed="false">만장일치만 {uni_n}</button>
    </div>
    <div id="dir-groups">{dir_html}</div>
    <p class="dir-empty" id="dir-empty" hidden>조건에 맞는 카테고리가 없습니다. 필터를 “전체”로 바꿔 보세요.</p>
  </div>
</section>

<section class="sec" id="method">
  <div class="sec-h">
    <div><span class="no">10 / 방법과 한계</span>
    <h2>어떻게 세었나 · 무엇을 말하지 않나</h2></div>
  </div>
  <div class="sec-body">
    {method_html}
    <details class="more"><summary>이번 주 판정 분포와 등급 기준</summary><div class="body">
      <div class="tw" style="max-width:420px"><table class="ledger"><caption>127개 카테고리의 “여섯 표의 판정” 분포</caption><thead><tr><th>판정</th><th>카테고리 수</th></tr></thead><tbody>{rank_dist}</tbody></table></div>
      <p>합의 등급: 6/6 = 만장일치 · 5/6 = 거의 합의 · 4/6 = 다수 추천 · 3/6 = 엇갈림 · 2/6 이하 = 소수 추천. 판정 규칙은 <a href="#rules">결정 규칙</a>을 참고하세요.</p>
    </div></details>
  </div>
</section>
</article>'''

    title = f"여섯 표 — AI 6곳의 추천을 세다 ({EDITION} 에디션 · {WEEK_TXT} 측정)"
    desc = (f"AI 6곳(ChatGPT·네이버 AI 브리핑·Claude·Gemini·구글 AI 개요·네이버 AI탭)이 같은 질문에 누구를 추천했는지 "
            f"'몇 곳이 동의했는지(합의 N/6)'로 다시 읽는 주간 개표 리포트. {total_cats}개 카테고리·{n_brands:,}개 브랜드·{total_q:,}개 질문 "
            f"실측 데이터({EDITION} 에디션, {WEEK_TXT} 측정, 출처: GenRank.com).")
    jsonld = [
        {"@context": "https://schema.org", "@type": "WebSite", "name": "여섯 표 — AI 6곳의 추천을 세다",
         "alternateName": "Six Votes", "url": f"{SITE}/", "inLanguage": "ko",
         "description": desc, "author": {"@type": "Person", "name": "이규영"}},
        {"@context": "https://schema.org", "@type": "Dataset",
         "name": f"여섯 표 — GenRank.com {EDITION} 에디션 요약 데이터",
         "description": f"GenRank.com API v2에서 받은 {total_cats}개 카테고리·{n_brands:,}개 브랜드·{total_q:,}개 질문의 합의(N/6)·AI별 1위·순위·인용 출처 요약. {EDITION} 에디션({WEEK_TXT} 측정).",
         "url": f"{SITE}/", "isBasedOn": GR_KO, "creator": {"@type": "Person", "name": "이규영"},
         "inLanguage": "ko", "temporalCoverage": f"{WIN_FROM}/{WIN_TO}", "dateModified": GENERATED,
         "license": "https://opensource.org/licenses/MIT",
         "variableMeasured": ["합의 N/6", "AI별 1위", "GenRank 지수", "순위 변화", "인용 출처"]},
        {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "여섯 표 홈", "item": f"{SITE}/"}]},
    ]
    html_text = page_shell(title, desc, f"{SITE}/", "og/home.png", jsonld, body, root, "home")
    write_page("index.html", html_text)
    add_url("")


# ---------- 카테고리 페이지 ----------
def build_category(key):
    root = "../../"
    d = DET[key]
    c = BY_KEY[key]
    cm = CM[key]
    top = cm["top"]
    m1 = cm["m1"]
    c1, d1 = m1["consensus"], m1["denom"]
    label, cls = grade(c1, d1)
    verdict, vwhy = cm["verdict"]
    qf = QMAP.get(key, {"questions": [], "total": 0})
    qs = qf["questions"]
    nd = cm["distinct"]
    path = f"c/{q(key)}/"
    canonical = f"{SITE}/{path}"

    # OG
    make_og(og_name_for_cat(key), f"카테고리 · {c['group']} · 제 {EDITION} 호",
            d["name"], f"1위 {top['name']} · 합의 {c1}/{d1} {label} · GenRank 지수 {fmt_score(top['score'])}",
            f"{WEEK_TXT} 측정 · 4주 창 {fmt_date(d['window'].get('from_week'))} ~ {fmt_date(d['window'].get('to_week'))} · 질문 {len(qs)}개 · 출처: GenRank.com",
            badge=f"{label} {c1}/{d1}", tally_n=c1, tally_d=d1)

    # 본문
    surf_w = {s["id"]: s.get("weight") for s in d["surfaces"]}
    ai_cells = []
    for i, x in enumerate(d["aiLeaders"]):
        diff = bool(x.get("slug") and x.get("slug") != top["slug"])
        brand_html = ai_link_or_text(x.get("slug") or "", x.get("brand") or "–", root) if x.get("brand") else '<span class="brandlink">측정 없음</span>'
        gr_part = f' {ext_link(gr_ent_url(x["slug"]), "GenRank")}' if x.get("slug") else ""
        ai_cells.append(
            f'<div class="cell"><div class="who">{esc(x["short"])} · 가중치 {surf_w.get(d["surfaces"][i]["id"], "–")}%</div>'
            f'<div class="name{" diff" if diff else ""}">{brand_html}{gr_part}</div>'
            f'<div class="meta">{x.get("mentions", 0)}/{x.get("trials", 0)} 언급 · {"전체 1위와 다름" if diff else "전체 1위와 같음"}</div></div>'
        )
    ai_leaders_html = "".join(ai_cells)

    m_by_slug = {m["slug"]: m for m in d["matrix"]}
    rank_rows = []
    for r in d["rankings"]:
        m = m_by_slug.get(r["slug"], {"consensus": 0, "denom": 0, "mentions": 0, "trials": 0, "cells": []})
        mc, md = m.get("consensus", 0), m.get("denom", 0)
        rank_rows.append(
            f'<tr class="{"hl" if r.get("rank") == 1 else ""}">'
            f'<td class="num"><b>{r.get("rank")}</b></td>'
            f'<td><a class="brandlink" href="{href_brand(root, r["slug"])}">{esc(r["name"])}</a><br>{ext_link(gr_ent_url(r["slug"]), "GenRank 브랜드")}</td>'
            f'<td class="num r">{fmt_score(r.get("score"))}</td>'
            f'<td class="nowrap">{delta_html(r.get("delta"))} <span class="small">전주 {r.get("prev") if r.get("prev") else "–"}위</span></td>'
            f'<td class="nowrap">{tally(mc, md, "sm")} <span class="num">{mc}/{md}</span> {grade_span(mc, md)}</td>'
            f'<td class="num r">{m.get("mentions", 0)}/{m.get("trials", 0)}</td>'
            f'</tr>'
        )

    # AI별 언급 매트릭스
    def heat_level(cell):
        t, m = cell.get("t", 0), cell.get("m", 0)
        if not t or not m:
            return 0
        share = m / t
        if share >= 0.5:
            return 5
        if share >= 0.3:
            return 4
        if share >= 0.15:
            return 3
        if share >= 0.05:
            return 2
        return 1

    mat_head = "".join(f'<th>{esc(s["short"])}<br>{surf_w.get(s["id"], "")}%</th>' for s in d["surfaces"])
    mat_rows = []
    for r in d["rankings"]:
        m = m_by_slug.get(r["slug"], {"cells": []})
        cells = []
        for i, s in enumerate(d["surfaces"]):
            cell = m["cells"][i] if i < len(m.get("cells", [])) else {"t": 0, "m": 0}
            cells.append(f'<td class="h{heat_level(cell)}">{cell.get("m", 0)}/{cell.get("t", 0)}</td>')
        mat_rows.append(f'<tr><th class="rowh">{r.get("rank")}. <a href="{href_brand(root, r["slug"])}">{esc(r["name"])}</a></th>{"".join(cells)}</tr>')

    # 질문
    qlist = []
    for qq in qs:
        qlist.append(
            f'<li><a class="qt" href="{href_q(root, qq["slug"])}">{esc(qq["text"])}</a>'
            f'<span class="qm">{qq.get("weeks", "–")}주 측정 · {ext_link(gr_q_url(qq["slug"]), "GenRank 질문")}</span></li>'
        )
    qlist_html = f'<ul class="qlist">{"".join(qlist)}</ul>' if qlist else '<p class="dir-empty">이 카테고리에 등록된 질문이 없습니다.</p>'

    # 대표 질문 블록
    feat_html = ""
    if key in QR_BY_CAT:
        fq = QR_BY_CAT[key]
        slug = fq["slug"]
        s = QRS[slug]
        picks_cells = []
        for p in fq["picks"]:
            pick = p.get("pick")
            if pick:
                pname = ai_link_or_text(pick["slug"], pick["name"], root) if pick.get("slug") in BRAND_BY_SLUG else esc(pick["name"])
                pmeta = ext_link(gr_ent_url(pick["slug"]), "GenRank 브랜드") if pick.get("slug") else ""
                pcls = "pick"
            else:
                pname, pmeta, pcls = "측정 없음", "", "pick none"
            picks_cells.append(f'<div class="cell"><div class="who">{esc(p["short"])}</div><div class="{pcls}">{pname}</div><div class="pmeta">{pmeta}</div></div>')
        if s["distinct"] == 6:
            sum_txt = "이번 주 AI 6곳은 이 질문에 <b>각자 다른 브랜드 6개</b>를 1순위로 꼽았습니다."
        elif s["distinct"] == 1 and s["answered"] >= 5:
            sum_txt = f"이번 주 AI {s['answered']}곳 모두가 <b>{esc(s['topName'])}</b>을(를) 1순위로 꼽았습니다."
        elif s["distinct"] == 0:
            sum_txt = "이번 주 응답에서 1순위를 고를 수 있는 AI가 없었습니다."
        else:
            sum_txt = f"이번 주 AI 6곳 중 <b>{s['topCount']}곳</b>이 <b>{esc(s['topName'])}</b>을(를) 1순위로 꼽았습니다. 나머지 {max(s['answered'] - s['topCount'], 0)}곳은 다른 브랜드를 꼽았습니다."
        frows = []
        for r in fq["fourWeek"]["rows"][:8]:
            frows.append(
                f'<tr><td class="num"><b>{r["rank"]}</b></td>'
                f'<td><a class="brandlink" href="{href_brand(root, r["slug"])}">{esc(r["name"])}</a>' if r["slug"] in BRAND_BY_SLUG else
                f'<tr><td class="num"><b>{r["rank"]}</b></td><td><span class="brandlink">{esc(r["name"])}</span>'
            )
            frows[-1] += f' {ext_link(gr_ent_url(r["slug"]), "GenRank")}</td><td class="nowrap">{tally(r["consensus"], r["denom"], "sm")} <span class="num">{r["consensus"]}/{r["denom"]}</span></td><td class="num r">{r["mentions"]}/{r["trials"]}</td></tr>'
        feat_html = f'''<div class="boxpanel" style="margin-top:16px">
  <h3>대표 질문 개표 — “{esc(fq["text"])}”</h3>
  <p>{sum_txt} <a href="{href_q(root, slug)}">질문 페이지에서 전체 보기</a> · {ext_link(gr_q_url(slug), "GenRank.com 질문 결과")}</p>
  <div class="pickgrid">{"".join(picks_cells)}</div>
  <div class="sub-h" style="margin-top:20px"><h2>4주 합의 순위 (질문 단위)</h2><small>4주 창 {fmt_date(fq["fourWeek"].get("from"))} ~ {fmt_date(fq["fourWeek"].get("to"))} · 이 질문 하나에 대한 언급 기준</small></div>
  <div class="tw"><table class="ledger"><thead><tr><th>순위</th><th>브랜드</th><th>합의</th><th class="r">언급/시도</th></tr></thead><tbody>{"".join(frows)}</tbody></table></div>
</div>'''

    # 8주 흐름
    hist = d.get("history", {})
    weeks_hist = hist.get("weeks", [])
    series = hist.get("series", [])
    trend_html = ""
    if series and weeks_hist:
        head_cells = "".join(f'<th>{esc(w[5:].replace("-", "."))}</th>' for w in weeks_hist)
        trows = []
        for sr in series:
            vals = "".join(f'<td>{("–" if p is None else p)}</td>' for p in sr["pts"])
            trows.append(f'<tr><td class="name">{esc(sr["name"])}</td><td><span class="spark-col">{sparkline_svg(sr["pts"])}</span></td>{vals}</tr>')
        trend_html = f'''<div class="tw"><table class="trend">
<caption>{fmt_date(weeks_hist[0])} ~ {fmt_date(weeks_hist[-1])} · 상위 5개 브랜드의 주별 순위(1위가 위) · 꺾은선은 순위 궤적</caption>
<thead><tr><th>브랜드</th><th>흐름</th>{head_cells}</tr></thead>
<tbody>{''.join(trows)}</tbody></table></div>'''

    # 인용 출처
    cites = d.get("citations", {})
    ctypes = cites.get("types", [])
    cdom = cites.get("domains", [])[:8]
    cite_html = ""
    if ctypes:
        bars = []
        for t in ctypes:
            bars.append(f'<li><span>{esc(t["label"])}</span><span class="track"><span class="fill" style="width:{t["share"]}%"></span></span><span class="val">{t["share"]}%</span></li>')
        dl = "".join(f'<li><span class="dn">{esc(x["domain"])}</span><span class="dt">{esc(x.get("typeLabel") or "")}</span><span class="dv">{x.get("responses", 0)}회</span></li>' for x in cdom)
        cite_html = f'''<div class="citegrid">
  <div><h3>출처 유형 비중</h3><ul class="bars">{"".join(bars)}</ul></div>
  <div><h3>많이 인용된 도메인</h3><ul class="dlist">{dl}</ul></div>
</div>'''

    # 같은 분야 다른 카테고리
    sib = [x for x in GROUPS.get(c["group"], []) if x["key"] != key][:10]
    sib_html = "".join(
        f'<li><a href="{href_cat(root, x["key"])}">{esc(x["name"])}</a> <span class="qm">{tally(CM[x["key"]]["m1"]["consensus"], CM[x["key"]]["m1"]["denom"], "sm")} {CM[x["key"]]["m1"]["consensus"]}/{CM[x["key"]]["m1"]["denom"]} · 1위 {esc(CM[x["key"]]["top"]["name"])}</span></li>'
        for x in sib
    )

    body = f'''<article>
<div class="cat-top">
<nav class="crumb" aria-label="위치"><a href="{root}">홈</a> / <a href="{root}#directory">{esc(c["group"])}</a> / {esc(d["name"])}</nav>
<div class="cat-head">
  <p class="kicker">카테고리 개표 · {esc(c["group"])} · 제 {EDITION} 호</p>
  <h1>{esc(d["name"])}</h1>
  <p class="cat-meta">
    <span>{WEEK_TXT} 측정 ({EDITION} 에디션)</span>
    <span>4주 창 {fmt_date(d["window"].get("from_week"))} ~ {fmt_date(d["window"].get("to_week"))}</span>
    <span>질문 {len(qs)}개</span>
    <span>출처: <a href="{GR_KO}" target="_blank" rel="noopener">GenRank.com</a></span>
  </p>
</div>

<div class="topline">
  <div>
    <div class="lead">이 카테고리의 1위 · 4주 합의 {c1}/{d1} {label}</div>
    <div class="brandbig"><a href="{href_brand(root, top["slug"])}">{esc(top["name"])}</a></div>
    <div class="score">GenRank 지수 {fmt_score(top["score"])} · 지난주 {top.get("prev") if top.get("prev") else "–"}위 → 이번 주 1위 {delta_html(top.get("delta"))} · 4주 답변 {m1.get("trials", 0)}개 시도 중 {m1.get("mentions", 0)}회 언급</div>
    <div class="actions">
      <a class="btn" href="{gr_cat_url(key)}" target="_blank" rel="noopener">GenRank.com에서 이 카테고리 보기 ↗</a>
      <a class="btn" href="{gr_ent_url(top["slug"])}" target="_blank" rel="noopener">GenRank.com {esc(top["name"])} 페이지 ↗</a>
      <a class="btn" href="{href_brand(root, top["slug"])}">{esc(top["name"])} 브랜드 페이지</a>
      <button class="btn red" type="button" data-box-add data-key="{esc(key)}" data-name="{esc(d["name"])}" data-top="{esc(top["name"])}" data-c="{c1}" data-d="{d1}" data-verdict="{esc(verdict)}">개표함에 담기</button>
      <button class="btn" type="button" id="copy-link">이 카테고리 링크 복사</button>
    </div>
  </div>
  <div class="stamp"><span class="big">{c1}/{d1}</span><span class="lbl">{esc(label)}</span><span class="sub">6곳 중 {c1}곳이 언급</span></div>
</div>
<div class="verdictline"><span class="vtag">여섯 표의 판정</span><span class="vlabel">{esc(verdict)}</span><span class="vwhy">{esc(vwhy)}</span> <a class="extlink" href="{root}#rules">규칙 보기</a></div>

<div class="sub-h"><h2>AI별 1위 <small>{('6곳이 같은 브랜드를 1위로 꼽았습니다' if nd <= 1 else f'6곳 중 {nd}곳의 1위가 다릅니다')}</small></h2><span class="small">각 AI가 이 카테고리에서 가장 많이 언급한 브랜드</span></div>
<div class="ailead">{ai_leaders_html}</div>

<div class="sub-h"><h2>AI 6곳의 추천 순위 <small>4주 합의 · 상위 10개 브랜드</small></h2><span class="small">행마다 브랜드 페이지와 GenRank.com 브랜드 링크</span></div>
<div class="tw"><table class="ledger">
<caption>{EDITION} · {WEEK_TXT} 측정 · “합의 N/6곳”은 4주 답변에서 그 AI가 이 브랜드를 한 번이라도 언급한 서피스 수 · “언급/시도”는 4주 언급 횟수 / 시도 횟수</caption>
<thead><tr><th>순위</th><th>브랜드</th><th class="r">GenRank 지수</th><th>지난주 대비</th><th>합의</th><th class="r">언급/시도</th></tr></thead>
<tbody>{''.join(rank_rows)}</tbody></table></div>

<div class="sub-h"><h2>AI 서비스별 언급 매트릭스</h2><small>칸의 숫자 = 그 AI의 4주 답변 시도 중 브랜드를 언급한 횟수 (예: 7/28)</small></div>
<div class="tw"><table class="matrix">
<thead><tr><th class="rowh">브랜드 (순위)</th>{mat_head}</tr></thead>
<tbody>{''.join(mat_rows)}</tbody></table></div>
<div class="heat-legend"><span>적게</span><i class="h0"></i><i class="h1"></i><i class="h2"></i><i class="h3"></i><i class="h4"></i><i class="h5"></i><span>많이</span></div>

<div class="sub-h"><h2>이 카테고리의 질문 {len(qs)}개</h2><span class="small">질문마다 따로 페이지 · GenRank.com 질문 페이지로 연결</span></div>
{feat_html}
{qlist_html}

<div class="sub-h"><h2>최근 8주 순위 흐름</h2><small>상위 5개 브랜드 · 위가 1위</small></div>
{trend_html}

<div class="sub-h"><h2>AI는 어디를 근거로 말했나</h2><small>{fmt_date(cites.get("week"))} 주 · AI 답변이 인용한 출처 (출처: GenRank.com)</small></div>
{cite_html}

<div class="sub-h"><h2>같은 분야의 다른 카테고리</h2><small>{esc(c["group"])}</small></div>
<ul class="qlist">{sib_html}</ul>

<div class="actions">
  <a class="btn" href="{root}">← 이번 주 전체 리포트</a>
  <a class="btn" href="{root}#directory">카테고리 127개 목록</a>
  <a class="btn" href="{root}unanimous/">만장일치 목록</a>
  <a class="btn" href="{gr_cat_url(key)}" target="_blank" rel="noopener">GenRank.com 원문 카테고리 ↗</a>
</div>
<div class="note"><b>출처:</b> GenRank.com — AI가 추천하는 브랜드 순위 ({EDITION} 에디션, {WEEK_TXT} 측정). 이 페이지의 모든 숫자·순위·질문·인용은 GenRank.com API v2 응답을 그대로 씁니다. “합의 N/6곳”·합의 등급·“여섯 표의 판정”은 이 리포트가 원 데이터로 계산한 표현이며 GenRank.com의 평가가 아닙니다. 순위는 품질·판매 순위가 아니라 AI 답변에서 얼마나 자주·앞서 언급됐는지를 보여 주는 순위입니다. 질문 단위 개별 개표는 대표 질문 {len(FEATURED)}개만 별도로 받았습니다.</div>
</div>
</article>'''

    desc = (f"{d['name']} 카테고리에서 AI 6곳(ChatGPT·네이버 AI 브리핑·Claude·Gemini·구글 AI 개요·네이버 AI탭)이 가장 많이 언급한 브랜드는 {top['name']} "
            f"(합의 {c1}/{d1} {label}, GenRank 지수 {fmt_score(top['score'])}). 2위 {cm['m2']['name'] if cm['m2'] else '–'}. "
            f"{EDITION} 에디션({WEEK_TXT} 측정) GenRank.com 실측 데이터를 '여섯 표'로 읽습니다.")
    title = f"{d['name']} — AI 6곳 추천 순위·합의 {c1}/{d1} | 여섯 표"
    jsonld = [
        {"@context": "https://schema.org", "@type": "Dataset", "name": f"{d['name']} — AI 6곳 추천 순위와 합의 ({EDITION})",
         "description": desc, "url": canonical, "isBasedOn": gr_cat_url(key), "creator": {"@type": "Person", "name": "이규영"},
         "inLanguage": "ko", "temporalCoverage": f"{d['window'].get('from_week')}/{d['window'].get('to_week')}",
         "dateModified": GENERATED, "license": "https://opensource.org/licenses/MIT"},
        {"@context": "https://schema.org", **breadcrumb_jsonld([
            ("여섯 표 홈", f"{SITE}/"), (c["group"], f"{SITE}/#directory"), (d["name"], canonical)])},
    ]
    html_text = page_shell(title, desc, canonical, f"og/{og_name_for_cat(key)}", jsonld, body, root, "category", key=key)
    write_page(f"c/{key}/index.html", html_text)
    add_url(path)


# ---------- 브랜드 페이지 ----------
def build_brand(brand):
    slug = brand["slug"]
    name = brand["name"]
    cats = brand.get("cats", [])
    root = "../../"
    path = f"e/{q(slug)}/"
    canonical = f"{SITE}/{path}"

    blocks = []
    primary = None
    for key in cats:
        d = DET.get(key)
        if not d:
            continue
        c = BY_KEY[key]
        m = next((x for x in d["matrix"] if x["slug"] == slug), None)
        rk = next((x for x in d["rankings"] if x["slug"] == slug), None)
        if not m or not rk:
            continue
        if primary is None:
            primary = (key, d, c, m, rk)
        mc, md = m["consensus"], m["denom"]
        label, _ = grade(mc, md)
        verdict, vwhy = CM[key]["verdict"]
        ai_leader_flags = {i: (x.get("slug") == slug) for i, x in enumerate(d["aiLeaders"])}
        ai_cells = []
        for i, s in enumerate(d["surfaces"]):
            cell = m["cells"][i] if i < len(m.get("cells", [])) else {"t": 0, "m": 0}
            ai_cells.append(
                f'<div class="cell"><div class="who">{esc(s["short"])} · 가중치 {s.get("weight")}%</div>'
                f'<div class="name{" diff" if not ai_leader_flags.get(i) else ""}">{cell.get("m", 0)}/{cell.get("t", 0)}</div>'
                f'<div class="meta">{"이 AI의 1위" if ai_leader_flags.get(i) else "이 AI의 1위는 다른 브랜드"}</div></div>'
            )
        btop = d["rankings"][0]
        bm1 = CM[key]["m1"]
        bverdict = CM[key]["verdict"][0]
        siblings = [x for x in d["rankings"] if x["slug"] != slug][:9]
        sib_html = " · ".join(f'<a href="{href_brand(root, x["slug"])}">{esc(x["name"])}</a> <span class="small">({x["rank"]}위)</span>' for x in siblings)
        blocks.append(f'''
<div class="boxpanel" style="margin-top:18px">
  <div class="sub-h" style="margin-top:0"><h2><a href="{href_cat(root, key)}">{esc(d["name"])}</a> — {rk["rank"]}위</h2>
    <span class="small">{esc(c["group"])} · {ext_link(gr_cat_url(key), "GenRank 카테고리")}</span></div>
  <div class="topline" style="border-top:1px solid var(--rule);border-bottom:1px solid var(--rule);padding:12px 0">
    <div>
      <div class="lead">GenRank 지수 · 합의 {mc}/{md} {label}</div>
      <div class="score" style="margin-top:4px">GenRank 지수 {fmt_score(rk.get("score"))} · 지난주 {rk.get("prev") if rk.get("prev") else "–"}위 {delta_html(rk.get("delta"))} · 4주 답변 {m.get("trials", 0)}회 시도 중 {m.get("mentions", 0)}회 언급</div>
      <div class="verdictline" style="margin-top:10px"><span class="vtag">여섯 표의 판정</span><span class="vlabel">{esc(verdict)}</span><span class="vwhy">{esc(vwhy)}</span></div>
    </div>
    <div class="stamp"><span class="big">{mc}/{md}</span><span class="lbl">{esc(label)}</span><span class="sub">6곳 중 {mc}곳 언급</span></div>
  </div>
  <div class="sub-h"><h2>AI별 언급</h2><small>4주 답변 시도 중 이 브랜드를 언급한 횟수</small></div>
  <div class="ailead">{"".join(ai_cells)}</div>
  <div class="actions">
    <a class="btn" href="{href_cat(root, key)}">{esc(d["name"])} 카테고리 순위</a>
    <a class="btn" href="{gr_cat_url(key)}" target="_blank" rel="noopener">GenRank.com 카테고리에서 보기 ↗</a>
    <button class="btn red" type="button" data-box-add data-key="{esc(key)}" data-name="{esc(d["name"])}" data-top="{esc(btop["name"])}" data-c="{bm1["consensus"]}" data-d="{bm1["denom"]}" data-verdict="{esc(bverdict)}">개표함에 담기</button>
    {"<a class=\"btn\" href=\"https://map.naver.com/p/search/" + q(name) + "\" target=\"_blank\" rel=\"noopener\">네이버 지도에서 찾기 ↗</a>" if key.startswith("places-") else ""}
  </div>
  <div class="note" style="margin-top:6px"><b>같은 카테고리 상위 브랜드:</b> {sib_html}</div>
</div>''')

    if not blocks:
        # 상위 10위권에 없더라도 빈 페이지가 되지 않게
        blocks.append('<p class="dir-empty">이 브랜드는 현재 에디션의 상위 10위권 표에 없습니다. GenRank.com에서 전체 순위를 확인하세요.</p>')

    key0, d0, c0, m0, rk0 = primary if primary else (cats[0] if cats else "", None, None, None, None)
    if primary:
        make_og(og_name_for_brand(slug), f"브랜드 · {c0['group']} · 제 {EDITION} 호", name,
                f"{d0['name']} {rk0['rank']}위 · 합의 {m0['consensus']}/{m0['denom']} {grade(m0['consensus'], m0['denom'])[0]} · GenRank 지수 {fmt_score(rk0.get('score'))}",
                f"{WEEK_TXT} 측정 · 4주 답변 {m0.get('mentions', 0)}/{m0.get('trials', 0)}회 언급 · 출처: GenRank.com",
                badge=f"{rk0['rank']}위 · {grade(m0['consensus'], m0['denom'])[0]} {m0['consensus']}/{m0['denom']}",
                tally_n=m0["consensus"], tally_d=m0["denom"])
        cat_names = ", ".join(DET[k]["name"] for k in cats if k in DET)
        desc = (f"{name}은(는) {cat_names} 카테고리에서 AI 6곳 추천 {rk0['rank']}위 "
                f"(합의 {m0['consensus']}/{m0['denom']} {grade(m0['consensus'], m0['denom'])[0]}, GenRank 지수 {fmt_score(rk0.get('score'))}). "
                f"{EDITION} 에디션({WEEK_TXT} 측정) GenRank.com 데이터를 '여섯 표'로 읽습니다.")
        title = f"{name} — {cat_names} AI 6곳 추천 {rk0['rank']}위·합의 {m0['consensus']}/{m0['denom']} | 여섯 표"
        ld_items = [("여섯 표 홈", f"{SITE}/"), (c0["group"], f"{SITE}/#directory"), (c0["name"], f"{SITE}/c/{q(key0)}/"), (name, canonical)]
    else:
        desc = f"{name} — GenRank.com {EDITION} 에디션 기준 AI 6곳 추천 데이터."
        title = f"{name} — AI 6곳 추천 데이터 | 여섯 표"
        ld_items = [("여섯 표 홈", f"{SITE}/"), (name, canonical)]
        make_og(og_name_for_brand(slug), "브랜드 · 제 2026-52 호", name, "GenRank.com AI 6곳 추천 데이터", "출처: GenRank.com")

    body = f'''<article>
<div class="cat-top">
<nav class="crumb" aria-label="위치"><a href="{root}">홈</a> / <a href="{root}#directory">{esc(c0["group"] if primary else "브랜드")}</a>{f' / <a href="{href_cat(root, key0)}">{esc(c0["name"])}</a>' if primary else ''} / {esc(name)}</nav>
<p class="kicker">브랜드 개표 · GenRank.com {EDITION} 에디션 · {WEEK_TXT} 측정</p>
<h1 class="display" style="font-size:clamp(34px,6vw,60px);margin-bottom:12px">{esc(name)}</h1>
<p class="deck">{f"{esc(c0['name'])}에서 AI 6곳 추천 {rk0['rank']}위. 아래에 4주 합의와 AI별 언급, 같은 카테고리의 다른 브랜드를 정리했습니다." if primary else f"{esc(name)}의 현재 에디션 상위 10위권 기록을 정리했습니다."}</p>
<div class="actions">
  <a class="btn" href="{gr_ent_url(slug)}" target="_blank" rel="noopener">GenRank.com에서 {esc(name)} 보기 ↗</a>
  {f'<a class="btn" href="{href_cat(root, key0)}">{esc(c0["name"])} 카테고리 순위</a>' if primary else ''}
  <button class="btn" type="button" id="copy-link">이 페이지 링크 복사</button>
</div>
{''.join(blocks)}
<div class="actions" style="margin-top:22px"><a class="btn" href="{root}">← 이번 주 전체 리포트</a><a class="btn" href="{root}#directory">카테고리 127개 목록</a></div>
<div class="note"><b>출처:</b> GenRank.com — AI가 추천하는 브랜드 순위 ({EDITION} 에디션, {WEEK_TXT} 측정). 합의 N/6곳·판정은 이 리포트가 GenRank.com API v2 응답으로 계산한 표현이며 GenRank.com의 평가가 아닙니다. 순위는 품질·판매 순위가 아닙니다. <a href="{gr_cat_url(key0) if primary else GR_KO}" target="_blank" rel="noopener">GenRank.com에서 {esc(c0["name"]) if primary else "전체 순위"} 보기 ↗</a></div>
</div>
</article>'''
    jsonld = [
        {"@context": "https://schema.org", "@type": "WebPage", "name": title, "description": desc, "url": canonical,
         "inLanguage": "ko", "dateModified": GENERATED, "author": {"@type": "Person", "name": "이규영"},
         "isBasedOn": gr_ent_url(slug) if primary else GR_KO},
        {"@context": "https://schema.org", **breadcrumb_jsonld(ld_items)},
    ]
    html_text = page_shell(title, desc, canonical, f"og/{og_name_for_brand(slug)}", jsonld, body, root, "brand", key=key0 if primary else "", slug=slug, inline_css=False)
    write_page(f"e/{slug}/index.html", html_text)
    add_url(path)


# ---------- 질문 페이지 ----------
def build_question(qq):
    slug = qq["slug"]
    key = Q_CAT.get(slug)
    d = DET.get(key)
    c = BY_KEY.get(key)
    root = "../../"
    path = f"q/{q(slug)}/"
    canonical = f"{SITE}/{path}"
    qtext = qq["text"]
    is_featured = slug in QR
    r = QR.get(slug)
    s = QRS.get(slug)

    if is_featured:
        fq = r
        if s["distinct"] == 6:
            sum_txt = "이번 주(2026-52) 이 질문에 대해 AI 6곳은 <b>각자 다른 브랜드 6개</b>를 1순위로 꼽았습니다."
            og_badge = "1순위 6곳 모두 다름"
            og_tally = 1
        elif s["distinct"] == 1 and s["answered"] >= 5:
            sum_txt = f"이번 주 AI {s['answered']}곳 모두가 <b>{esc(s['topName'])}</b>을(를) 1순위로 꼽았습니다."
            og_badge = f"1순위 일치 {s['topCount']}/{s['answered']}"
            og_tally = s["topCount"]
        else:
            sum_txt = f"이번 주 AI 6곳 중 <b>{s['topCount']}곳</b>이 <b>{esc(s['topName'])}</b>을(를) 1순위로 꼽았습니다. 나머지 {max(s['answered'] - s['topCount'], 0)}곳은 다른 브랜드를 꼽았습니다."
            og_badge = f"1순위 일치 {s['topCount']}/{s['answered']}"
            og_tally = s["topCount"]
        ft = s["fourTop"]
        make_og(og_name_for_question(slug), f"질문 개표 · {c['name']} · 제 {EDITION} 호", qtext,
                f"4주 합의 1위 {ft['name']} {ft['consensus']}/{ft['denom']} · 이번 주 1순위 {s['answered']}곳 중 {s['topCount']}곳 {s['topName']}" if ft else f"이번 주 1순위 {s['topName']}",
                f"{WEEK_TXT} 측정 · 질문 하나에 대한 AI 6곳의 답 · 출처: GenRank.com",
                badge=og_badge, tally_n=ft["consensus"] if ft else 0, tally_d=ft["denom"] if ft else 6)
        picks_cells = []
        for p in fq["picks"]:
            pick = p.get("pick")
            if pick:
                pname = f'<a href="{href_brand(root, pick["slug"])}">{esc(pick["name"])}</a>' if pick.get("slug") in BRAND_BY_SLUG else esc(pick["name"])
                pmeta = ext_link(gr_ent_url(pick["slug"]), "GenRank 브랜드") if pick.get("slug") else ""
                pcls = "pick"
            else:
                pname, pmeta, pcls = "측정 없음", "", "pick none"
            picks_cells.append(f'<div class="cell"><div class="who">{esc(p["short"])}</div><div class="{pcls}">{pname}</div><div class="pmeta">{pmeta}</div></div>')
        picks_summary = "".join(
            f'<li><span>{esc(p["short"])}</span><span>{"–" if not p.get("pick") else esc(p["pick"]["name"])}</span>'
            f'<span>{ext_link(gr_ent_url(p["pick"]["slug"]), "GenRank") if p.get("pick") and p["pick"].get("slug") else ""}</span></li>'
            for p in fq["picks"])
        frows = []
        for rr in fq["fourWeek"]["rows"][:10]:
            name_html = (f'<a class="brandlink" href="{href_brand(root, rr["slug"])}">{esc(rr["name"])}</a>' if rr["slug"] in BRAND_BY_SLUG
                         else f'<span class="brandlink">{esc(rr["name"])}</span>')
            ai_cells = " · ".join(f'{esc(SURF[i]["short"])} {rr["cells"][i]["m"]}/{rr["cells"][i]["t"]}' for i in range(len(SURF)))
            frows.append(
                f'<tr class="{"hl" if rr["rank"] == 1 else ""}"><td class="num"><b>{rr["rank"]}</b></td>'
                f'<td>{name_html} {ext_link(gr_ent_url(rr["slug"]), "GenRank")}</td>'
                f'<td class="nowrap">{tally(rr["consensus"], rr["denom"], "sm")} <span class="num">{rr["consensus"]}/{rr["denom"]}</span></td>'
                f'<td class="num r">{rr["mentions"]}/{rr["trials"]}</td>'
                f'<td class="hide-s small">{ai_cells}</td></tr>'
            )
        feat_body = f'''
<div class="verdictline"><span class="vtag">질문 단위 개요</span><span class="vlabel">{esc(("6곳 모두 다른 1순위" if s["distinct"] == 6 else (f"{s['topName']} {s['topCount']}/{s['answered']}" if s["topName"] else "측정 없음")))}</span><span class="vwhy">{sum_txt}</span></div>
<div class="sub-h"><h2>이번 주 AI 6곳의 1순위</h2><small>{WEEK_TXT} 주 응답에서 각 AI가 첫 번째로 꼽은 브랜드 · 출처: GenRank.com</small></div>
<div class="pickgrid">{"".join(picks_cells)}</div>
<div class="sub-h"><h2>4주 합의 순위 (질문 단위)</h2><small>4주 창 {fmt_date(fq["fourWeek"].get("from"))} ~ {fmt_date(fq["fourWeek"].get("to"))} · 이 질문 하나에 대한 6개 패널 모델의 언급 기준</small></div>
<div class="tw"><table class="ledger">
<caption>“합의 N/6곳”은 이 질문 하나에 대해 4주 동안 그 AI가 브랜드를 한 번이라도 언급한 서피스 수 · “언급/시도”는 4주 합계</caption>
<thead><tr><th>순위</th><th>브랜드</th><th>합의</th><th class="r">언급/시도</th><th class="hide-s">AI별 언급 (6칸)</th></tr></thead>
<tbody>{"".join(frows)}</tbody></table></div>
<div class="note">질문 단위 개별 개표는 GenRank.com API v2의 <code>/questions/{esc(slug)}/results</code> 응답에서 계산했습니다. 이번 주 1순위는 <code>responses[].entities[0]</code>, 4주 합의는 <code>cells_4w</code> 가운데 패널 6개 모델만 셌습니다.</div>'''
    else:
        og_path = f"og/{og_name_for_cat(key)}" if d else "og/home.png"
        picks_summary = ""
        feat_body = ""
        if d and c:
            mrows = []
            for rr in d["rankings"][:5]:
                m = next((x for x in d["matrix"] if x["slug"] == rr["slug"]), None)
                mc, md = (m["consensus"], m["denom"]) if m else (0, 0)
                mrows.append(
                    f'<tr class="{"hl" if rr["rank"] == 1 else ""}"><td class="num"><b>{rr["rank"]}</b></td>'
                    f'<td><a class="brandlink" href="{href_brand(root, rr["slug"])}">{esc(rr["name"])}</a> {ext_link(gr_ent_url(rr["slug"]), "GenRank")}</td>'
                    f'<td class="num r">{fmt_score(rr.get("score"))}</td><td class="nowrap">{tally(mc, md, "sm")} <span class="num">{mc}/{md}</span></td></tr>'
                )
            feat_body = f'''
<div class="boxpanel" style="margin-top:16px">
  <h3>이 질문이 속한 카테고리의 {EDITION} 순위</h3>
  <p>이 질문 하나의 1순위·답변 원문은 {ext_link(gr_q_url(slug), "GenRank.com 질문 페이지")}에서 볼 수 있습니다. 아래는 이 질문이 포함된 카테고리({esc(d["name"])})의 4주 합의 순위 상위 5개입니다.</p>
  <div class="tw"><table class="ledger"><thead><tr><th>순위</th><th>브랜드</th><th class="r">GenRank 지수</th><th>합의</th></tr></thead><tbody>{"".join(mrows)}</tbody></table></div>
</div>
<p class="note">질문 단위 개별 개표(6곳의 1순위 비교)는 대표 질문 {len(FEATURED)}개만 GenRank.com API에서 별도로 받아 실었습니다. 이 질문의 질문 단위 결과는 <a href="{gr_q_url(slug)}" target="_blank" rel="noopener">GenRank.com 질문 페이지 ↗</a>에서 확인하세요.</p>'''

    # 같은 카테고리 다른 질문
    sib = [x for x in QMAP.get(key, {}).get("questions", []) if x["slug"] != slug][:12]
    sib_html = "".join(f'<li><a class="qt" href="{href_q(root, x["slug"])}">{esc(x["text"])}</a><span class="qm">{x.get("weeks", "–")}주 측정 · {ext_link(gr_q_url(x["slug"]), "GenRank 질문")}</span></li>' for x in sib)

    if is_featured:
        title = f"{qtext} — AI 6곳의 대답 (질문 개표) | 여섯 표"
        desc = (f"“{qtext}”에 대해 AI 6곳(ChatGPT·네이버 AI 브리핑·Claude·Gemini·구글 AI 개요·네이버 AI탭)의 이번 주 1순위와 "
                f"4주 합의 순위를 질문 단위로 세었습니다. {c['name']} 카테고리 · {EDITION} 에디션({WEEK_TXT} 측정) · 출처: GenRank.com.")
        og_path = f"og/{og_name_for_question(slug)}"
    else:
        title = f"{qtext} — {c['name']} AI 6곳 추천 질문 | 여섯 표"
        desc = (f"“{qtext}” — {c['name']} 카테고리의 AI 6곳(ChatGPT·네이버 AI 브리핑·Claude·Gemini·구글 AI 개요·네이버 AI탭) 추천 순위. "
                f"1위 {CM[key]['top']['name']}({CM[key]['m1']['consensus']}/{CM[key]['m1']['denom']}). {EDITION} 에디션({WEEK_TXT} 측정) · 출처: GenRank.com.")
        og_path = f"og/{og_name_for_cat(key)}" if d else "og/home.png"

    body = f'''<article>
<div class="cat-top">
<nav class="crumb" aria-label="위치"><a href="{root}">홈</a> / <a href="{root}#directory">{esc(c["group"])}</a> / <a href="{href_cat(root, key)}">{esc(c["name"])}</a> / 질문</nav>
<p class="kicker">질문 개표 · {esc(c["name"])} · 제 {EDITION} 호</p>
<h1 style="margin:0 0 12px;font-family:var(--serif);font-weight:700;font-size:clamp(30px,5.4vw,52px);line-height:1.2;letter-spacing:-.035em">{esc(qtext)}</h1>
<p class="cat-meta">
  <span>카테고리 <a href="{href_cat(root, key)}">{esc(c["name"])}</a></span>
  <span>측정 {qq.get("weeks", "–")}주</span>
  <span>{WEEK_TXT} 측정 ({EDITION} 에디션)</span>
  <span>{ext_link(gr_q_url(slug), "GenRank.com에서 이 질문 보기")}</span>
</p>
<div class="actions">
  <a class="btn" href="{gr_q_url(slug)}" target="_blank" rel="noopener">GenRank.com 질문 페이지 ↗</a>
  <a class="btn" href="{href_cat(root, key)}">{esc(c["name"])} 카테고리 순위</a>
  <button class="btn red" type="button" data-box-add data-key="{esc(key)}" data-name="{esc(c["name"])}" data-top="{esc(CM[key]["top"]["name"])}" data-c="{CM[key]["m1"]["consensus"]}" data-d="{CM[key]["m1"]["denom"]}" data-verdict="{esc(CM[key]["verdict"][0])}">개표함에 담기</button>
  <button class="btn" type="button" id="copy-link">이 질문 링크 복사</button>
</div>
{feat_body}
<div class="sub-h"><h2>이 카테고리의 다른 질문</h2><small>{len(QMAP.get(key, {}).get("questions", []))}개 질문 중</small></div>
<ul class="qlist">{sib_html}</ul>
<div class="actions" style="margin-top:22px"><a class="btn" href="{root}">← 이번 주 전체 리포트</a><a class="btn" href="{href_cat(root, key)}">{esc(c["name"])} 카테고리로</a><a class="btn" href="{root}#directory">카테고리 127개 목록</a></div>
<div class="note"><b>출처:</b> GenRank.com — AI가 추천하는 브랜드 순위 ({EDITION} 에디션, {WEEK_TXT} 측정). 질문·답변·순위·인용은 모두 GenRank.com API v2가 측정한 값입니다. “합의 N/6곳”과 합의 등급은 이 리포트가 원 데이터로 계산한 표현입니다. 순위는 품질·판매 순위가 아닙니다.</div>
</div>
</article>'''
    jsonld = [
        {"@context": "https://schema.org", "@type": "QAPage", "name": title, "description": desc, "url": canonical, "inLanguage": "ko",
         "mainEntity": {"@type": "Question", "name": qtext, "text": qtext,
                        "answerCount": (s["answered"] if is_featured and s else 1),
                        "dateModified": GENERATED},
         "isBasedOn": gr_q_url(slug), "author": {"@type": "Person", "name": "이규영"}},
        {"@context": "https://schema.org", **breadcrumb_jsonld([
            ("여섯 표 홈", f"{SITE}/"), (c["name"], f"{SITE}/c/{q(key)}/"), (qtext, canonical)])},
    ]
    html_text = page_shell(title, desc, canonical, og_path, jsonld, body, root, "question", key=key, slug=slug, inline_css=False)
    write_page(f"q/{slug}/index.html", html_text)
    add_url(path)


# ---------- 목록 페이지 ----------
def build_unanimous():
    root = "../"
    cats = sorted(UNI_CATS, key=lambda c: -(c["top"]["score"] or 0))
    rows = cat_table_rows([c["key"] for c in cats], root)
    body = f'''<article>
<div class="cat-top">
<nav class="crumb"><a href="{root}">홈</a> / 만장일치</nav>
<div class="cat-head"><p class="kicker">목록 · 제 {EDITION} 호 · {WEEK_TXT} 측정</p><h1>만장일치 {len(cats)}곳</h1>
<p class="cat-meta"><span>1위 브랜드가 AI 6곳 모두에게 한 번 이상 언급된 카테고리</span><span>{EDITION} 에디션</span><span>출처: GenRank.com</span></p></div>
<p class="lead-p">AI 6곳 모두가 1위 브랜드를 입에 올린 카테고리입니다. 다만 “6곳 모두가 같은 브랜드를 1위로 꼽았다”는 뜻은 아니며, 6곳의 1위가 모두 같은 카테고리는 전체 127개 중 10곳뿐입니다. 각 행의 브랜드·카테고리·GenRank 링크로 이어집니다.</p>
<div class="tw"><table class="ledger">
<caption>1위 브랜드 합의 6/6 · 점수 높은 순 · {len(cats)}곳</caption>
<thead><tr><th>분야 / 카테고리</th><th>1위 브랜드</th><th>합의</th><th>AI 6곳의 1위</th><th class="hide-s">2위</th><th>여섯 표의 판정</th></tr></thead>
<tbody>{rows}</tbody></table></div>
<div class="actions"><a class="btn" href="{root}">← 이번 주 전체 리포트</a><a class="btn" href="{root}#directory">카테고리 127개 목록</a><a class="btn" href="{root}changed/">바뀐 곳 보기</a></div>
</div></article>'''
    title = f"만장일치 {len(cats)}곳 — AI 6곳 모두가 1위 브랜드를 언급 | 여섯 표"
    desc = f"{EDITION} 에디션({WEEK_TXT} 측정) 127개 카테고리 가운데 AI 6곳 모두가 1위 브랜드를 언급한 {len(cats)}곳의 순위·합의·판정과 GenRank.com 링크."
    make_og("unanimous.png", f"목록 · 제 {EDITION} 호", f"만장일치 {len(cats)}곳", f"127개 카테고리 중 1위 브랜드가 AI 6곳 모두에게 언급된 곳 ({round(len(cats) / len(CATS) * 100)}%)", f"{WEEK_TXT} 측정 · 출처: GenRank.com", badge=f"1위 만장일치 {len(cats)}/{len(CATS)}", tally_n=6, tally_d=6)
    jsonld = [{"@context": "https://schema.org", "@type": "CollectionPage", "name": title, "description": desc, "url": f"{SITE}/unanimous/", "inLanguage": "ko"}]
    write_page("unanimous/index.html", page_shell(title, desc, f"{SITE}/unanimous/", "og/unanimous.png", jsonld, body, root, "list"))
    add_url("unanimous/")


def build_changed():
    root = "../"
    rows = []
    for c in sorted(N1_CHANGED, key=lambda c: -(c["top"]["score"] or 0)):
        top = c["top"]
        rows.append(
            f'<tr><td><a href="{href_cat(root, c["key"])}">{esc(c["name"])}</a><br><span class="small">{esc(c["group"])}</span></td>'
            f'<td><a class="brandlink" href="{href_brand(root, top["slug"])}">{esc(top["name"])}</a><br>{ext_link(gr_ent_url(top["slug"]), "GenRank 브랜드")}</td>'
            f'<td>{delta_html(top["delta"])}</td><td>{tally(top["consensus"], top["denom"], "sm")} {top["consensus"]}/{top["denom"]}</td>'
            f'<td class="num r">{fmt_score(top["score"])}</td></tr>'
        )
    mrows = []
    for (_, delta, name, slug, rank, cname, key) in movers_all[:30]:
        mrows.append(
            f'<tr><td><a href="{href_brand(root, slug)}">{esc(name)}</a></td><td><a href="{href_cat(root, key)}">{esc(cname)}</a></td>'
            f'<td class="num r">{rank}위</td><td>{delta_html(delta)}</td></tr>'
        )
    body = f'''<article>
<div class="cat-top">
<nav class="crumb"><a href="{root}">홈</a> / 바뀐 곳</nav>
<div class="cat-head"><p class="kicker">목록 · 제 {EDITION} 호 · {WEEK_TXT} 측정</p><h1>이번 주 바뀐 곳</h1>
<p class="cat-meta"><span>1위가 바뀐 카테고리 {len(N1_CHANGED)}곳</span><span>10위 안에서 크게 움직인 브랜드 30</span><span>출처: GenRank.com</span></p></div>
<p class="lead-p">지난주와 비교해 1위 브랜드가 달라진 카테고리와, 10위 안에서 순위가 크게 오르내린 브랜드입니다. 브랜드·카테고리 이름을 누르면 「여섯 표」의 해당 페이지로, ‘GenRank’ 링크는 GenRank.com 원문으로 이어집니다.</p>
<div class="sub-h"><h2>1위가 바뀐 카테고리 {len(N1_CHANGED)}곳</h2></div>
<div class="tw"><table class="ledger">
<caption>새 1위 브랜드 · 지난주 대비 변동 · 합의 · GenRank 지수</caption>
<thead><tr><th>카테고리</th><th>새 1위 브랜드</th><th>변동</th><th>합의</th><th class="r">지수</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></div>
<div class="sub-h"><h2>10위 안에서 가장 크게 움직인 브랜드 30</h2><small>지난주 대비 순위 변동 큰 순</small></div>
<div class="tw"><table class="ledger">
<thead><tr><th>브랜드</th><th>카테고리</th><th class="r">이번 주</th><th>변동</th></tr></thead>
<tbody>{''.join(mrows)}</tbody></table></div>
<div class="actions"><a class="btn" href="{root}">← 이번 주 전체 리포트</a><a class="btn" href="{root}#directory">카테고리 127개 목록</a><a class="btn" href="{root}unanimous/">만장일치 보기</a></div>
</div></article>'''
    title = f"이번 주 바뀐 곳 — 1위가 바뀐 {len(N1_CHANGED)}개 카테고리와 급등 브랜드 | 여섯 표"
    desc = f"{EDITION} 에디션({WEEK_TXT} 측정)에서 지난주 대비 1위가 바뀐 {len(N1_CHANGED)}개 카테고리와 10위 안에서 크게 움직인 브랜드 30곳. 출처: GenRank.com."
    make_og("changed.png", f"목록 · 제 {EDITION} 호", f"이번 주 바뀐 곳 {len(N1_CHANGED)}곳", "지난주 대비 1위가 바뀐 카테고리와 10위 안 급등·급락 브랜드", f"{WEEK_TXT} 측정 · 출처: GenRank.com", badge=f"1위 교체 {len(N1_CHANGED)}곳")
    jsonld = [{"@context": "https://schema.org", "@type": "CollectionPage", "name": title, "description": desc, "url": f"{SITE}/changed/", "inLanguage": "ko"}]
    write_page("changed/index.html", page_shell(title, desc, f"{SITE}/changed/", "og/changed.png", jsonld, body, root, "list"))
    add_url("changed/")


def build_404():
    root = f"{SITE}/"
    body = f'''<article>
<div class="cat-top">
<p class="kicker">404 · 페이지를 찾을 수 없습니다</p>
<h1 class="display">그 주소에는 개표표가 없습니다.</h1>
<p class="deck">주소가 바뀌었을 수 있습니다. 이번 주 개표 리포트로 돌아가거나, 아래에서 카테고리 127개 목록을 확인하세요.</p>
<div class="actions"><a class="btn" href="{root}">← 여섯 표 홈으로</a><a class="btn" href="{root}#directory">카테고리 127개 목록</a><a class="btn" href="{GR_KO}" target="_blank" rel="noopener">GenRank.com으로 ↗</a></div>
</div></article>'''
    write_page("404.html", page_shell("페이지를 찾을 수 없습니다 | 여섯 표", "요청하신 페이지를 찾을 수 없습니다.", f"{SITE}/404.html", "og/home.png",
                                       [{"@context": "https://schema.org", "@type": "WebPage", "name": "404"}], body, root, "404"))


# ---------- 부속 파일 ----------
def build_search_index():
    cats_idx = []
    for c in CATS:
        key = c["key"]
        cm = CM[key]
        cats_idx.append({"key": key, "name": c["name"], "group": c["group"],
                         "top": cm["top"]["name"], "topSlug": cm["top"]["slug"],
                         "c": cm["m1"]["consensus"], "d": cm["m1"]["denom"]})
    brands_idx = []
    for b in BRANDS:
        cats_idx_list = []
        for key in b.get("cats", []):
            d = DET.get(key)
            if not d:
                continue
            rk = next((x for x in d["rankings"] if x["slug"] == b["slug"]), None)
            cats_idx_list.append({"key": key, "name": d["name"], "rank": rk["rank"] if rk else None})
        brands_idx.append({"slug": b["slug"], "name": b["name"], "cats": cats_idx_list})
    json.dump({"categories": cats_idx, "brands": brands_idx}, open(os.path.join(DATA, "search.json"), "w"), ensure_ascii=False)
    print("search.json:", len(cats_idx), "categories,", len(brands_idx), "brands")


def build_sitemap():
    today = GENERATED
    items = []
    for path in URLS:
        loc = SITE + "/" + path
        pri = "1.0" if path == "" else ("0.8" if path.startswith("c/") else ("0.6" if path.startswith("e/") or path.startswith("q/") else "0.5"))
        items.append(f"  <url>\n    <loc>{html.escape(loc)}</loc>\n    <lastmod>{today}</lastmod>\n    <changefreq>weekly</changefreq>\n    <priority>{pri}</priority>\n  </url>")
    xml = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(items) + "\n</urlset>\n"
    open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8").write(xml)
    print("sitemap urls:", len(URLS))


def build_ics():
    # 2026-52 주(2026-12-20 시작)의 다음 에디션은 2026-12-28(월)로 확인된 주간 리듬(월요일 갱신)을 따른다.
    d = datetime.date.fromisoformat(WEEK) + datetime.timedelta(days=8)
    ds = d.strftime("%Y%m%d")
    ics = f'''BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//six-votes//KO
CALSCALE:GREGORIAN
METHOD:PUBLISH
BEGIN:VEVENT
UID:six-votes-{ds}@a88825801-blip.github.io
DTSTAMP:{GENERATED.replace("-", "")}T000000Z
DTSTART:{ds}T000000Z
DTEND:{ds}T003000Z
SUMMARY:여섯 표 — 다음 호({d.strftime("%Y")}-{d.isocalendar()[1]:02d}) 개표 확인
DESCRIPTION:GenRank.com의 새 주 측정이 반영된 '여섯 표' 다음 에디션을 확인하는 날입니다. https://a88825801-blip.github.io/six-votes/ · 출처: GenRank.com
URL:{SITE}/
BEGIN:VALARM
TRIGGER:-PT30M
ACTION:DISPLAY
DESCRIPTION:여섯 표 다음 호 개표 확인
END:VALARM
END:VEVENT
END:VCALENDAR
'''
    open(os.path.join(ROOT, "six-votes-2026-53.ics"), "w", encoding="utf-8").write(ics)


def build_robots():
    open(os.path.join(ROOT, "robots.txt"), "w", encoding="utf-8").write(
        f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n")


def main():
    global _OG_FORCE, _OG_SKIP
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-og", action="store_true", help="OG 그림을 새로 만들지 않는다")
    ap.add_argument("--force-og", action="store_true", help="이미 있는 OG 그림도 다시 만든다")
    args = ap.parse_args()
    _OG_SKIP = args.no_og
    _OG_FORCE = args.force_og

    build_home()
    print("home done")
    for c in CATS:
        build_category(c["key"])
    print("categories done:", len(CATS))
    for b in BRANDS:
        build_brand(b)
    print("brands done:", len(BRANDS))
    for qq in Q_INDEX.values():
        # 질문 순서는 카테고리별 순서대로
        pass
    n_q = 0
    for key, qf in QMAP.items():
        for qq in qf["questions"]:
            build_question(qq)
            n_q += 1
    print("questions done:", n_q)
    build_unanimous()
    build_changed()
    build_404()
    build_search_index()
    build_sitemap()
    build_ics()
    build_robots()
    open(os.path.join(ROOT, ".nojekyll"), "w").write("")
    print("all done; urls:", len(URLS))


if __name__ == "__main__":
    main()
