#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""GenRank.com API v2에서 「여섯 표」가 쓰는 데이터를 받아 ../appdata/ 에 저장한다.

카테고리마다 세 가지를 받는다.
  · matrix     : 4주 창에서 서피스(6곳)별 시도 수(trials)와 언급 수(mentions)
  · history    : 최근 10주 순위·점수 (top 10)
  · citations  : 최근 주 인용 출처 유형·도메인

준비
  export GENRANK_API_KEY=...        # genrank.com/ko-kr/api-key 에서 발급
실행
  python3 scripts/fetch_data.py     # 이미 받은 카테고리는 건너뛰고 이어 받는다
  python3 scripts/build_data.py     # appdata/ → data/ (앱이 읽는 JSON)
참고
  · API 한도(참가 등록 계정): 분당 30건 · 하루 1,000건 · 한 달 10,000건
  · 요청 사이 2.2초 대기로 분당 한도를 지킨다.
  · 순위는 일요일마다 새로 측정되므로, 매주 월요일에 다시 받아 build_data.py → 커밋하면 갱신된다.
"""
import os, sys, time, json, argparse, urllib.parse, urllib.request, urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "appdata")
BASE = "https://www.genrank.com/api/v2"
API_KEY = os.environ.get("GENRANK_API_KEY", "")

# 「여섯 표」가 다루는 127개 카테고리 (생활·소비 주제 위주로 고른 GenRank.com 카테고리 key)
KEYS = [
    # 음식·외식
    "products-food-coffee", "products-food-snacks", "products-food-chocolate", "products-food-frozen",
    "products-food-wine", "products-food-beer", "products-food-spirits", "products-food-tea",
    "products-food-instant", "products-food-kimchi", "products-food-dairy", "products-food-softdrinks",
    "products-food-breakfast", "products-health-hangover", "products-food-water",
    "places-dining-korean", "places-dining-chinese", "places-dining-western", "places-dining-japanese",
    # 가전·전자
    "products-electronics-computers", "products-electronics-tvs", "products-electronics-phones",
    "products-electronics-audio", "products-electronics-wearables", "products-electronics-gaming",
    "products-electronics-speakers", "products-electronics-cameras", "products-electronics-power",
    "products-electronics-ereaders", "products-home-appliances-major", "products-home-appliances-small",
    "products-home-vacuums", "products-home-air", "products-home-coffee-machines", "products-home-mattresses",
    # 뷰티·패션
    "products-beauty-skincare", "products-beauty-makeup", "products-beauty-fragrance", "products-beauty-haircare",
    "products-beauty-suncare", "products-beauty-lip", "products-beauty-serum", "products-beauty-devices",
    "products-beauty-mens", "products-beauty-masks", "products-fashion-shoes", "products-fashion-bags",
    "products-fashion-outerwear", "products-fashion-casual", "products-fashion-watches", "products-fashion-eyewear",
    "products-fashion-jewelry",
    # 홈·리빙
    "products-home-furniture", "products-home-bedding", "products-home-lighting", "products-home-storage",
    "products-home-cookware", "products-home-tableware", "products-home-cleaning", "products-home-water-purifiers",
    "products-home-garden",
    # 육아·반려
    "products-baby-strollers", "products-baby-toys", "products-baby-diapering", "products-baby-formula",
    "products-baby-food", "products-baby-clothing", "products-pets-dog-food", "products-pets-cat-food",
    "products-pets-toys", "products-pets-beds", "products-pets-health",
    # 건강·운동
    "products-health-massage", "products-health-sports-nutrition", "products-health-vitamins", "products-health-otc",
    "products-health-sleep", "products-sports-running", "products-sports-fitness", "products-sports-golf",
    "products-sports-camping",
    # 생활 서비스
    "services-beauty-hair", "services-beauty-spa", "services-beauty-nails", "services-beauty-barber",
    "services-auto-repair", "services-auto-wash", "services-logistics-moving", "services-home-cleaning",
    "services-fitness-gyms", "services-fitness-yoga", "services-education-english", "services-education-coding",
    "services-realestate-agents", "services-travel-booking", "services-travel-car-rental", "services-travel-airlines",
    "services-health-dental", "services-health-checkup", "services-health-dermatology", "services-realestate-coliving",
    "services-education-language", "services-home-laundry",
    # 여가·콘텐츠·앱
    "places-accommodations", "places-travel-attractions", "places-travel-mountains", "places-travel-beaches",
    "places-travel-islands", "places-campsites", "content-film-korean", "content-tv-kdramas",
    "content-music-kpop", "content-gaming-mobile", "content-gaming-console", "content-books-fiction",
    "content-books-selfhelp", "software-entertainment-videostreaming", "software-ai-assistants",
    "software-social-networks", "software-entertainment-musicstreaming", "software-lifestyle-navigation",
    "services-financial-creditcards", "services-financial-banks", "services-telecom-mobile",
    "services-telecom-internet", "products-vehicles-cars", "products-vehicles-ev",
]


def get_json(path, params):
    q = urllib.parse.urlencode(params)
    url = f"{BASE}{path}?{q}"
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {API_KEY}", "Accept": "application/json"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 429:  # 분당 한도 — 잠시 쉬었다 다시
                time.sleep(15 + attempt * 10)
                continue
            raise
    raise RuntimeError("429 persists")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-seconds", type=float, default=0)
    args = ap.parse_args()
    if not API_KEY:
        print("GENRANK_API_KEY 환경변수가 없습니다. genrank.com/ko-kr/api-key 에서 발급해 export 하세요.")
        sys.exit(2)
    os.makedirs(OUT, exist_ok=True)
    t0 = time.time()
    done = skipped = 0
    for i, key in enumerate(KEYS):
        fp = os.path.join(OUT, key + ".json")
        if os.path.exists(fp):
            try:
                d = json.load(open(fp))
                if d.get("matrix") and d.get("history") and d.get("citations"):
                    skipped += 1
                    continue
            except Exception:
                pass
        if args.max_seconds and time.time() - t0 > args.max_seconds:
            print(f"time budget reached; done={done} skipped={skipped} of {len(KEYS)}")
            return
        try:
            m = get_json(f"/categories/{key}/matrix", {"language": "ko", "limit": 10})
            time.sleep(2.2)
            h = get_json(f"/categories/{key}/history", {"language": "ko", "weeks": 10, "top": 10})
            time.sleep(2.2)
            c = get_json(f"/categories/{key}/citations", {"language": "ko", "limit": 8, "urls": 0})
            time.sleep(2.2)
            json.dump({"key": key, "matrix": m, "history": h, "citations": c}, open(fp, "w"), ensure_ascii=False)
            done += 1
            print(f"[{i+1}/{len(KEYS)}] {key} ok", flush=True)
        except Exception as e:
            print(f"[{i+1}/{len(KEYS)}] {key} FAILED: {e}", flush=True)
            time.sleep(5)
    print(f"all done; done={done} skipped={skipped} of {len(KEYS)}")


if __name__ == "__main__":
    main()
