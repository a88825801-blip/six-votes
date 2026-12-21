# 여섯 표 — AI 6곳의 추천을 세다

이규영(참가번호 0055)이 2026년 12월 21일 **GenRank.com 개발·영상 공모전 2027** 개발 트랙에 출품하기 위해 만들었다 — 살까 말까 고민될 때 AI 답 하나만 믿고 사기 찝찝한 20~30대 소비자가, GenRank.com의 공개 순위를 "AI 6곳 중 몇 곳이 그 브랜드를 입에 올렸는지(합의)"로 다시 읽고 이번 주에 무엇을 사고 어디서 먹을지 1분 안에 정하도록.

(2026-52 에디션 · 2026.12.20 측정 데이터, GenRank.com API v2 · 127개 카테고리 · 1,226개 브랜드 · 1,131개 질문)

> 배포 주소: **https://a88825801-blip.github.io/six-votes/**
> 데이터 출처: **GenRank.com** — AI가 추천하는 브랜드 순위 (API v2, 2026-52 에디션 / 2026.12.20 측정)

---

## 이번 보강에서 바뀐 것 (2026-12-21 저녁)

1. **첫 HTML에 모든 데이터를 박은 정적 사전 렌더링(SSG)** — JavaScript를 실행하지 않는 검색엔진·AI 심사위원도 첫 바이트부터 실제 숫자·표·인사이트를 읽습니다.
   - 홈: 127개 카테고리·1,226개 브랜드·1,131개 질문 요약, 대표 12개 카테고리 개표표, 질문 단위 개표 20개, 순위별 합의율/분화율, AI 6곳 비교 매트릭스, 바뀐 곳 20·급등 브랜드, 카테고리 127개 전체 목록, 방법론. `불러오는 중` 같은 빈 화면이 없습니다.
   - 카테고리 127개 페이지: 1위·합의 등급·AI별 1위·순위표 10개·AI별 언급 히트매트릭스·질문 목록·대표 질문 개표·8주 흐름(SVG 스파크라인)·인용 출처.
   - 브랜드 1,226개 페이지, 질문 1,131개 페이지, 만장일치/바뀐 곳 목록 페이지가 **모두 따로 열리는 정적 주소**를 가집니다.
2. **GenRank.com 실제 페이지 직링크** — 홈·카테고리·브랜드·질문 페이지 어디서나 데이터 옆에 연결됩니다.
   - 카테고리: `https://www.genrank.com/ko-kr/c/{category-key}` (예: `/ko-kr/c/products-food-coffee`)
   - 브랜드: `https://www.genrank.com/ko-kr/e/{entity-slug}` (예: `/ko-kr/e/스타벅스`)
   - 질문: `https://www.genrank.com/ko-kr/q/{question-slug}` (예: `/ko-kr/q/coffee-brands-ko`)
   - GenRank.com 한국어 홈·API 문서·API 키 안내 링크도 함께 둡니다.
