#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""GenRank API v2 원본 응답(../appdata)을 「여섯 표」 앱이 쓰는 가벼운 JSON으로 변환한다.

입력:  ../appdata/<category-key>.json  (scripts/fetch_data.py 가 저장)
출력:  data/index.json, data/c/<category-key>.json
실행:  python3 scripts/build_data.py [--src ../appdata] [--out data]
"""
import os, sys, json, argparse, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

# 표면(서피스) 표시 이름·색 — GenRank 공개 페이지의 한국어 이름을 따른다.
SURF_META = {
    "openai/gpt-6-luna": dict(name="ChatGPT", short="ChatGPT", color="#10A37F"),
    "serpapi/naver-ai-overview": dict(name="네이버 AI 브리핑", short="네이버 브리핑", color="#03C75A"),
    "anthropic/claude-haiku-5.5": dict(name="Claude", short="Claude", color="#D97757"),
    "google/gemini-3.5-flash-lite": dict(name="Gemini", short="Gemini", color="#6C8CFF"),
    "serpapi/google-ai-overview": dict(name="구글 AI 개요", short="구글 개요", color="#F5B301"),
    "serpapi/naver-ai-mode": dict(name="네이버 AI탭", short="네이버 AI탭", color="#A78BFA"),
}

GROUPS = [
    ("음식·외식", ["products-food-", "places-dining-"]),
    ("가전·전자", ["products-electronics-", "products-home-appliances", "products-home-vacuums",
                 "products-home-air", "products-home-coffee-machines", "products-home-mattresses"]),
    ("뷰티·패션", ["products-beauty-", "products-fashion-"]),
    ("홈·리빙", ["products-home-"]),
    ("육아·반려", ["products-baby-", "products-pets-"]),
    ("건강·운동", ["products-health-", "products-sports-"]),
    ("차량", ["products-vehicles-"]),
    ("생활 서비스", ["services-"]),
    ("여행·장소", ["places-"]),
    ("문화·콘텐츠", ["content-"]),
    ("앱·소프트웨어", ["software-"]),
]


def group_of(key):
    for g, prefixes in GROUPS:
        for p in prefixes:
            if key.startswith(p):
                return g
    return "기타"


def pct(x):
    return round(x * 100, 1) if x is not None else None


def build_category(key, raw):
    m = raw["matrix"]
    h = raw["history"]
    c = raw["citations"]

    cat = m.get("category") or {}
    name = cat.get("name_ko") or h.get("category", {}).get("name_ko") or key

    surf_ids = [s["model_id"] for s in m.get("surfaces", [])]
    surfaces = []
    for s in m.get("surfaces", []):
        sm = SURF_META.get(s["model_id"], {})
        surfaces.append(dict(
            id=s["model_id"], name=sm.get("name", s["name"]), short=sm.get("short", s["name"]),
            color=sm.get("color", "#888888"), weight=s.get("weight"), role=s.get("role"),
        ))

    rows = []
    for r in m.get("rows", []):
        cells = r.get("cells", [])
        denom = sum(1 for _, cell in zip(surf_ids, cells) if cell.get("trials", 0) > 0)
        consensus = sum(1 for _, cell in zip(surf_ids, cells) if cell.get("trials", 0) > 0 and cell.get("mentions", 0) > 0)
        trials = r.get("total", {}).get("trials") or sum(cell.get("trials", 0) for cell in cells)
        mentions = r.get("total", {}).get("mentions") or sum(cell.get("mentions", 0) for cell in cells)
        rows.append(dict(
            slug=r["slug"], name=r["name"], rank=r.get("rank"),
            cells=[dict(t=cell.get("trials", 0), m=cell.get("mentions", 0)) for cell in cells],
            consensus=consensus, denom=denom, trials=trials, mentions=mentions,
            rate=pct(mentions / trials) if trials else None,
        ))

    # AI 서비스별 1위 (그 표면에서 가장 많이 언급된 브랜드)
    ai_leaders = []
    for si, sid in enumerate(surf_ids):
        best = None
        for row in rows:
            cell = row["cells"][si] if si < len(row["cells"]) else None
            if not cell or cell["t"] <= 0:
                continue
            val = (cell["m"], -1 * (row["rank"] or 999))
            if best is None or val > best[0]:
                best = (val, row, cell)
        if best and best[2]["m"] > 0:
            ai_leaders.append(dict(
                surface=si, name=surfaces[si]["name"], short=surfaces[si]["short"], color=surfaces[si]["color"],
                brand=best[1]["name"], slug=best[1]["slug"], mentions=best[2]["m"], trials=best[2]["t"],
                starts=best[1]["rank"],
            ))
        else:
            ai_leaders.append(dict(surface=si, name=surfaces[si]["name"], short=surfaces[si]["short"],
                                   color=surfaces[si]["color"], brand=None, slug=None, mentions=0, trials=0, starts=None))

    # 순위·추이 (history)
    weeks = [w["week_start"] for w in h.get("weeks", [])]
    latest = weeks[-1] if weeks else None
    prev = weeks[-2] if len(weeks) > 1 else None
    ent = {e["id"]: e for e in h.get("entities", [])}
    pts = {}
    for p in h.get("points", []):
        pts.setdefault(p["entity_id"], {})[p["week_start"]] = dict(rank=p.get("rank"), score=p.get("score"))

    def current_rank(e):
        cr = e.get("current_rank")
        return cr if cr is not None else 999

    ents_sorted = sorted(h.get("entities", []), key=current_rank)[:10]
    rankings = []
    for e in ents_sorted:
        p = pts.get(e["id"], {})
        cur = p.get(latest, {})
        prv = p.get(prev, {}) if prev else {}
        rank = cur.get("rank") or e.get("current_rank")
        prev_rank = prv.get("rank")
        delta = (prev_rank - rank) if (prev_rank and rank) else None
        rankings.append(dict(
            slug=e["slug"], name=e["name"], rank=rank, score=round(cur.get("score", 0), 1) if cur.get("score") is not None else None,
            prev=prev_rank, delta=delta,
        ))

    # 8주 추이 (상위 5개)
    last_weeks = weeks[-8:]
    series = []
    by_slug_id = {e["slug"]: e["id"] for e in h.get("entities", [])}
    for r in sorted(rankings, key=lambda x: x["rank"] or 999)[:5]:
        eid = by_slug_id.get(r["slug"])
        p = pts.get(eid, {})
        series.append(dict(slug=r["slug"], name=r["name"],
                           pts=[(p.get(w, {}).get("rank") if w in p else None) for w in last_weeks]))

    # 인용 출처
    types_total = {}
    for t in c.get("types", []):
        s = sum(bm.get("responses", 0) for bm in t.get("by_model", []))
        types_total[t["type"]] = types_total.get(t["type"], 0) + s
    grand = sum(types_total.values()) or 1
    type_names = {"portal": "포털·블로그", "social": "소셜", "community": "커뮤니티", "directory": "디렉터리",
                  "shopping": "쇼핑", "media": "언론", "reference": "백과·참고", "public": "공공", "other": "기타"}
    types = [dict(type=k, label=type_names.get(k, k), share=pct(v / grand), n=v)
             for k, v in sorted(types_total.items(), key=lambda kv: -kv[1]) if v > 0]
    domains = [dict(domain=d["domain"], type=d.get("type"), typeLabel=type_names.get(d.get("type"), d.get("type")),
                    responses=d.get("responses", 0), models=d.get("models", 0)) for d in c.get("domains", [])[:8]]

    top = rows[0] if rows else None
    return dict(
        key=key, name=name, group=group_of(key),
        weekStart=m.get("window", {}).get("to_week") or latest,
        window=m.get("window", {}),
        surfaces=surfaces,
        rankings=rankings,
        matrix=[dict(slug=r["slug"], name=r["name"], rank=r["rank"], consensus=r["consensus"], denom=r["denom"],
                     trials=r["trials"], mentions=r["mentions"], rate=r["rate"], cells=r["cells"]) for r in rows],
        aiLeaders=ai_leaders,
        history=dict(weeks=last_weeks, series=series),
        citations=dict(week=c.get("week_start"), types=types, domains=domains),
        top=dict(slug=top["slug"], name=top["name"], score=(rankings[0]["score"] if rankings else None),
                 consensus=top["consensus"], denom=top["denom"],
                 delta=(rankings[0]["delta"] if rankings else None)) if top else None,
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=os.path.join(ROOT, "..", "appdata"))
    ap.add_argument("--out", default=os.path.join(ROOT, "data"))
    args = ap.parse_args()

    src = os.path.abspath(args.src)
    out = os.path.abspath(args.out)
    os.makedirs(os.path.join(out, "c"), exist_ok=True)

    files = sorted(f for f in os.listdir(src) if f.endswith(".json"))
    cats = []
    brands = {}
    for fn in files:
        key = fn[:-5]
        raw = json.load(open(os.path.join(src, fn)))
        if not (raw.get("matrix") and raw.get("history") and raw.get("citations")):
            continue
        try:
            d = build_category(key, raw)
        except Exception as e:
            print("skip", key, e)
            continue
        json.dump(d, open(os.path.join(out, "c", key + ".json"), "w"), ensure_ascii=False)

        leaders = [x["brand"] for x in d["aiLeaders"] if x["brand"]]
        distinct = len(set(leaders))
        top = d["top"] or {}
        # 이번 주 1위 변동 / 급등락
        r1 = d["rankings"][0] if d["rankings"] else None
        prev1 = next((r["prev"] for r in d["rankings"] if r["rank"] == 1), None)
        n1_changed = bool(r1 and r1.get("delta") not in (None, 0))
        movers = []
        for r in d["rankings"][:10]:
            if r.get("delta") is not None and abs(r["delta"]) >= 2:
                movers.append(dict(slug=r["slug"], name=r["name"], rank=r["rank"], delta=r["delta"]))

        cats.append(dict(
            key=key, name=d["name"], group=d["group"],
            top=top, distinctLeaders=distinct,
            n1Changed=n1_changed, movers=movers,
            consensusCount=d["matrix"][0]["consensus"] if d["matrix"] else 0,
            consensusDenom=d["matrix"][0]["denom"] if d["matrix"] else 6,
            tl=[[r["slug"], r["name"], r["rank"]] for r in d["rankings"][:10]],
            leaders=[[x["short"], x["brand"]] for x in d["aiLeaders"] if x["brand"]],
        ))
        for r in d["rankings"] + d["matrix"]:
            b = brands.setdefault(r["slug"], dict(slug=r["slug"], name=r["name"], cats=[]))
            if key not in b["cats"]:
                b["cats"].append(key)

    cats.sort(key=lambda x: (x["group"], x["name"]))
    week = next((json.load(open(os.path.join(out, "c", f)))["weekStart"] for f in os.listdir(os.path.join(out, "c"))), None)
    edition = None
    if week:
        from datetime import date
        d0 = date.fromisoformat(week)
        start = date(d0.year - 1, 12, 28)
        edition = f"{d0.year}-{(d0 - start).days // 7 + 1:02d}"
    index = dict(
        generated=datetime.date.today().isoformat(),
        source="GenRank.com API v2",
        week=week,
        edition=edition,
        surfaces=[
            dict(id=k, name=v["name"], short=v["short"], color=v["color"]) for k, v in SURF_META.items()
        ],
        categories=cats,
        brands=sorted(brands.values(), key=lambda b: b["name"]),
    )
    json.dump(index, open(os.path.join(out, "index.json"), "w"), ensure_ascii=False)
    total = sum(os.path.getsize(os.path.join(out, "c", f)) for f in os.listdir(os.path.join(out, "c"))) + os.path.getsize(os.path.join(out, "index.json"))
    print(f"built {len(cats)} categories, {len(brands)} brands, total {total/1024:.0f} KB")


if __name__ == "__main__":
    main()
