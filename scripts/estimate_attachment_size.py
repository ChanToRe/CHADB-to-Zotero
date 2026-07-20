"""첨부파일 용량 사전 조사 (다운로드 없이).

status=zotero_registered 인 167건에 대해 상세페이지를 GET으로 조회,
AddUploadedFile(...) 호출에서 파일명/바이트크기를 파싱해
state/attachment_sizes.csv 에 기록한다. 실제 다운로드는 하지 않는다.
"""
import csv
import os
import re
import time

import requests

import common

ADD_FILE_RE = re.compile(
    r'AddUploadedFile\(\'\d+\',\s*"([^"]+)"\s*,\s*"[^"]*"\s*,\s*"(\d+)"'
)

OUT_CSV = os.path.join(common.STATE_DIR, "attachment_sizes.csv")
OUT_FIELDS = ["report_id", "보고서명", "파일명", "크기바이트"]


def fetch_detail_get(report_id: str, session: requests.Session) -> str:
    resp = session.get(
        common.DETAIL_URL,
        params={"ecexmRcno": report_id},
        headers=common.HEADERS,
        timeout=20,
    )
    resp.raise_for_status()
    resp.encoding = "utf-8"
    return resp.text


def main():
    rows = common.read_rows()
    targets = [r for r in rows if r.get("status") == "zotero_registered"]
    print(f"대상: {len(targets)}건")

    session = requests.Session()
    out_rows = []
    grand_total = 0
    per_report_total = {}
    no_match = []

    for i, row in enumerate(targets, 1):
        report_id = row["report_id"]
        try:
            html = fetch_detail_get(report_id, session)
        except requests.RequestException as e:
            common.log_failure(f"size probe fetch failed report_id={report_id}: {e}")
            continue

        matches = ADD_FILE_RE.findall(html)
        if not matches:
            no_match.append(report_id)
            continue

        report_total = 0
        for fname, size_str in matches:
            size = int(size_str)
            report_total += size
            grand_total += size
            out_rows.append({
                "report_id": report_id,
                "보고서명": row["보고서명"],
                "파일명": fname,
                "크기바이트": size,
            })
        per_report_total[report_id] = report_total

        print(f"[{i}/{len(targets)}] {report_id} {row['보고서명'][:30]:30s} "
              f"{len(matches)}개 파일, {report_total/1e6:.1f}MB")
        time.sleep(0.3)

    os.makedirs(common.STATE_DIR, exist_ok=True)
    with open(OUT_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=OUT_FIELDS)
        writer.writeheader()
        writer.writerows(out_rows)

    print("\n=== 요약 ===")
    print(f"파싱 성공: {len(per_report_total)}건 / 실패(매치없음): {len(no_match)}건")
    print(f"총 첨부파일 개수: {len(out_rows)}")
    print(f"총 용량: {grand_total/1e9:.2f} GB ({grand_total:,} bytes)")
    if per_report_total:
        sizes = sorted(per_report_total.values())
        n = len(sizes)
        print(f"건당 평균: {grand_total/n/1e6:.1f} MB")
        print(f"건당 중앙값: {sizes[n//2]/1e6:.1f} MB")
        print(f"건당 최대: {sizes[-1]/1e6:.1f} MB")
    if no_match:
        print("매치 실패 report_id:", no_match)


if __name__ == "__main__":
    main()
