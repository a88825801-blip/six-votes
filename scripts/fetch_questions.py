#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""GenRank.com API v2에서 카테고리별 질문 목록(질문 주소·문장·측정 주수)을 받아 ../appdata/questions/ 에 저장한다.

실행
  export GENRANK_API_KEY=...
  python3 scripts/fetch_questions.py            # 127개 카테고리 질문 메타데이터
  python3 scripts/fetch_questions.py --results data/featured_questions.json   # 대표 질문의 질문 단위 결과
참고: 참가 등록 계정의 API 한도는 분당 30건이라 요청 사이 2.1초를 둔다.
"""
import os, sys, time, json, argparse, urllib.parse, urllib.request, urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BASE = "https://www.genrank.com/api/v2"
API_KEY = os.environ.get("GENRANK_API_KEY", "")


def get_json(path, params):
    url = f"{BASE}{path}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {API_KEY}", "Accept": "application/json"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 429:
                body = e.read().decode("utf-8", "ignore")
                sys.stderr.write(f"429 {path}: {body[:200]} — waiting\n")
                time.sleep(20 + attempt * 15)
                continue
            raise
    raise RuntimeError("429 persists")


def load_meta():
    idx = json.load(open(os.path.join(ROOT, "data", "index.json")))
    return [c["key"] for c in idx["categories"]], {c["key"]: c["name"] for c in idx["categories"]}


def fetch_meta(start, end):
    keys, names = load_meta()
    keys = keys[start:end]
    outdir = os.path.join(ROOT, "..", "appdata", "questions")
    os.makedirs(outdir, exist_ok=True)
    done = skipped = 0
    for i, key in enumerate(keys):
        fp = os.path.join(outdir, key + ".json")
        if os.path.exists(fp):
            try:
                if json.load(open(fp)).get("questions") is not None:
                    skipped += 1
                    continue
            except Exception:
                pass
        d = get_json(f"/categories/{key}/questions", {"language": "ko", "limit": 200})
        slim = {
            "key": key,
            "name": names.get(key),
            "total": d.get("total"),
            "week_start": (d.get("meta") or {}).get("week_start"),
            "questions": [
                {
                    "slug": q.get("slug"),
                    "text": q.get("text"),
                    "intent": q.get("intent"),
                    "status": q.get("status"),
                    "weeks_measured": q.get("weeks_measured"),
                    "first_measured_week": q.get("first_measured_week"),
                    "rank_score": (q.get("rank") or {}).get("score"),
                    "gate": q.get("gate"),
                }
                for q in d.get("questions", [])
            ],
        }
        json.dump(slim, open(fp, "w"), ensure_ascii=False)
        done += 1
        print(f"[{start + i + 1}/{len(load_meta()[0])}] {key}: {len(slim['questions'])} questions", flush=True)
        time.sleep(2.1)
    print(f"questions done={done} skipped={skipped}")


def fetch_results(featured_path):
    keys, names = load_meta()
    featured = json.load(open(os.path.join(ROOT, featured_path)))
    items = featured["questions"]  # [{slug, category}]
    outdir = os.path.join(ROOT, "..", "appdata", "question_results")
    os.makedirs(outdir, exist_ok=True)
    done = skipped = 0
    for i, it in enumerate(items):
        slug = it["slug"]
        fp = os.path.join(outdir, slug + ".json")
        if os.path.exists(fp):
            skipped += 1
            continue
        d = get_json(f"/questions/{slug}/results", {"language": "ko"})
        keep = {
            "slug": slug,
            "category": it.get("category"),
            "week_start": d.get("week_start"),
            "question": d.get("question"),
            "models": d.get("models"),
            "cells_4w": d.get("cells_4w"),
            "entities": d.get("entities"),
            "responses": [
                {
                    "model_id": r.get("model_id"),
                    "status": r.get("status"),
                    "entities": r.get("entities"),
                    "citations": [{"domain": c.get("domain"), "title": c.get("title"), "type": c.get("type")} for c in (r.get("citations") or [])][:12],
                }
                for r in d.get("responses", [])
            ],
        }
        json.dump(keep, open(fp, "w"), ensure_ascii=False)
        done += 1
        print(f"[{i + 1}/{len(items)}] {slug} results ok", flush=True)
        time.sleep(2.1)
    print(f"results done={done} skipped={skipped}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--end", type=int, default=999)
    ap.add_argument("--results", default="")
    args = ap.parse_args()
    if not API_KEY:
        print("GENRANK_API_KEY 환경변수가 없습니다.")
        sys.exit(2)
    if args.results:
        fetch_results(args.results)
    else:
        fetch_meta(args.start, args.end)


if __name__ == "__main__":
    main()
