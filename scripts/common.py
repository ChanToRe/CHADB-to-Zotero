"""공통 HTTP/CSV 유틸리티. e-minwon.go.kr 발굴조사보고서 API 래퍼."""
import csv
import os
import time
import requests

BASE = "https://www.e-minwon.go.kr"
LIST_URL = f"{BASE}/ge/ee/getListEcexmRptp.do"
DETAIL_URL = f"{BASE}/ge/ee/getEcexmRptp.do"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0 Safari/537.36",
}

# selectCtpv 값. 아래 4개만 실제 확인된 값이다 (추정 금지 원칙).
# 다른 시/도가 필요하면 목록 페이지의 <select name="selectCtpv"> 옵션을 직접
# 확인해서 채워 넣을 것.
CTPV_CODES = {
    "서울": "11",
    "경기": "31",
    "강원": "51",
    "충북": "33",
}

STATE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "state")
REPORTS_CSV = os.path.join(STATE_DIR, "reports.csv")
FAILURES_LOG = os.path.join(STATE_DIR, "failures.log")

CSV_FIELDS = [
    "report_id", "보고서명", "발간기관", "제출일", "시도", "시군구",
    "유적명", "허가번호", "유적성격", "시대구분", "원문스니펫",
    "첨부파일목록", "상세URL", "status", "zotero_key",
]


def log_failure(reason: str):
    os.makedirs(STATE_DIR, exist_ok=True)
    with open(FAILURES_LOG, "a", encoding="utf-8") as f:
        f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}\t{reason}\n")


def ensure_csv():
    os.makedirs(STATE_DIR, exist_ok=True)
    if not os.path.exists(REPORTS_CSV):
        with open(REPORTS_CSV, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
            writer.writeheader()


def append_rows(rows):
    ensure_csv()
    with open(REPORTS_CSV, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in CSV_FIELDS})


def read_rows():
    ensure_csv()
    with open(REPORTS_CSV, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_all_rows(rows):
    ensure_csv()
    with open(REPORTS_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in CSV_FIELDS})


def post_list(ctpv_code: str, year: str, page: int, session: requests.Session):
    data = {
        "txtExcmNo": "",
        "txtRptNm": "",
        "txtBizNm": "",
        "txtOrgNm": "",
        "selectCtpv": ctpv_code,
        "selectSgg": "",
        "selectYr": year,
        "currentPageNo": str(page),
        "ecexmRcno": "",
    }
    resp = session.post(LIST_URL, data=data, headers=HEADERS, timeout=20)
    resp.raise_for_status()
    resp.encoding = "utf-8"
    return resp.text


def post_detail(report_id: str, session: requests.Session):
    data = {"ecexmRcno": report_id}
    resp = session.post(DETAIL_URL, data=data, headers=HEADERS, timeout=20)
    resp.raise_for_status()
    resp.encoding = "utf-8"
    return resp.text
