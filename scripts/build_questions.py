#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""appdata/questions·appdata/question_results → data/q, data/qr, data/featured.json 로 줄인다.

실행: python3 scripts/build_questions.py [--src ../appdata] [--out data]
  data/q/<category-key>.json   질문 슬러그·문장·측정 주수 (카테고리별)
  data/qr/<question-slug>.json 대표 질문의 질문 단위 개표(6곳의 1순위 · 4주 합의)
  data/featured.json           대표 질문 목록 (scripts/featured_questions.json 기준)
"""
import os, sys, json, argparse, collections

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
HERE_SCRIPTS = HERE


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=os.path.join(ROOT, "..", "appdata"))
    ap.add_argument("--out", default=os.path.join(ROOT, "data"))
    args = ap.parse_args()
    src = os.path.abspath(args.src)
    out = os.path.abspath(args.out)
    os.makedirs(os.path.join(out, "q"), exist_ok=True)
    os.makedirs(os.path.join(out, "qr"), exist_ok=True)

    idx = json.load(open(os.path.join(out, "index.json")))
    surfaces = idx["surfaces"]
    surface_ids = [s["id"] for s in surfaces]
    short_by_id = {s["id"]: s["short"] for s in surfaces}
    cats = {c["key"]: c for c in idx["categories"]}
    cat_by_q = {}

    # 1) 질문 목록
    qdir = os.path.join(src, "questions")
    total = 0
    for fn in sorted(os.listdir(qdir)):
        if not fn.endswith(".json"):
            continue
        key = fn[:-5]
        raw = json.load(open(os.path.join(qdir, fn)))
        qs = []
        for q in raw.get("questions", []):
            if not q.get("slug"):
                continue
            qs.append({
                "slug": q["slug"],
                "text": q.get("text") or "",
                "intent": q.get("intent"),
                "weeks": q.get("weeks_measured"),
                "first": q.get("first_measured_week"),
                "score": q.get("rank_score"),
                "status": q.get("status"),
            })
            cat_by_q[q["slug"]] = key
        # 질문 순위 점수 높은 순 → 낮은 순? 원래 API 순서(대표 질문 우선)를 유지한다.
        slim = {"key": key, "name": raw.get("name") or (cats.get(key) or {}).get("name"), "total": raw.get("total") or len(qs), "questions": qs}
        json.dump(slim, open(os.path.join(out, "q", key + ".json"), "w"), ensure_ascii=False)
        total += len(qs)
    print("questions:", total)

    # 2) 대표 질문 결과
    featured_in = json.load(open(os.path.join(HERE_SCRIPTS, "featured_questions.json")))["questions"]
    featured_out = []
    rdir = os.path.join(src, "question_results")
    for item in featured_in:
        slug = item["slug"]
        key = item.get("category") or cat_by_q.get(slug)
        fp = os.path.join(rdir, slug + ".json")
        if not os.path.exists(fp):
            print("skip missing result", slug)
            continue
        raw = json.load(open(fp))
        ent = {e["id"]: {"slug": e.get("slug") or e["id"], "name": e.get("name") or e["id"]} for e in raw.get("entities", [])}
        # 6곳의 이번 주 1순위 (responses[].entities[0])
        picks = {}
        for r in raw.get("responses", []):
            mid = r.get("model_id")
            if mid not in surface_ids:
                continue
            if r.get("status") == "ok" and r.get("entities"):
                e0 = r["entities"][0]
                picks[mid] = {"slug": e0.get("slug"), "name": e0.get("name")}
            else:
                picks[mid] = None
        # 4주 합의 (cells_4w, 6개 패널만)
        by_ent = collections.defaultdict(dict)
        for c in (raw.get("cells_4w") or {}).get("cells", []):
            mid = c.get("model_id")
            if mid not in surface_ids:
                continue
            by_ent[c["entity_id"]][mid] = c
        rows = []
        for eid, mm in by_ent.items():
            e = ent.get(eid, {"slug": eid, "name": eid})
            cells = []
            cons = denom = tm = tt = 0
            for mid in surface_ids:
                c = mm.get(mid)
                if c and c.get("trials", 0) > 0:
                    denom += 1
                    if c.get("mentions", 0) > 0:
                        cons += 1
                    tm += c.get("mentions", 0) or 0
                    tt += c.get("trials", 0) or 0
                    cells.append({"t": c.get("trials", 0), "m": c.get("mentions", 0)})
                else:
                    cells.append({"t": 0, "m": 0})
            if tt == 0:
                continue
            rows.append({"slug": e["slug"], "name": e["name"], "consensus": cons, "denom": denom,
                         "mentions": tm, "trials": tt, "cells": cells})
        rows.sort(key=lambda r: (-r["mentions"], -r["consensus"], r["name"]))
        for i, r in enumerate(rows):
            r["rank"] = i + 1
        top_rows = rows[:15]
        # 요약
        pick_vals = [p["slug"] for p in picks.values() if p]
        cnt = collections.Counter(pick_vals)
        if not pick_vals:
            pick_summary = {"distinct": 0, "top": None, "topCount": 0, "answered": 0}
        else:
            top_slug, top_n = cnt.most_common(1)[0]
            top_name = next((p["name"] for p in picks.values() if p and p["slug"] == top_slug), top_slug)
            pick_summary = {"distinct": len(cnt), "topSlug": top_slug, "topName": top_name, "topCount": top_n, "answered": len(pick_vals)}
        slim = {
            "slug": slug,
            "category": key,
            "text": (raw.get("question") or {}).get("text") or slug,
            "weekStart": raw.get("week_start"),
            "picks": [{"id": mid, "short": short_by_id[mid], "pick": picks.get(mid)} for mid in surface_ids],
            "pickSummary": pick_summary,
            "fourWeek": {"from": (raw.get("cells_4w") or {}).get("from_week"), "to": (raw.get("cells_4w") or {}).get("to_week"), "rows": top_rows},
        }
        json.dump(slim, open(os.path.join(out, "qr", slug + ".json"), "w"), ensure_ascii=False)
        featured_out.append({"slug": slug, "category": key, "text": slim["text"]})
    json.dump({"questions": featured_out}, open(os.path.join(out, "featured.json"), "w"), ensure_ascii=False)
    print("featured results:", len(featured_out))


if __name__ == "__main__":
    main()