3. **합의율 vs 분화율 인사이트** — “1위 브랜드는 96/127(76%)이 만장일치(6곳 모두 언급)지만, 6곳이 같은 브랜드를 1위로 꼽은 곳은 10곳뿐”, “순위별 만장일치율 1위 76% → 5위 49% → 10위 25%”, “질문을 좁히면 합의가 깨진다(대표 질문 20개 중 5개는 6곳의 1순위가 모두 다름)”, “AI별 1위 일치율(ChatGPT 62% ~ 네이버 AI탭 39%)”를 표·막대·매트릭스로 정리했습니다.
4. **데이터의 새 쓰임** — (a) **질문 단위 개표**: `/questions/{slug}/results`로 대표 질문 20개의 이번 주 1순위·4주 합의를 별도로 셈, (b) **결정 규칙 5가지**(한 주 더 / 기준을 정하세요 / 기다려 보기 / 사도 좋다 / 무난한 선택), (c) **내 개표함**(localStorage로 담은 카테고리를 나란히 비교), (d) **지도 연동**(여행·외식 카테고리 브랜드 → 네이버 지도 검색), (e) **일정 연동**(다음 호 알림 `.ics` 파일).
5. **인쇄 개표 리포트/데이터 매거진 디자인** — 카드 격자·둥근 버튼·보라/파랑 그라데이션을 버리고, 종이색 바탕·명조 제목·얇은 괘선·6칸 투표 눈금(`▣▣▣▣▣▣`)·붉은 개표 도장·단일 액센트(#B4382A)의 신문형 위계로 다시 썼습니다. 페이지별 OG 공유 그림(1200×630 PNG)도 생성합니다.
6. **오류·빈 결과·느린 응답 안내** — JavaScript는 검색 색인·스냅샷 확인에서 로딩/지연(3.5초)/시간 초과(8초)/오류/빈 결과 메시지를 각각 화면에 표시합니다. JS가 없거나 데이터 요청이 실패해도 정적 표는 그대로 읽을 수 있고, `noscript` 안내도 있습니다.
7. **검색 노출** — 페이지마다 고유 `<title>`, `meta description`, `canonical`, `og:*`/`twitter:*`, `og:image`, JSON-LD(`Dataset`/`QAPage`/`BreadcrumbList`), `robots.txt`+`sitemap.xml`(2,487 URL), 브랜드·카테고리·질문별 개별 주소.

## 화면

| 홈 (이번 주 개표 리포트) | 카테고리 (합의·AI별 1위·순위표·매트릭스) |
| --- | --- |
| ![홈](screenshots/home.png) | ![카테고리](screenshots/category.png) |

| 질문 단위 개표 | 참여(개표함·규칙) |
| --- | --- |
| ![질문 개표](screenshots/question.png) | ![규칙](screenshots/rules.png) |

> `screenshots/`의 그림은 배포 URL에서 캡처한 화면입니다.

## 왜 이 앱인가

GenRank.com은 ChatGPT · 네이버 AI 브리핑 · Claude · Gemini · 구글 AI 개요 · 네이버 AI탭 — 6개 AI 서비스에 매주 같은 질문을 던지고, 답변에 나온 브랜드를 세어 카테고리별 순위를 냅니다. 그런데 공개 페이지의 순위표는 "1위가 누구인지"만 말해 주고, **AI 6곳이 실제로는 같은 대답을 하는지 서로 다른 대답을 하는지**는 보여 주지 않습니다.

「여섯 표」는 같은 데이터를 소비자 쪽에서 다시 씁니다.

- **합의 등급** — 4주 창에서 그 브랜드를 한 번이라도 언급한 AI 서피스의 수 (N/6곳). 6곳 모두 = **만장일치**, 5곳 = **거의 합의**, 4곳 = **다수 추천**, 3곳 = **엇갈림**, 2곳 이하 = **소수 추천**. (“만장일치”는 6곳 모두가 언급했다는 뜻이며, 6곳이 같은 브랜드를 1위로 꼽았다는 뜻은 아닙니다.)
- **AI별 1위** — 각 AI 서비스가 그 카테고리에서 가장 많이 언급한 브랜드. 서로 다르면 "AI마다 1위가 갈린 곳".
- **순위 변화** — 지난주 대비 순위(▲▼), 이번 주 1위가 바뀐 곳, 10위 안에서 크게 오르고 내린 브랜드.
- **최근 8주 흐름** — 상위 5개 브랜드의 순위 궤적(정적 HTML 안의 SVG 스파크라인 + 주별 수치 표).
- **AI는 어디를 근거로 말했나** — AI 답변이 인용한 출처의 유형 비중과 자주 인용된 도메인.
- **질문 단위 개표** — 대표 질문 20개는 질문 하나에 대한 6곳의 이번 주 1순위와 4주 합의를 별도로 셉니다.
- **여섯 표의 판정** — 합의·AI별 1위 분화·순위 변화를 묶어 “한 주 더 / 기준을 정하세요 / 기다려 보기 / 사도 좋다 / 무난한 선택”으로 읽어 주는 편집 규칙. GenRank.com의 평가가 아닙니다.
- **내 개표함** — 담은 카테고리를 이 브라우저(localStorage)에만 저장해 나란히 비교합니다.
- **검색** — 카테고리 이름·키·분야·1위 브랜드, 상위 10위권 브랜드 이름으로 검색. `data/search.json`은 첫 검색 때 지연 로드합니다.

## 사이트 구조

```
index.html                이번 주 개표 리포트 (홈, 정적 프리렌더)
c/<category-key>/         카테고리 127개 페이지
e/<brand-slug>/           브랜드 1,226개 페이지
q/<question-slug>/        질문 1,131개 페이지 (대표 20개는 질문 단위 개표 포함)
unanimous/index.html      만장일치(1위 브랜드 6/6 언급) 96곳
changed/index.html        1위가 바뀐 20곳 + 급등·급락 브랜드 30
og/                       페이지별 OG 공유 그림 1,376장 (1200×630 PNG)
data/index.json           카테고리 요약·표면 메타 (127개) + 상위 10위권 브랜드 1,226개
data/c/<key>.json         카테고리별 상세 (rankings · matrix · aiLeaders · history · citations)
data/q/<key>.json         카테고리별 질문 목록 (1,131개)
data/qr/<slug>.json       대표 질문 20개의 질문 단위 개표 (picks · fourWeek)
data/featured.json        대표 질문 목록
data/search.json          검색 색인 (JS 검색용)
style.css                 스타일 원본 (빌드 시 홈·카테고리·목록 페이지에는 <style>로 인라인, 브랜드·질문 페이지는 critical CSS + 외부 링크)
app.js                    검색·개표함(localStorage)·분야 필터·스냅샷 상태 확인 (의존성 없는 바닐라 JS)
scripts/fetch_data.py     GenRank API v2 → appdata/ (matrix·history·citations, 127개 카테고리)
scripts/build_data.py     appdata/ → data/index.json, data/c/
scripts/fetch_questions.py  GenRank API v2 → appdata/questions·question_results (질문 1,131개 메타 + 대표 20개 결과)
scripts/build_questions.py  appdata/ → data/q, data/qr, data/featured.json
scripts/build_site.py     data/ → 정적 HTML 2,488쪽 + OG 그림 + sitemap.xml + ics
scripts/featured_questions.json  대표 질문 20개 목록
screenshots/              README용 화면 캡처
```

## 측정 방식과 정직한 한계

- `합의 N/6곳` = 4주 창(`matrix.cells[].trials` > 0인 서피스 수)에서 `mentions` > 0 인 서피스의 수 / 시도가 있던 서피스 수(보통 6).
- `AI별 1위` = 각 서피스에서 `mentions`가 가장 큰 행(동률이면 전체 순위가 높은 쪽).
- `Delta` = 지난주 순위 − 이번 주 순위 (`history` 10주의 최근 두 주).
- `질문 단위 1순위` = `GET /questions/{slug}/results`의 `responses[].entities[0]` (2026-52 주 응답). `질문 단위 4주 합의` = 같은 응답의 `cells_4w` 가운데 패널 6개 모델만 집계.
- **이 순위는 품질·판매 순위가 아닙니다.** AI 답변에서 얼마나 자주, 앞서 언급됐는지를 보여 주는 순위이며, 앱의 홈·카테고리 페이지에 같은 문장으로 명시합니다.
- `hollow`/`소수 추천` 등 합의 등급과 “여섯 표의 판정”은 이 앱이 원 데이터로 계산한 표현이고, GenRank.com 점수·순위·질문·답변·인용은 API 응답 값을 그대로 씁니다.
- 측정되지 않은 서피스가 있는 카테고리는 `N/측정한 서피스 수`로 표시합니다.
- 대표 질문 20개를 제외한 질문 페이지에는 질문 단위 개별 결과 대신 그 질문이 속한 카테고리의 순위와 GenRank.com 질문 링크를 둡니다.

## 데이터 · 갱신 방법

앱은 **GenRank.com API v2**만 데이터 원천으로 씁니다(없으면 화면에 아무것도 성립하지 않습니다).

```
GenRank.com API v2
  /categories/{key}/matrix     → 서피스별 시도·언급 (합의 등급, AI별 1위, AI별 언급 매트릭스)
  /categories/{key}/history    → 주별 순위·점수 (순위 변화, 8주 흐름)
  /categories/{key}/citations  → 인용 출처 유형·도메인
  /categories/{key}/questions  → 질문 1,131개 목록·질문 페이지 주소
  /questions/{slug}/results    → 대표 질문 20개의 질문 단위 개표
```

- **API 키는 저장소·화면·HTML 어디에도 들어가지 않습니다** — 환경변수 `GENRANK_API_KEY`로만 씁니다.
- 매주 새 측정이 나오면:
  ```bash
  export GENRANK_API_KEY=...      # genrank.com/ko-kr/api-key
  python3 scripts/fetch_data.py   # 127개 카테고리 × 3 요청 (분당 30건 한도 → 약 14분)
  python3 scripts/build_data.py   # data/index.json, data/c/ 갱신
  python3 scripts/fetch_questions.py            # 질문 메타데이터 127개 카테고리
  python3 scripts/fetch_questions.py --results scripts/featured_questions.json
  python3 scripts/build_questions.py
  python3 scripts/build_site.py   # 정적 HTML 2,488쪽 + OG 그림 + sitemap
  git add -A && git commit -m "data: 2026-53 에디션 갱신" && git push
  ```
- 이 저장소의 데이터: **127개 카테고리 · 1,226개 브랜드 · 1,131개 질문 · 2026-52 에디션(2026.12.20 측정) · 4주 창 2026.11.29~2026.12.20**.

## 로컬에서 열기

```bash
python3 -m http.server 8000      # 저장소 루트에서
# → http://localhost:8000/
```
정적 파일만으로 동작합니다. GitHub Pages에서 디렉터리 `index.html`을 그대로 서빙합니다(`.nojekyll` 포함).

## 만든 방식 (AI 도구 공개)

- **API 데이터 수집·분석**: GenRank.com API v2 (2026-52 에디션) — `scripts/`
- **코드·문안·디자인**: HTML/CSS/바닐라 JS, Python 표준 라이브러리 + OG 그림 생성에 Pillow(PIL)만 사용. 외부 프레임워크·추적 도구 없음.
- **AI 코딩 도구의 도움을 받아 초안을 작성하고, 데이터 검증은 API 응답과 대조해 직접 확인했습니다.** OG 그림은 빌드 스크립트가 서버에서 직접 생성합니다.
- 참고: 같은 출품자의 영상 트랙 작품과 같은 2026-52 에디션 데이터를 씁니다.

## 라이선스

MIT License — `LICENSE` 참고. 데이터의 권리는 GenRank.com에 있습니다(출처 표기: GenRank.com).
