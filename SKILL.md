---
name: chadb-to-zotero
description: >-
  Collect Korean archaeological excavation reports (발굴조사보고서) from the
  국가유산청(문화재청) e-minwon.go.kr database, filter them by site type/period,
  and register them into Zotero with all attachment PDFs. Use when the user
  wants to build a Zotero bibliography from the CHA excavation-report DB,
  mentions e-minwon.go.kr / 발굴조사보고서 / 국가유산청 조사보고서 수집, or asks to
  download and attach multi-volume Korean excavation report PDFs to Zotero.
---

# CHADB → Zotero: 발굴조사보고서 수집 파이프라인

국가유산청(문화재청) 발굴조사보고서 데이터베이스(e-minwon.go.kr)에서 조건에 맞는
보고서를 찾아 서지정보와 첨부 PDF 전체를 Zotero에 등록하는 4단계 파이프라인입니다.
이 스킬은 대량 배치(수백 건) 처리, 필터링 정확도 검증, 디스크 공간 관리를 전제로
설계되었습니다.

## 언제 사용하는가

- 사용자가 e-minwon.go.kr / 국가유산청 / 문화재청 발굴조사보고서 DB에서 보고서를
  수집해달라고 요청할 때
- Zotero에 다권본(본문+부록) 보고서 PDF를 전량 첨부해달라고 요청할 때
- "선행연구 서지 정리", "탄소연대 자료가 있는 보고서만" 같은 조건부 대량 수집 작업

## 절대 원칙 (모든 단계에 적용)

1. **추정하지 않는다.** 원문 페이지에 없는 좌표·연대·수량 값을 만들어내지 않는다.
   없으면 `null`/빈 값으로 남긴다.
2. **모든 값에 출처를 남긴다.** report_id, 상세페이지 URL, 원문 스니펫을 CSV에
   함께 저장한다. Zotero item의 `url`/`abstractNote` 필드에도 원문 근거를 남긴다.
3. **판단이 애매하면 배제하지 말고 `needs_review`로 표시한다.** 시대구분/유적성격은
   한 보고서에 복수 태깅되는 경우가 많다 — 하나라도 조건에 해당하면 포함한다.
4. **조건 필터링은 목록/상세 메타데이터로 기계적으로 수행한다.** LLM의 자연어
   판단에 맡기지 않는다 (재현성·감사 가능성 확보). 정규식/키워드 매칭이 애매한
   경우에만 `needs_review`로 넘긴다.

## 사전 준비

- Python 3 + `requests`, `beautifulsoup4`, `lxml` (`pip install requests beautifulsoup4 lxml`)
- Playwright MCP 서버 (브라우저 자동화 — 목록/상세는 requests로 되지만 첨부파일
  다운로드는 반드시 실제 브라우저가 필요함, 아래 3단계 참고)
- Zotero MCP 서버 (로컬 Zotero 앱 실행 중이어야 함) — `write_item`, `get_item_details`,
  `get_collection_items`, `write_note` 액션 사용
- 대상 Zotero 컬렉션을 미리 만들어 둔다

## 디렉터리 구조 (작업 프로젝트에 이 스킬을 적용할 때)

```
data/raw/{report_id}/         # 다운로드한 원본 PDF (임시 — 첨부 완료 후 삭제)
state/reports.csv             # 1~2단계: 목록 + 필터링 결과 + 처리 상태
state/attachment_progress.csv # 4단계: 첨부 진행 상태 (재개 가능하도록)
state/attachment_sizes.csv    # 3단계: 첨부파일 용량 사전조사 결과
state/failures.log            # 모든 단계 공통 실패 로그
scripts/                      # 이 스킬의 scripts/ 를 그대로 복사
```

---

## 1단계 — 목록 수집 (`scripts/collect_list.py`)

- e-minwon.go.kr 목록은 JSP 세션 기반 페이징이라 브라우징이 자주 끊긴다.
  **에이전트 브라우징으로 한 번에 수백 건을 훑으려 하지 말고**, `requests.Session()`
  으로 페이지 단위 POST 요청을 순차 호출하고 페이지마다 즉시 `state/reports.csv`에
  append한다 (중간에 끊겨도 이미 쓴 페이지는 보존).
