# chadb-to-zotero

Claude Code Skill — 국가유산청(문화재청) 발굴조사보고서 데이터베이스
([e-minwon.go.kr](https://www.e-minwon.go.kr/html/HtmlPage.do?pg=/seek/svmnctrdlist03.jsp&mn=NS_03_13_02))에서 조건에 맞는 보고서를 수집해 서지정보와 첨부 PDF 전체를 Zotero에 등록하는 4단계 파이프라인을 Claude Code가 따라 할 수 있도록 정리한 스킬입니다.

실제로 수백 건 규모의 보고서(다권본 포함, 건당 최대 ~2GB)를 처리하며 겪은 문제들 — 세션 끊김, 다운로드 정지, 디스크 용량 초과, 중복 첨부 — 을 재현·완화하는 절차를 담고 있습니다.

## 설치

이 저장소(또는 압축 해제한 `chadb-to-zotero/` 폴더)를 프로젝트의 스킬 디렉터리에 두면 Claude Code가 인식합니다. 예:

```
your-project/
  .claude/
    skills/
      chadb-to-zotero/   <- 이 폴더를 그대로 복사
        SKILL.md
        scripts/
        templates/
```

(개인용 전역 스킬로 쓰려면 `~/.claude/skills/chadb-to-zotero/`에 둡니다.)

## 사전 준비

- Python 3 + `requests`, `beautifulsoup4`, `lxml`
- Playwright MCP 서버 (첨부파일은 브라우저 자동화로만 받을 수 있음)
- [Zotero MCP](https://github.com/cookjohn/zotero-mcp) 서버 (로컬 Zotero 데스크톱 앱 실행 중)
- 등록 대상 Zotero 컬렉션을 미리 생성

## 사용법

Claude Code에서 "국가유산청 발굴조사보고서에서 [조건]에 맞는 보고서를 수집해서 Zotero [컬렉션명]에 등록해줘" 같은 요청을 하면 스킬이 자동으로 매칭됩니다. 자세한 4단계 절차, 필터 조건을 프로젝트에 맞게 고치는 방법, 디스크 관리 전략은 [`SKILL.md`](./SKILL.md)를 참고하세요.

`scripts/` 안의 1~3단계 스크립트는 상단에 `==== 프로젝트별로 고칠 부분 ====` 로 표시된 상수(대상 연도/시도, 필터 조건, 시/도 코드)만 고치면 재사용할 수 있습니다. 4단계(Zotero 등록/첨부/디스크 정리)는 스크립트가 아니라 MCP 도구를 쓰는 대화형 절차이며 `SKILL.md`에 상세히 기술되어 있습니다.

## 알려진 함정 (SKILL.md에 상세 기술)

- 첨부파일은 `RaonKUpload`라는 자바스크립트 위젯을 거쳐 청크 전송되므로
  `curl`/`requests`로 직접 받을 수 없음 — 반드시 실제 브라우저 필요
- `write_item(import)`는 파일을 **복사**하므로 로컬 다운로드본과 Zotero 저장소 두 곳에 이중으로 쌓임 — 방치하면 디스크가 가득 참
- 대용량 다운로드는 네트워크 요청 수만으로 정지 여부를 판단하면 오판할 수 있음 — 최종적으로는 파일 크기 대조로 검증
- Zotero MCP의 `write_item` 호출이 간헐적으로 파싱 오류를 반환하는데, 실제로는 절반 정도 성공한 상태 — 무조건 재시도하면 중복 첨부가 생김

## 라이선스

MIT