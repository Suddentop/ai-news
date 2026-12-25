# AI 데일리 브리핑

https://suddentop.github.io/ai-news/

- **데일리 브리핑:** 매일 아침 6시(한국 시간) 기준으로 지난 24시간의 AI 소식을 한국어로 요약합니다. `site/data/yyyy-mm-dd.json`에 날짜별로 쌓입니다.
- **실시간 소식:** 매시간 RSS와 공개 API에서 제목, 출처, 시각, 링크만 모읍니다. 저장소에는 남기지 않고 사이트에만 게시합니다. 한글 요점은 예약 작업이 하루 다섯 번 `site/data/notes.json`에 더합니다.

## 구성

| 경로 | 내용 |
|---|---|
| `site/index.html` | 화면 |
| `site/data/index.json` | 브리핑 날짜 목록 |
| `scripts/feeds.json` | 실시간 소식 출처. 더하거나 빼려면 이 파일만 고칩니다 |
| `scripts/collect.py` | 실시간 소식 수집 |
| `scripts/group.py` | 같은 사건을 다룬 글 묶기(bge-m3, 실행 환경 안에서만 동작) |
| `scripts/translate.py` | 영어 제목 번역. 저장소 비밀 값 `GEMINI_API_KEY`가 있을 때만 동작 |
| `scripts/check_data.py` | 브리핑 자료 형식 확인 |
| `.github/workflows/site.yml` | 매시 17분, 그리고 저장소가 바뀔 때 게시 |

기사 본문과 사진은 싣지 않습니다. 모든 소식의 저작권은 각 출처에 있습니다.