- `common.py`의 `CTPV_CODES`는 목록 조회 폼의 `selectCtpv` 값이다. 이 스킬에는
  실제 확인된 코드(서울=11, 경기=31, 강원=51, 충북=33)만 넣어 두었다 — 다른
  시/도가 필요하면 목록 페이지 HTML의 `<select name="selectCtpv">` 옵션을 직접
  확인해서 채워 넣을 것 (추정 금지, 원칙 1 참고).
- 대상 연도(`TARGET_YEARS`), 시/도(`TARGET_SIDO`), 시/군/구 필터는 스크립트
  상단 상수를 프로젝트에 맞게 고친다.

## 2단계 — 상세조회 및 필터링 (`scripts/fetch_detail.py`)

- `status=pending`인 건에 대해 상세페이지(`getEcexmRptp.do`)를 POST로 조회하고,
  "유적성격/시대구분" 텍스트를 정규식으로 파싱한다.
- 판정 로직(`judge()`)은 이 프로젝트의 예시 조건(생활유적 + 철기/삼한/원삼국/
  삼국/백제)이 하드코딩되어 있다. **다른 조건으로 쓰려면 `TARGET_LIFE`,
  `TARGET_PERIODS`, `KNOWN_NONTARGET_PERIODS`를 프로젝트 조건에 맞게 고칠 것.**
  세 갈래 판정(matched / needs_review / excluded)의 원칙만 유지하면 된다:
  - 목표 키워드가 명시적으로 있으면 `matched`
  - 알려진 비목표 시대값으로만 구성되어 있으면 `excluded`
  - 그 외 애매한 조합은 `needs_review` (기계적으로 배제하지 않음)
- 첨부파일명 목록도 이 단계에서 `FILE_RE`로 함께 추출해 둔다 — 3단계 용량
  추정과 4단계 다운로드 검증에 재사용한다.

## 3단계 — 첨부파일 용량 사전조사 (`scripts/estimate_attachment_size.py`)

**다운로드 없이** 상세페이지 HTML의 `AddUploadedFile(...)` JS 호출에서 파일명과
바이트 크기를 정규식으로 추출해 `state/attachment_sizes.csv`에 기록한다.

이 단계를 건너뛰지 말 것 — 수백 건을 무작정 다운로드하면:
- 총 용량을 사전에 모른 채 디스크가 가득 차서 배치가 중단된다
- 다운로드 후 파일 크기를 검증할 기준값이 없어 부분 다운로드를 놓친다

실행 후 총 용량 / 건당 평균·중앙값·최대값을 확인하고, 로컬 여유 공간과
비교해 4단계의 정리 주기(15건마다 등)를 정한다.

## 4단계 — Zotero 등록 및 첨부파일 다운로드

### 4-1. 서지 항목 생성

`mcp__zotero-mcp__write_item` (action=`create`, itemType=`report`)로 등록한다.

| Zotero 필드 | 매핑 | 비고 |
|---|---|---|
| 저자(Author) | 발간기관 | `creators: [{creatorType: "author", name: 발간기관}]` (기관저자이므로 `name`, `firstName`/`lastName` 아님) |
| 제목(Title) | 보고서명 | |
| 날짜(Date) | 제출일 | |
| url | 상세페이지 URL | 출처 원칙 준수 |
| abstractNote | report_id, 유적명, 허가번호, 시도/시군구, 판정 근거 스니펫 | 원문 대조용 |
| tags | `needs_review`인 경우 `["확인필요"]` 등 | |

생성 직후 `zotero_key`를 `state/reports.csv`에 즉시 기록한다 (재실행 시
중복 등록 방지 — **먼저 해당 report_id의 `zotero_key`가 이미 채워져 있는지
확인 후 생성**).

### 4-2. 첨부파일 다운로드 — RaonKUpload 프로토콜 (중요)

