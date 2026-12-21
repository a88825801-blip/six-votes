# 여섯 표 — AI 6곳의 추천을 세다

이규영(참가번호 0055)이 2026년 12월 21일 **GenRank.com 개발·영상 공모전 2027** 개발 트랙에 출품하기 위해 만들었다 — 살까 말까 고민될 때 AI 답 하나만 믿고 사기 찝찝한 20~30대 소비자가, GenRank.com의 공개 순위를 "AI 6곳 중 몇 곳이 그 브랜드를 입에 올렸는지(합의)"로 다시 읽고 이번 주에 무엇을 사고 어디서 먹을지 1분 안에 정하도록.

(2026-52 에디션 · 2026.12.20 측정 데이터, GenRank.com API v2)

> 배포 주소: **https://a88825801-blip.github.io/six-votes/**
> 데이터 출처: **GenRank.com** — AI가 추천하는 브랜드 순위 (API v2, 2026-52 에디션 / 2026.12.20 측정)

---

## 왜 이 앱인가

GenRank.com은 ChatGPT · 네이버 AI 브리핑 · Claude · Gemini · 구글 AI 개요 · 네이버 AI탭 — 6개 AI 서비스에 매주 같은 질문을 던지고, 답변에 나온 브랜드를 세어 카테고리별 순위를 냅니다. 그런데 공개 페이지의 순위표는 "1위가 누구인지"만 말해 주고, **AI 6곳이 실제로는 같은 대답을 하는지 서로 다른 대답을 하는지**는 보여 주지 않습니다.

「여섯 표」는 같은 데이터를 소비자 쪽에서 다시 씁니다.

- **합의 등급** — 4주 창에서 그 브랜드를 한 번이라도 언급한 AI 서피스의 수 (N/6곳). 6곳 모두 = **만장일치**, 5곳 = **거의 합의**, 4곳 = **다수 추천**, 3곳 = **엇갈림**, 2곳 이하 = **소수 추천**.
- **AI별 1위** — 각 AI 서비스가 그 카테고리에서 가장 많이 언급한 브랜드. 서로 다르면 "AI마다 1위가 갈린 곳".
- **순위 변화** — 지난주 대비 순위(▲▼), 이번 주 1위가 바뀐 곳, 10위 안에서 크게 오르고 내린 브랜드.
- **최근 8주 흐름** — 상위 5개 브랜드의 순위 궤적(스파크라인).
- **AI는 어디를 근거로 말했나** — AI 답변이 인용한 출처의 유형 비중과 자주 인용된 도메인.
- **검색** — 카테고리 이름과 상위 10개 브랜드 이름 모두로 검색. 결과를 누르면 그 카테고리로 이동.

## 화면

| 홈 (만장일치 · AI마다 갈린 곳 · 바뀐 곳 · 검색) | 카테고리 (합의 · AI별 1위 · 순위표) |
| --- | --- |
| ![홈](screenshots/home.png) | ![카테고리](screenshots/category.png) |

| 순위표 행 펼침 (AI별 언급 횟수) | 검색 (브랜드명 → 카테고리) |
| --- | --- |
| ![행 펼침](screenshots/category-expanded.png) | ![검색](screenshots/search.png) |

| 최근 8주 순위 흐름 | 인용 출처 유형 · 많이 인용된 도메인 |
| --- | --- |
| ![8주 흐름](screenshots/category-lower.png) | ![인용 출처](screenshots/category-bottom.png) |

카테고리 페이지의 순위표는 행을 누르면 **AI별 언급 횟수**(예: `ChatGPT 4/24 · 네이버 브리핑 2/24 …`)가 펼쳐집니다.
모든 데이터 화면에는 `출처: GenRank.com`과 측정 주차가 표시됩니다.

## 측정 방식과 정직한 한계

