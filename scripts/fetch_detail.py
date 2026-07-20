"""2단계: 상세조회 + 조건 필터링.

status=pending인 건에 대해 getEcexmRptp.do를 호출,
"유적성격/시대구분" 텍스트를 파싱해 조건에 맞는지 기계적으로 판정한다.

예시 조건: 유적성격에 "생활유적" 포함 AND 시대구분에 아래 키워드 중 하나 포함
TARGET_PERIODS = 철기, 삼한, 원삼국, 삼국, 백제
아래 TARGET_LIFE / TARGET_PERIODS / KNOWN_NONTARGET_PERIODS는 이 예시 조건에
맞춘 하드코딩 값이다 — 다른 조건(예: 유적성격=고분, 시대=조선시대)으로 쓰려면
프로젝트에 맞게 고칠 것. 판정 로직의 세 갈래 원칙(matched/excluded/needs_review)
자체는 유지할 것을 권장한다.
"""
import re
import sys
import time

import requests
from bs4 import BeautifulSoup

import common

# ==== 프로젝트별로 고칠 부분 ====
TARGET_LIFE = "생활유적"
TARGET_PERIODS = ["철기", "삼한", "원삼국", "삼국", "백제"]

# 목표 시대와 무관함이 명백한, 이미 확인된 시대구분 값들.
# 이 값들로만 구성된 범위는 needs_review가 아니라 excluded로 분류한다.
KNOWN_NONTARGET_PERIODS = [
    "구석기시대", "신석기시대", "청동기시대", "구석기/중석기",
    "통일신라시대", "발해", "통일신라/발해", "고려시대", "조선시대",
    "근대/일제강점기", "현대",
]
# ================================

PAIR_RE = re.compile(r"([^()<>\n]+?)\(([^()]+?)\)")
FILE_RE = re.compile(r'"fileExtnNm"\s*:\s*"([^"]+)"')


def sidae_tokens_known_nontarget(sidae: str) -> bool:
    """범위 문자열의 모든 토큰(~로 구분)이 KNOWN_NONTARGET_PERIODS 중 하나에 해당하면 True."""
    tokens = [t.strip() for t in sidae.split("~") if t.strip()]
    if not tokens:
        return False
    return all(any(p == t for p in KNOWN_NONTARGET_PERIODS) for t in tokens)


def parse_detail(html: str):
    """returns (유적성격/시대구분 원문 pairs, 원문 전체 텍스트, 첨부파일명 목록)"""
    soup = BeautifulSoup(html, "lxml")
    pairs = []
    snippet = ""
    for th in soup.find_all("th"):
        if "유적성격" in th.get_text():
            td = th.find_next_sibling("td")
            if td:
                snippet = td.get_text("\n", strip=True)
                for line in snippet.split("\n"):
                    line = line.strip()
                    if not line:
                        continue
                    m = PAIR_RE.match(line)
                    if m:
                        pairs.append((m.group(1).strip(), m.group(2).strip()))
                    else:
                        pairs.append((line, ""))
            break

    filenames = FILE_RE.findall(html)
    return pairs, snippet, filenames


def judge(pairs):
    """returns status: 'matched' | 'needs_review' | 'excluded', matched 유적성격/시대구분 문자열"""
    life_lines = [(seong, sidae) for seong, sidae in pairs if TARGET_LIFE in seong]
    if not life_lines:
        return "excluded", ""

    for seong, sidae in life_lines:
        if any(p in sidae for p in TARGET_PERIODS):
            return "matched", f"{seong}({sidae})"

    # 목표 시대 키워드는 없으나, 알려진 비목표 시대값으로만 구성된 범위면 확실히 제외
    if all(sidae_tokens_known_nontarget(sidae) for _, sidae in life_lines):
        joined = "; ".join(f"{s}({d})" for s, d in life_lines)
        return "excluded", joined

    # 인식되지 않은/불확실한 시대값이 섞여 있음 -> 애매 -> needs_review
    joined = "; ".join(f"{s}({d})" for s, d in life_lines)
    return "needs_review", joined


def main():
    rows = common.read_rows()
    limit = None
    if len(sys.argv) > 1:
        limit = int(sys.argv[1])

    session = requests.Session()
    processed = 0
    for row in rows:
        if row.get("status") != "pending":
            continue
        if limit is not None and processed >= limit:
            break

        report_id = row["report_id"]
        try:
            html = common.post_detail(report_id, session)
        except requests.RequestException as e:
            common.log_failure(f"detail fetch failed report_id={report_id}: {e}")
            row["status"] = "failed"
            processed += 1
            continue

        try:
            pairs, snippet, filenames = parse_detail(html)
            status, matched_str = judge(pairs)
        except Exception as e:
            common.log_failure(f"detail parse failed report_id={report_id}: {e}")
            row["status"] = "failed"
            processed += 1
            continue

        row["유적성격"] = matched_str if status == "matched" else "; ".join(f"{s}({d})" for s, d in pairs if TARGET_LIFE in s)
        row["시대구분"] = ", ".join(sorted(set(sidae for _, sidae in pairs))) if pairs else ""
        row["원문스니펫"] = snippet
        row["첨부파일목록"] = "; ".join(filenames)
        row["status"] = status

        print(f"[{status}] {report_id} {row['보고서명'][:30]:30s} <- {snippet[:60]}")
        processed += 1
        time.sleep(0.3)

    common.write_all_rows(rows)
    print(f"\n처리 건수: {processed}")


if __name__ == "__main__":
    main()