상세페이지는 `RAONKUpload`라는 위젯(iframe, `title="RAONKUpload Area"`)으로
첨부파일을 노출한다. **첨부파일은 curl/requests로 직접 받을 수 없다** — 위젯이
`kuploadProxy.do`에 청크 단위(약 1MB)로 POST 요청을 보내며 파라미터가
난독화되어 있다. 반드시 **실제 브라우저(Playwright MCP)로 위젯을 조작**해야 한다.

절차:
1. `browser_navigate`로 `https://www.e-minwon.go.kr/ge/ee/getEcexmRptp.do?ecexmRcno={report_id}` 접속 (GET으로 동작함)
2. `browser_snapshot`으로 iframe 내부의 "전체 다운로드" 버튼 ref를 확인
3. `browser_click`으로 클릭 → 확인 다이얼로그 없이 바로 다운로드 시작
4. **파일이 1개면** 원본 파일명 그대로, **2개 이상이면** `download.zip`으로
   묶여서 `.playwright-mcp/` 디렉터리에 저장된다
5. `browser_wait_for`로 완료를 기다린다. 대용량(1GB+)은 5~10분 이상 걸릴 수
   있다 — **짧게 자주 폴링하지 말고** 60~300초 단위로 기다린 뒤 파일 존재
   여부(`ls .playwright-mcp/`)를 확인한다
6. 완료 후 **반드시 3단계에서 저장한 예상 바이트 크기와 실제 다운로드 파일
   크기를 대조**한다. 정확히 일치해야 다음 단계로 진행한다.

**정지(stall) 판별 — 오판 주의:**
- `browser_network_requests`로 `kuploadProxy.do` 요청 개수를 두 시점에서
  비교해 진행 여부를 판단할 수 있지만, **대용량 zip은 요청 카운트가 실제
  진행률을 과소 대표할 수 있다.** 진짜 정지인지 판단하려면 반드시 **완료 후
  실제 파일 크기를 예상치와 대조**해서 확인해야 한다 (네트워크 패널만 보고
  섣불리 실패 처리하지 말 것).
- 진짜로 요청 카운트가 여러 번(2분 이상 간격) 전혀 늘지 않으면 정지로 판단해도
  된다. 이때 `window.stop()`으로 강제 중단을 시도해도 **신뢰할 수 없다** —
  이미 완료된 다운로드가 중단되지 않고 그대로 이어지는 경우가 있었다.
- 정지가 확인되면: **페이지를 새로고침(`browser_navigate` 재호출)한 뒤 한 번만
  재시도**한다. 재시도도 정지하면 `state/failures.log`에 사유를 남기고
  `attach_status=failed`로 표시한 뒤 다음 건으로 넘어간다 (배치 전체를 막지
  않는다). 세션이 오래 유휴 상태였다가 재개된 경우에도 진행 중이던 다운로드가
  멈춰 있을 수 있으니 같은 절차로 재시도한다.

**다권본(본문/부록 분리) 주의:** 탄소연대 등 자연과학분석 자료는 부록 권에만
있는 경우가 흔하다. 첨부파일 목록을 전부 확인하고 전량 내려받을 것 — 목록에
같은 파일명이 두 번 노출되는 경우(발간기관 중복 업로드)는 **다운로드 후 MD5로
바이트 동일성 확인 → 동일하면 1부만 첨부**하고, Zotero 항목에 노트로 그 사실을
남긴다(원칙 2, 출처 명시).

### 4-3. Zotero 첨부

압축을 풀거나(다권본) 파일명을 정리한 뒤, 각 PDF를
`mcp__zotero-mcp__write_item` (action=`import`, `filePath`=절대경로,
`parentItemKey`=zotero_key, `title`=파일명)로 첨부한다.

**전송 오류 처리:** `write_item(import)` 호출이 간헐적으로
`"Streamable HTTP error: ... Parse error"` 를 반환한다. 이 오류의 절반 정도는
**실제로는 임포트에 성공한 상태**다. 오류가 나면 곧바로 재시도하지 말고
`get_item_details`로 해당 파일명이 이미 attachments에 있는지 확인한 뒤,
없을 때만 재시도한다 (있는데 재시도하면 중복 첨부가 생긴다).

