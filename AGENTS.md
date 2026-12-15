# AGENTS.md

이 저장소에서 일하는 AI 에이전트(Claude Code, Codex 등)가 처음 읽는 안내서입니다.
사람이 읽는 자세한 기록은 [`docs/wiki/`](docs/wiki/Home.md)에 있고, 이 파일은 그 요약과 지켜야 할 규칙만 담습니다.
(2026-12-15 처음 작성. 사이트 구조가 바뀌면 이 파일도 같은 PR에서 고칩니다.)

## 이 저장소는 무엇인가
- 퍼리 행사 부스 목록 사이트. **빌드 과정 없는 정적 사이트**(HTML 한 파일 안에 CSS·JS·부스 데이터)이고 Cloudflare Workers 가 `main` 브랜치만 배포합니다.
- 지금 개발 대상은 **`howlsoup27.html`(주소 `/howlsoup27`) 하나**입니다. 하울수프 27(2027-01-16, 수원메쎄 2홀)용.
- `index.html`(Furst Class, 2026-11-28~29 종료)은 **더 이상 고치지 않습니다**(2026-11-30 결정). `howlsoup27.html`은 `index.html`을 복사해 만든 파일이라 한쪽을 고쳐도 다른 쪽에 반영되지 않습니다.
- 앞으로 이 기능을 **새 사이트로 옮겨 쓸 계획**이 있습니다. 옮길 때 기준이 되는 명세는 [`docs/spec/`](docs/spec/README.md)에 있습니다.

## 파일 지도
| 경로 | 내용 |
|---|---|
| `howlsoup27.html` | 하울수프 27 화면 전부: `<style>` 2개(약 2,000줄), `<script>`(약 6,500줄), `const BOOTHS` |
| `howlsoup.css` | 하울수프 27 디자인 "컨페티 팝". `html[data-hs]` 아래에서 기본 색 변수를 덮어씀. 고치면 `howlsoup27.html`의 `?v=` 숫자를 올림 |
| `calendar/howlsoup27-events.js` | 캘린더 공식 일정 (`HS27_EVENTS`) |
| `admin.html` | 운영자 전용 관리 화면 (X 글 반영·제외, 선입금 정보, 부스 인포 고정) |
| `index.html`, `newui.html`, `newui.css` | 지난 행사(Furst Class) 화면. 손대지 않음 |
| `sw.js` | 오프라인용 서비스 워커 |
| `avatars/`, `booth-cuts/`, `timetable/` | 이미지 |
| `tools/` | 파이썬 도구 (부스 데이터 생성, 프로필 사진, 수집기, 헬스체크, 예약 삭제) |
| `docs/wiki/` | 한국어 작업 기록 (사람용) |
| `docs/spec/` | 새 사이트로 옮길 때 쓰는 기능·데이터·디자인 명세 |
| `.claude/skills/` | 디자인 스킬 3개 (hallmark, design-taste-frontend, impeccable) |

배포에서 빠지는 파일은 `.assetsignore`에 있습니다(`docs/`, `tools/`, `data/`, `.claude/`, 이 파일 등). **저장소 최상위에 새 파일을 만들면 그대로 공개 배포**되므로, 배포하면 안 되는 파일은 `.assetsignore`에 추가합니다.