- `합의 N/6곳` = 4주 창(`matrix.cells[].trials` > 0인 서피스 수)에서 `mentions` > 0 인 서피스의 수 / 시도가 있던 서피스 수(보통 6).
- `AI별 1위` = 각 서피스에서 `mentions`가 가장 큰 행(동률이면 전체 순위가 높은 쪽).
- `Delta` = 지난주 순위 − 이번 주 순위 (`history` 10주의 최근 두 주).
- **이 순위는 품질·판매 순위가 아닙니다.** AI 답변에서 얼마나 자주, 앞서 언급됐는지를 보여 주는 순위이며, 앱의 홈·카테고리 페이지에 같은 문장으로 명시합니다.
- `hollow`/`소수 추천` 등 합의 등급은 이 앱이 원 데이터로 계산한 표현이고, GenRank.com 점수·순위·질문·답변·인용은 API 응답 값을 그대로 씁니다.
- 측정되지 않은 서피스가 있는 카테고리는 `N/측정한 서피스 수`로 표시합니다.

## 데이터 · 갱신 방법

앱은 **GenRank.com API v2**만 데이터 원천으로 씁니다(없으면 화면에 아무것도 성립하지 않습니다).

```
GenRank.com API v2
  /categories/{key}/matrix     → 서피스별 시도·언급 (합의 등급, AI별 1위)
  /categories/{key}/history    → 주별 순위·점수 (순위 변화, 8주 흐름)
  /categories/{key}/citations  → 인용 출처 유형·도메인
```

- 데이터는 `scripts/fetch_data.py`로 받아 `appdata/`에 원본을 두고, `scripts/build_data.py`가 앱이 읽는 가벼운 JSON(`data/index.json`, `data/c/<key>.json`)으로 줄입니다. **API 키는 저장소에 들어가지 않습니다** — 환경변수 `GENRANK_API_KEY`로만 씁니다.
- 매주 순위가 새로 측정되면:
  ```bash
  export GENRANK_API_KEY=...      # genrank.com/ko-kr/api-key
  python3 scripts/fetch_data.py   # 127개 카테고리 × 3 요청 (분당 30건 한도 → 약 14분)
  python3 scripts/build_data.py   # data/ 갱신
  git add data && git commit -m "data: 2026-53 에디션 갱신"
  ```
- 이 저장소의 데이터: **127개 카테고리 · 1,226개 브랜드 · 2026-52 에디션(2026.12.20 측정)**.

## 프로젝트 구조

```
index.html          단일 페이지 (해시 라우팅: #/ , #/c/<key>, #/unanimous, #/changed)
app.js              데이터 로드 · 검색 · 렌더링 (의존성 없는 바닐라 JS, ~470줄)
style.css           모바일 우선 스타일
data/index.json     카테고리 요약·표면 메타 (127개)
data/c/<key>.json   카테고리별 상세 (rankings · matrix · aiLeaders · history · citations)
scripts/fetch_data.py   GenRank API v2 → appdata/ (키는 환경변수)
scripts/build_data.py   appdata/ → data/
screenshots/        README용 화면 캡처 (실제 배포 URL에서 캡처)
```

## 로컬에서 열기

```bash
python3 -m http.server 8000      # 저장소 루트에서
# → http://localhost:8000/
```
(정적 파일만으로 동작합니다. GitHub Pages에서 `data/`를 그대로 서빙합니다.)

## 만든 방식 (AI 도구 공개)

- **API 데이터 수집·분석**: GenRank.com API v2 (2026-52 에디션) — `scripts/`
- **코드·문안·디자인**: 직접 작성 (HTML/CSS/바닐라 JS, Python 표준 라이브러리만).
- **만드는 과정에서 AI 코딩 도구의 도움을 받아 초안을 작성하고, 데이터 검증은 API 응답과 대조해 직접 확인했습니다.** 외부 라이브러리·프레임워크·추적 도구를 쓰지 않습니다.
- 참고: 같은 출품자의 영상 트랙 작품과 같은 2026-52 에디션 데이터를 씁니다.

## 라이선스

MIT License — `LICENSE` 참고. 데이터의 권리는 GenRank.com에 있습니다(출처 표기: GenRank.com).