### 4-4. 디스크 공간 관리 (반드시 사전 계획할 것)

`write_item(import)`는 파일을 **복사**한다(이동이 아님) — 즉 다운로드한
PDF는 `data/raw/{report_id}/`와 `~/Zotero/storage/{attachmentKey}/` 두 곳에
이중으로 존재하게 된다. 수백 건을 그대로 두면 실사용 용량의 2배가 필요해
디스크가 가득 찬다(이 스킬을 만든 세션에서 실제로 ENOSPC로 전체 배치가
멈춘 적이 있다).

**권장 절차 (Zotero 클라우드 파일 동기화가 켜져 있고 완료된 경우에만 적용):**
1. 매 건(또는 15건마다) 첨부 성공 직후 `data/raw/{report_id}/`를 `rm -rf`
2. `~/Zotero/storage/{attachmentKey}/{filename}` 쪽은 **폴더명을 추측해서
   지우지 말고**, 반드시 `get_item_details`(또는 `get_collection_items`)로
   `attachments[].path`를 조회해 확인한 뒤:
   - 파일이 실제로 존재하는지 확인
   - `rm -f`로 파일만 삭제 (DB 레코드는 그대로 남음 — Zotero가 나중에
     클라우드에서 다시 받아올 수 있다)
   - `rmdir`로 빈 폴더 정리
3. `df -h`로 여유 공간을 재확인
4. 대용량 배치(1GB+ 다권본)를 처리하기 전에는 정리 주기를 15건보다 짧게
   앞당긴다 — 여유 공간이 다음 최대 건 크기의 2배 밑으로 떨어지면 즉시 정리

**이 정리는 Zotero 클라우드/파일 동기화가 켜져 있고 이미 동기화 완료된
경우에만 안전하다.** 그렇지 않다면 사용자에게 먼저 확인할 것 — 로컬 사본을
지우면 미동기화 파일은 복구할 수 없다.

### 4-5. 진행 상태 기록 (재개 가능성)

`state/attachment_progress.csv` (열: `report_id, 보고서명, zotero_key,
attach_status, note`)를 매 건 처리 직후 갱신한다. `attach_status`는
`pending` / `attached` / `failed` 세 값만 쓴다. 재실행 시 `pending`과
`failed`만 처리 대상으로 삼는다 — 이미 `attached`인 건은 건드리지 않는다
(재복사로 인한 중복 첨부 방지).

---

## 배치 처리 원칙 (전 단계 공통)

- **큰 배치는 반드시 중간에 끊긴다.** 매 건 상태를 CSV에 기록하고, 재실행 시
  미완료 건만 처리하도록 스크립트/워크플로를 설계한다.
- **실패는 건너뛰고 로그에 사유를 남긴다.** 한 건의 실패가 전체 배치를 막지
  않게 한다.
- **먼저 소규모(예: 30건)를 처리하고 사람이 원문과 대조해 정확도를 검증한
  뒤** 나머지를 처리한다. 특히 2단계 필터링 로직은 프로젝트마다 조건이
  달라지므로, 소규모 검증 없이 전체를 돌리면 잘못된 조건으로 대량 오분류될
  위험이 있다.

## 포함된 파일

```
chadb-to-zotero/
├── SKILL.md                          이 파일
├── README.md                         GitHub 배포용 개요
├── scripts/
│   ├── common.py                     HTTP/CSV 공통 유틸 (CTPV_CODES는 예시)
│   ├── collect_list.py               1단계: 목록 수집
│   ├── fetch_detail.py               2단계: 상세조회 + 조건 필터링 (조건은 예시)
│   └── estimate_attachment_size.py   3단계: 첨부파일 용량 사전조사
└── templates/
    ├── reports.csv.header            state/reports.csv 헤더 템플릿
    └── attachment_progress.csv.header state/attachment_progress.csv 헤더 템플릿
```

4단계(Zotero 등록/첨부/디스크 관리/정지 재시도)는 Playwright·Zotero MCP
도구를 대화형으로 조작하는 절차이므로 별도 스크립트가 아니라 위 4단계 설명을
그대로 절차서로 따른다.
