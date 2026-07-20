"""1단계: e-minwon.go.kr 목록 수집.

예시 설정: (서울, 경기, 강원, 충북) x (2024, 2025, 2026), 충북은 시군구가
청주/충주인 것만 유지. 아래 TARGET_* 상수와 시군구 필터를 프로젝트 조건에
맞게 고쳐서 쓸 것 (이 값들은 하드코딩된 예시일 뿐이다).
페이지 조회마다 즉시 state/reports.csv에 append (status=pending).
"""
import re
import sys
import time

import requests
from bs4 import BeautifulSoup

import common

# ==== 프로젝트별로 고칠 부분 ====
TARGET_YEARS = ["2024", "2025", "2026"]
TARGET_SIDO = ["서울", "경기", "강원", "충북"]
CHUNGBUK_SGG_FILTER = ("청주", "충주")  # 시군구 세부 필터가 필요 없으면 제거
# ================================

TOTAL_RE = re.compile(r"전체\s*([\d,]+)\s*건\s*(\d+)\s*/\s*(\d+)")
ONCLICK_RE = re.compile(r"dataSelected\('([^']+)'\)")


def parse_list_page(html: str, sido_label: str):
    soup = BeautifulSoup(html, "lxml")
    count_span = soup.find("span", class_="bs_count")
    total_count = total_page = None
    if count_span:
        m = TOTAL_RE.search(count_span.get_text())
        if m:
            total_count = int(m.group(1).replace(",", ""))
            total_page = int(m.group(3))

    rows = []
    for tr in soup.select("tr.list_tr"):
        tds = tr.find_all("td")
        if len(tds) < 7:
            continue
        seq, permit_no, title_td, biz_nm, org_nm, sido_sgg, submit_date = tds[:7]
        a = title_td.find("a")
        if not a:
            continue
        onclick = a.get("onclick") or a.get("OnClick") or ""
        m = ONCLICK_RE.search(onclick)
        if not m:
            continue
        report_id = m.group(1)
        sido_sgg_text = sido_sgg.get_text(strip=True)
        parts = sido_sgg_text.split()
        sgg = parts[1] if len(parts) > 1 else ""

        if sido_label == "충북" and not any(k in sgg for k in CHUNGBUK_SGG_FILTER):
            continue

        rows.append({
            "report_id": report_id,
            "보고서명": a.get_text(strip=True),
            "발간기관": org_nm.get_text(strip=True),
            "제출일": submit_date.get_text(strip=True),
            "시도": sido_label,
            "시군구": sgg,
            "유적명": biz_nm.get_text(strip=True),
            "허가번호": permit_no.get_text(strip=True),
            "유적성격": "",
            "시대구분": "",
            "원문스니펫": "",
            "첨부파일목록": "",
            "상세URL": f"{common.DETAIL_URL}?ecexmRcno={report_id}",
            "status": "pending",
            "zotero_key": "",
        })
    return rows, total_page


def collect(sido_label: str, year: str, session: requests.Session):
    ctpv_code = common.CTPV_CODES[sido_label]
    page = 1
    collected = 0
    while True:
        try:
            html = common.post_list(ctpv_code, year, page, session)
        except requests.RequestException as e:
            common.log_failure(f"list fetch failed sido={sido_label} year={year} page={page}: {e}")
            break

        try:
            rows, total_page = parse_list_page(html, sido_label)
        except Exception as e:
            common.log_failure(f"list parse failed sido={sido_label} year={year} page={page}: {e}")
            break

        if rows:
            common.append_rows(rows)
            collected += len(rows)

        print(f"  [{sido_label} {year}] page {page}/{total_page} -> +{len(rows)} (누계 {collected})")

        if not total_page or page >= total_page:
            break
        page += 1
        time.sleep(0.4)

    return collected


def main():
    common.ensure_csv()
    session = requests.Session()
    grand_total = 0
    for sido in TARGET_SIDO:
        for year in TARGET_YEARS:
            print(f"=== {sido} {year} 수집 시작 ===")
            n = collect(sido, year, session)
            grand_total += n
            time.sleep(0.4)
    print(f"\n총 수집 건수: {grand_total}")


if __name__ == "__main__":
    main()