## 절대 깨면 안 되는 것
사용자 기록이 사라지거나 다른 기기 기록을 덮어쓰는 변경은 가장 큰 사고입니다. 아래를 바꿀 때는 이전 값을 옮기는 코드(마이그레이션)를 함께 넣습니다.
- **저장 키**: 기기 저장은 `localStorage`의 `howlsoup27-*` (`STORAGE_PREFIX = "howlsoup27"`). 키 이름을 바꾸지 않습니다.
- **클라우드 필드**: Firestore `users/{uid}` 문서의 `howlsoup27` 필드만 씁니다. 같은 문서의 `furstclass` 필드를 지우면 안 되므로 전체 저장은 `set(..., { mergeFields: ["howlsoup27"] })`, 평소 저장은 바뀐 부스 항목만 `update`.
- **`CLOUD_FIELDS`** 목록과 각 값의 모양 (자세히는 [데이터 명세](docs/spec/데이터-명세.md)). 새 기록 종류를 추가하면 `CLOUD_FIELDS`, `currentCloudData()`, `pullAndMergeFromCloud()` 세 곳을 모두 고칩니다.
- **삭제가 되살아나지 않게 하는 기준점**(`howlsoup27-sync-base`)과 `mergeField()`의 규칙.
- **Firestore 쓰기 한도**: 무료(Spark) 플랜, 하루 쓰기 2만·읽기 5만. 자동 동기화는 마지막 편집 3초 뒤, 기기당 10초에 1번 이하, 바뀐 게 없으면 쓰지 않음. 부스 글 목록(`boothPosts/main`)은 10분 동안 다시 읽지 않음. 이 제한을 풀지 않습니다.
- **부스 번호(id)**: 저장 기록의 키가 부스 id(`A01` 등)입니다. 번호가 바뀌면 `BOOTH_ID_RENAMES`에 예전→새 번호를 넣어 자동으로 옮깁니다.
- 사용자가 직접 확인해 달라고 한 기존 기능: **우선순위 정렬, Google 로그인 동기화, 메모·방문 상태·구매 예정(예전 예산), 선입금**. 바꾼 뒤 이 넷이 그대로 되는지 확인합니다.

## 일하는 방식 (사용자 규칙)
- 답변·PR 설명·주석은 **한국어**. 날짜는 절대 날짜(YYYY-MM-DD).
- `main`에 직접 푸시하지 않고 브랜치에서 작업해 PR. 병합은 squash.
- **문서화 필수**: 사이트를 바꾸는 PR은 같은 PR에서 `docs/wiki/변경-이력.md`에 한 줄, 관련 `기능-<이름>.md` 수정 또는 새로 작성, 새 문서는 `Home.md`에 링크. 형식은 [`docs/wiki/위키-작성-규칙.md`](docs/wiki/위키-작성-규칙.md).
- 저장 키·클라우드 필드·데이터 모양을 바꾸면 [`docs/spec/데이터-명세.md`](docs/spec/데이터-명세.md)도, 색 변수를 바꾸면 [`docs/spec/디자인-토큰.md`](docs/spec/디자인-토큰.md)의 방법으로 `design-tokens.css`를 다시 만듭니다.
- 사용자는 이모지가 들어간 UI를 싫어합니다. 화면 문구에 새 이모지를 넣지 않습니다.
- 화면 문구는 KO/EN/JP 세 언어 모두 넣습니다 (`howlsoup27.html`의 `I18N` 객체, `t("키")`로 꺼냄).
- 배치도(지도)는 사용자에게 먼저 묻고 고칩니다.

## 확인 방법
- 빌드·테스트 도구는 없습니다. 저장소 폴더에서 `python3 -m http.server 8000` 후 `http://localhost:8000/howlsoup27.html`을 브라우저로 엽니다(.css 가 `text/css`로 와야 디자인이 입혀짐).
- PC 너비와 휴대폰 너비(약 390px), 라이트·다크 테마를 모두 봅니다.
- Google 로그인·Firestore·FxTwitter(X 글)는 승인된 도메인·네트워크가 필요해 로컬에서 안 될 수 있습니다. 그때는 PR에 "로그인 동기화는 배포 후 확인 필요"라고 적습니다.
- PR의 Cloudflare "Workers Builds" 검사는 미리보기 빌드를 꺼 두어 항상 빨간 X입니다. 실패가 아닙니다.

## 외부 의존
- Firebase(compat SDK, gstatic에서 불러옴) 프로젝트 `boothlist-4589c`: Google 로그인 + Firestore. 웹 설정값은 공개 값.
- `api.fxtwitter.com`: X 글·공식 계정 글을 방문자 브라우저에서 받아 그림.
- `api.open-meteo.com`: 행사 당일 날씨.
- Cloudflare Web Analytics 비컨.
- CSP는 각 HTML의 `<meta>`에, 응답 헤더(`X-Frame-Options: DENY` 등)는 `_headers`에 있습니다. 새 외부 주소를 쓰면 CSP에 추가해야 합니다.
