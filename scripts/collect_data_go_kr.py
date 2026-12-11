#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
공공데이터포털(data.go.kr) 오픈API 수집기 — archive-docent

수집 대상 서비스
  civil    : 민원정책 질의응답 조회서비스 (PolicyQnaList / PolicyQnaItem)
  proposal : 공개제안 조회서비스      (OpenProposalList / OpenProposalItem)

동작 원리
  1) 목록 API로 ID 목록을 확보하고(다일간 이어서 수행 가능), 상세 API로 1건씩 본문을 받는다.
  2) 서비스별 일일 호출 한도(기본 10,000)를 로컬 카운터 + 응답 헤더(X-RateLimit-*)로 이중 관리한다.
  3) 실행할 때마다 "신규 증분 → 오래된 미답변 갱신 → 백필 목록 열거 → 백필 상세 적재" 순으로
     남은 예산을 배분하므로, 며칠씩 건너뛰어도(최대 1주 가정) 누락 없이 이어서 적재된다.

사용법
  python3 scripts/collect_data_go_kr.py status
  python3 scripts/collect_data_go_kr.py smoke --details 50
  python3 scripts/collect_data_go_kr.py run --budget 9700

의존성: 표준 라이브러리만 사용 (Python 3.11+)
"""

from __future__ import annotations

import argparse
import concurrent.futures
import contextlib
import gzip
import html
import json
import math
import os
import random
import re
import sqlite3
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Iterable, Sequence

try:
    from zoneinfo import ZoneInfo

    KST = ZoneInfo("Asia/Seoul")
except Exception:  # pragma: no cover - 매우 오래된 파이썬
    from datetime import timezone

    KST = timezone(timedelta(hours=9))

# --------------------------------------------------------------------------- #
# 상수 / 설정
# --------------------------------------------------------------------------- #

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB_PATH = ROOT / "data" / "datasets.sqlite3"
ENV_PATH = ROOT / ".env"

HTTP_TIMEOUT = 60          # 목록 API가 과거 데이터에서 4~6초 걸리므로 여유 있게
DETAIL_MAX_ATTEMPTS = 3    # 상세 호출 누적 실패 허용 횟수
DEFAULT_DAILY_LIMIT = 10_000   # 공공데이터포털 개발계정: 서비스당 1일 트래픽
# 중요(실측): 공공데이터포털은 "API 오퍼레이션"별로 일일 트래픽을 따로 센다.
#   예) OpenProposal: 목록 API 10,000 / 상세 API 10,000 (서로 별개)
#       CivilPolicy  : 목록 API 10,000 / 상세 API 10,000
#   잔여량은 응답 헤더 X-RateLimit-Remaining 로 확인 가능.
API_KINDS = ("list", "item")
DEFAULT_BUDGET = 9_700         # 오퍼레이션별 1일 목표 호출 수
DEFAULT_RESERVE = 60           # 헤더 잔여량 기반 안전 여유분
DEFAULT_RATE_PER_SEC = 20.0    # 서비스당 초당 요청 수 (문서상 최대 30 TPS의 2/3)
USER_AGENT = "archive-docent-collector/1.0 (+educational toy project)"

# 목록 윈도우를 이 크기 이하로 쪼갠다.
#   - OpenProposal은 1회 응답 최대 50행이라 한 페이지씩 넘겨야 한다.
#   - 과거 데이터에서 페이지네이션이 깊어지면(약 2.3만 행 부근) 응답이 비는 현상이
#     있어, 윈도우당 행 수를 17,500으로 제한해 항상 안전한 구간에서만 페이지를 넘긴다.
MAX_LIST_WINDOW_ROWS = 17_500

# 상세 조회 우선순위/갱신 정책
REFRESH_MIN_AGE_DAYS = 7        # 마지막 확인 후 이 기간이 지난 미완료 제안은 재확인
REFRESH_WINDOW_DAYS = 365       # 최근 1년 내 제안만 재확인 대상
REFRESH_BUDGET_DEFAULT = 200    # 실행 1회당 재확인에 쓸 최대 호출 수
INCREMENTAL_OVERLAP_DAYS = 2    # 마지막 실행일 기준 겹쳐 조회할 여유 일수
INCREMENTAL_RESCAN_DAYS = 30    # 실행할 때마다 다시 훑는 최근 일수(지연 반영 데이터 대응)
FIRST_INCREMENTAL_LOOKBACK_DAYS = 9
MAX_WINDOW_ATTEMPTS = 3       # 목록 윈도우 열거 재시도 횟수(이후 결손 수용)


# --------------------------------------------------------------------------- #
# 공통 유틸
# --------------------------------------------------------------------------- #

def now_kst() -> datetime:
    return datetime.now(KST)


def ts_kst(dt: datetime | None = None) -> str:
    return (dt or now_kst()).isoformat(timespec="seconds")


def today_kst() -> date:
    return now_kst().date()


def d2s(d: date) -> str:
    return d.strftime("%Y-%m-%d")


def s2d(s: str) -> date:
    return date.fromisoformat(s)


def d2api(d: date) -> str:
    return d.strftime("%Y%m%d")


def norm_regdate(raw: Any) -> str | None:
    """'20261208175527' / '2026.12.08. 17:55:27' 등을 'YYYYMMDDHHMMSS'로 통일."""
    if not raw:
        return None
    digits = re.sub(r"\D", "", str(raw))
    if len(digits) >= 14:
        return digits[:14]
    if len(digits) == 8:
        return digits + "000000"
    return digits or None


def clean_text(raw: Any) -> str | None:
    """HTML 엔티티/태그를 정리해 후속 자동화에서 쓰기 좋은 평문으로 만든다."""
    if raw is None:
        return None
    text = str(raw)
    if not text.strip():
        return None
    text = html.unescape(text)                              # &apos; &lt;br /&gt; &quot; &nbsp;
    text = re.sub(r"(?i)<br\s*/?>", "\n", text)
    text = re.sub(r"<[^>]+>", "", text)                     # 남은 태그 제거
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\xa0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = "\n".join(line.strip() for line in text.split("\n"))
    text = text.strip()
    return text or None


def jdump(obj: Any) -> str | None:
    if obj is None:
        return None
    return json.dumps(obj, ensure_ascii=False)


def gz_dump(obj: Any) -> bytes:
    return gzip.compress(json.dumps(obj, ensure_ascii=False).encode("utf-8"), 6)


def load_dotenv(path: Path) -> None:
    """의존성 없는 최소한의 .env 로더. 이미 설정된 환경변수는 건드리지 않는다."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


def decode_service_key(key: str) -> str:
    """문서에 URL-encoded 형태로 적힌 키를 넣어도 동작하도록 정규화한다."""
    key = key.strip()
    if re.search(r"%[0-9A-Fa-f]{2}", key):
        return urllib.parse.unquote(key)
    return key


def fmt_int(n: int | None) -> str:
    return "-" if n is None else f"{n:,}"


# --------------------------------------------------------------------------- #
# 서비스 정의
# --------------------------------------------------------------------------- #

@dataclass(frozen=True)
class ServiceSpec:
    key: str
    label: str
    list_url: str
    item_url: str
    id_field: str
    history_start: date
    page_size: int
    paginated: bool
    # 목록 행 → 상세 요청에 필요한 추가 파라미터 필드 이름들
    item_extra_fields: tuple[str, ...] = ()


SERVICES: dict[str, ServiceSpec] = {
    "civil": ServiceSpec(
        key="civil",
        label="민원정책질의응답",
        list_url="https://apis.data.go.kr/1140100/CivilPolicyQnaService/PolicyQnaList",
        item_url="https://apis.data.go.kr/1140100/CivilPolicyQnaService/PolicyQnaItem",
        id_field="faqNo",
        history_start=date(2020, 1, 1),
        page_size=20_000,   # 실측: 연도 윈도우(15,771행)를 1회 호출로 수신 가능
        paginated=False,
        item_extra_fields=("dutySctnNm",),
    ),
    "proposal": ServiceSpec(
        key="proposal",
        label="공개제안",
        list_url="https://apis.data.go.kr/1140100/OpenProposalService2/OpenProposalList",
        item_url="https://apis.data.go.kr/1140100/OpenProposalService2/OpenProposalItem",
        id_field="petiNo",
        history_start=date(2002, 1, 1),
        page_size=50,       # 실측: 파라미터를 크게 줘도 최대 50행(하드캡)
        paginated=True,
        item_extra_fields=(),
    ),
}


# --------------------------------------------------------------------------- #
# 예외 / 동시성 도구
# --------------------------------------------------------------------------- #

class CollectorError(Exception):
    pass


class BudgetExhausted(CollectorError):
    """이번 실행 예산 소진."""


class QuotaExceeded(CollectorError):
    """서비스 일일 쿼터 소진(또는 서버 잔여량 위험 수준)."""


class TransientError(CollectorError):
    """일시 오류(재시도 대상)."""


class FatalApiError(CollectorError):
    """인증/권한 등 재시도로 풀리지 않는 오류."""


class RateLimiter:
    """호출 간 최소 간격을 보장하는 단순 토큰 버킷."""

    def __init__(self, rate_per_sec: float) -> None:
        self._interval = 1.0 / rate_per_sec
        self._lock = threading.Lock()
        self._next_allowed = 0.0

    def acquire(self) -> None:
        with self._lock:
            now = time.monotonic()
            wait = self._next_allowed - now
            base = max(now, self._next_allowed)
            self._next_allowed = base + self._interval
        if wait > 0:
            time.sleep(wait)


# --------------------------------------------------------------------------- #
# DB
# --------------------------------------------------------------------------- #

SCHEMA = """
PRAGMA journal_mode=WAL;
PRAGMA synchronous=NORMAL;

CREATE TABLE IF NOT EXISTS meta (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS api_usage (
    service TEXT NOT NULL,
    kind    TEXT NOT NULL,          -- list | item
    day     TEXT NOT NULL,
    calls   INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (service, kind, day)
);

CREATE TABLE IF NOT EXISTS quota_observation (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    service     TEXT NOT NULL,
    kind        TEXT,
    observed_at TEXT NOT NULL,
    remaining   INTEGER,
    limit_n     INTEGER
);

-- 백필용 목록 열거 윈도우(연 단위로 생성 후 필요하면 반으로 쪼갬)
CREATE TABLE IF NOT EXISTS list_window (
    service      TEXT NOT NULL,
    start_date   TEXT NOT NULL,
    end_date     TEXT NOT NULL,
    state        TEXT NOT NULL DEFAULT 'pending',   -- pending | done
    pages_done   INTEGER NOT NULL DEFAULT 0,
    attempts     INTEGER NOT NULL DEFAULT 0,
    expected_rows INTEGER,
    fetched_rows INTEGER NOT NULL DEFAULT 0,
    enumerated_at TEXT,
    PRIMARY KEY (service, start_date, end_date)
);
CREATE INDEX IF NOT EXISTS ix_window_pending ON list_window(service, state, end_date DESC);

CREATE TABLE IF NOT EXISTS civil_list (
    faq_no       TEXT PRIMARY KEY,
    duty_sctn_nm TEXT NOT NULL,
    title        TEXT,
    anc_code     TEXT,
    anc_name     TEXT,
    reg_date     TEXT,
    first_seen_at TEXT NOT NULL,
    last_seen_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS proposal_list (
    peti_no     TEXT NOT NULL,
    anc_name    TEXT NOT NULL,
    title       TEXT,
    reg_date    TEXT,
    status_code TEXT,
    status_name TEXT,
    first_seen_at TEXT NOT NULL,
    last_seen_at  TEXT NOT NULL,
    PRIMARY KEY (peti_no, anc_name)
);
CREATE INDEX IF NOT EXISTS ix_proposal_list_reg ON proposal_list(reg_date);
CREATE INDEX IF NOT EXISTS ix_proposal_list_petino ON proposal_list(peti_no);

-- 상세 호출 대기열 (state: pending | done | not_found | deferred | failed)
CREATE TABLE IF NOT EXISTS fetch_queue (
    service    TEXT NOT NULL,
    item_key   TEXT NOT NULL,
    state      TEXT NOT NULL DEFAULT 'pending',
    sort_key   TEXT,
    attempts   INTEGER NOT NULL DEFAULT 0,
    last_error TEXT,
    queued_at  TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (service, item_key)
);
CREATE INDEX IF NOT EXISTS ix_queue_pick ON fetch_queue(service, state, sort_key DESC);

CREATE TABLE IF NOT EXISTS civil_item (
    faq_no        TEXT PRIMARY KEY,
    duty_sctn_nm  TEXT,
    qna_title     TEXT,
    question_text TEXT,
    answer_text   TEXT,
    anc_name      TEXT,
    dept_name     TEXT,
    reg_date      TEXT,
    anc_code      TEXT,
    dept_code     TEXT,
    law_list_json TEXT,
    subj_list_json TEXT,
    raw_gz        BLOB,
    fetched_at    TEXT NOT NULL,
    last_checked_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS proposal_item (
    peti_no        TEXT PRIMARY KEY,
    title          TEXT,
    content_text   TEXT,
    reg_date       TEXT,
    anc_name       TEXT,
    anc_code       TEXT,
    peter_name     TEXT,
    summary        TEXT,
    improve_idea   TEXT,
    effect_text    TEXT,
    contribution   TEXT,
    recom_cnt      TEXT,
    anc_main_yn    TEXT,
    peti_status    TEXT,
    sec_status     TEXT,
    inst_rcpt_sn   TEXT,
    file_list_json TEXT,
    answer_list_json TEXT,
    answer_text    TEXT,
    raw_gz         BLOB,
    fetched_at     TEXT NOT NULL,
    last_checked_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_proposal_refresh
    ON proposal_item(peti_status, last_checked_at);
CREATE INDEX IF NOT EXISTS ix_proposal_reg ON proposal_item(reg_date);

CREATE TABLE IF NOT EXISTS run_log (
    run_id     TEXT PRIMARY KEY,
    mode       TEXT NOT NULL,
    started_at TEXT NOT NULL,
    ended_at   TEXT,
    summary    TEXT
);
"""


class Store:
    """SQLite 저장소. 스레드 안전성을 위해 모든 DB 쓰기는 메인 스레드에서만 한다."""

    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self.conn = sqlite3.connect(path, timeout=60)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        columns = [row[1] for row in self.conn.execute("PRAGMA table_info(quota_observation)")]
        if "kind" not in columns:
            self.conn.execute("ALTER TABLE quota_observation ADD COLUMN kind TEXT")
        win_columns = [row[1] for row in self.conn.execute("PRAGMA table_info(list_window)")]
        if "attempts" not in win_columns:
            self.conn.execute(
                "ALTER TABLE list_window ADD COLUMN attempts INTEGER NOT NULL DEFAULT 0"
            )
        self.conn.commit()

    # -- meta -------------------------------------------------------------
    def get_meta(self, key: str) -> str | None:
        row = self.conn.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        return row["value"] if row else None

    def set_meta(self, key: str, value: str) -> None:
        self.conn.execute(
            "INSERT INTO meta(key,value) VALUES(?,?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, value),
        )
        self.conn.commit()

    # -- usage / quota (API 오퍼레이션 단위) ------------------------------
    def api_usage_get(self, service: str, kind: str, day: str) -> int:
        row = self.conn.execute(
            "SELECT calls FROM api_usage WHERE service=? AND kind=? AND day=?",
            (service, kind, day),
        ).fetchone()
        return int(row["calls"]) if row else 0

    def api_usage_add(self, service: str, kind: str, day: str, calls: int) -> None:
        self.conn.execute(
            "INSERT INTO api_usage(service,kind,day,calls) VALUES(?,?,?,?) "
            "ON CONFLICT(service,kind,day) DO UPDATE SET calls=calls+excluded.calls",
            (service, kind, day, calls),
        )
        self.conn.commit()

    def api_usage_set(self, service: str, kind: str, day: str, calls: int) -> None:
        self.conn.execute(
            "INSERT INTO api_usage(service,kind,day,calls) VALUES(?,?,?,?) "
            "ON CONFLICT(service,kind,day) DO UPDATE SET calls=excluded.calls",
            (service, kind, day, calls),
        )
        self.conn.commit()

    def quota_observe(
        self, service: str, kind: str, remaining: int | None, limit_n: int | None
    ) -> None:
        self.conn.execute(
            "INSERT INTO quota_observation(service,kind,observed_at,remaining,limit_n) "
            "VALUES(?,?,?,?,?)",
            (service, kind, ts_kst(), remaining, limit_n),
        )
        self.conn.commit()

    def last_quota_remaining(self, service: str, kind: str) -> int | None:
        row = self.conn.execute(
            "SELECT remaining FROM quota_observation WHERE service=? AND kind=? "
            "ORDER BY id DESC LIMIT 1",
            (service, kind),
        ).fetchone()
        return int(row["remaining"]) if row and row["remaining"] is not None else None

    # -- windows ----------------------------------------------------------
    def ensure_yearly_windows(self, service: str, start: date, end: date) -> int:
        """start~end를 연 단위 윈도우로 등록.

        주의: "그 해의 1월 1일"로 시작하는 윈도우가 이미 있으면 새로 만들지 않는다.
        (매일 end_date가 하루씩 늘어나면서 당해 연도 윈도우가 무한히 중복 생성되는 것을 방지.
         당해 연도 이후 새 데이터는 증분 수집이 담당한다.)
        """
        created = 0
        year = start.year
        while year <= end.year:
            win_start = max(date(year, 1, 1), start)
            win_end = min(date(year, 12, 31), end)
            exists = self.conn.execute(
                "SELECT 1 FROM list_window WHERE service=? AND start_date=? LIMIT 1",
                (service, d2s(win_start)),
            ).fetchone()
            if exists is None:
                cur = self.conn.execute(
                    "INSERT OR IGNORE INTO list_window(service,start_date,end_date) VALUES(?,?,?)",
                    (service, d2s(win_start), d2s(win_end)),
                )
                created += cur.rowcount if cur.rowcount > 0 else 0
            year += 1
        self.conn.commit()
        return created

    def next_pending_window(self, service: str) -> sqlite3.Row | None:
        return self.conn.execute(
            "SELECT * FROM list_window WHERE service=? AND state='pending' "
            "ORDER BY end_date DESC, start_date DESC LIMIT 1",
            (service,),
        ).fetchone()

    def pending_window_count(self, service: str) -> int:
        row = self.conn.execute(
            "SELECT COUNT(*) c FROM list_window WHERE service=? AND state='pending'",
            (service,),
        ).fetchone()
        return int(row["c"])

    def window_done(self, service: str) -> int:
        row = self.conn.execute(
            "SELECT COUNT(*) c FROM list_window WHERE service=? AND state='done'",
            (service,),
        ).fetchone()
        return int(row["c"])

    def update_window(
        self,
        service: str,
        start: str,
        end: str,
        *,
        pages_done: int | None = None,
        expected_rows: int | None = None,
        fetched_rows: int | None = None,
        done: bool = False,
    ) -> None:
        sets, args = [], []
        if pages_done is not None:
            sets.append("pages_done=?")
            args.append(pages_done)
        if expected_rows is not None:
            sets.append("expected_rows=?")
            args.append(expected_rows)
        if fetched_rows is not None:
            sets.append("fetched_rows=?")
            args.append(fetched_rows)
        if done:
            sets.append("state='done'")
            sets.append("enumerated_at=?")
            args.append(ts_kst())
        args.extend([service, start, end])
        self.conn.execute(
            f"UPDATE list_window SET {', '.join(sets)} "
            "WHERE service=? AND start_date=? AND end_date=?",
            args,
        )
        self.conn.commit()

    def window_row_count(self, service: str, start: str, end: str) -> int:
        """윈도우 구간에 실제로 DB에 적재된 목록 행 수."""
        table = "civil_list" if service == "civil" else "proposal_list"
        lo = start.replace("-", "") + "000000"
        hi = end.replace("-", "") + "235959"
        row = self.conn.execute(
            f"SELECT COUNT(*) c FROM {table} WHERE reg_date >= ? AND reg_date <= ?",
            (lo, hi),
        ).fetchone()
        return int(row["c"])

    def deficient_windows(self, service: str) -> list[dict[str, Any]]:
        """기대 행수보다 실제 적재 행수가 적은 윈도우 목록(DB 실측 기준)."""
        rows = self.conn.execute(
            "SELECT * FROM list_window WHERE service=? AND state='done' "
            "AND expected_rows IS NOT NULL ORDER BY end_date DESC",
            (service,),
        ).fetchall()
        deficient: list[dict[str, Any]] = []
        for win in rows:
            actual = self.window_row_count(service, win["start_date"], win["end_date"])
            if actual < int(win["expected_rows"]):
                item = dict(win)
                item["actual_rows"] = actual
                deficient.append(item)
        return deficient

    def reset_window(self, service: str, start: str, end: str) -> None:
        self.conn.execute(
            "UPDATE list_window SET state='pending', pages_done=0, attempts=0, fetched_rows=0, "
            "expected_rows=NULL WHERE service=? AND start_date=? AND end_date=?",
            (service, start, end),
        )

    def revive_deferred_windows(self, service: str) -> None:
        """이전 실행에서 '다음 실행에 재시도'로 미뤄둔 목록 윈도우를 깨운다."""
        self.conn.execute(
            "UPDATE list_window SET state='pending' WHERE service=? AND state='deferred'",
            (service,),
        )
        self.conn.commit()

    def mark_window_failed(self, service: str, start: str, end: str, error: str) -> str:
        """윈도우 열거 실패. 2회 실패하면 현재까지 수집분으로 완료 처리한다.

        (data.go.kr 목록 API는 창 경계에서 count와 실제 조회 가능 행수가 몇 행
         어긋나는 경우가 있어, 무한 재시도 대신 결손을 기록해 남긴다.)
        """
        row = self.conn.execute(
            "SELECT attempts FROM list_window WHERE service=? AND start_date=? AND end_date=?",
            (service, start, end),
        ).fetchone()
        attempts = (int(row["attempts"]) + 1) if row else 1
        new_state = "done" if attempts >= MAX_WINDOW_ATTEMPTS else "deferred"
        actual = self.window_row_count(service, start, end)
        self.conn.execute(
            "UPDATE list_window SET state=?, attempts=?, fetched_rows=? "
            "WHERE service=? AND start_date=? AND end_date=?",
            (new_state, attempts, actual, service, start, end),
        )
        self.conn.commit()
        return new_state

    def split_window(self, service: str, start: str, end: str) -> None:
        """너무 큰 윈도우를 절반으로 쪼갠다. 원본 행은 state='split'으로 남겨 재생성을 막는다."""
        s, e = s2d(start), s2d(end)
        mid = s + (e - s) // 2
        self.conn.execute(
            "UPDATE list_window SET state='split', enumerated_at=? "
            "WHERE service=? AND start_date=? AND end_date=?",
            (ts_kst(), service, start, end),
        )
        self.conn.executemany(
            "INSERT OR IGNORE INTO list_window(service,start_date,end_date) VALUES(?,?,?)",
            [
                (service, d2s(s), d2s(mid)),
                (service, d2s(mid + timedelta(days=1)), d2s(e)),
            ],
        )
        self.conn.commit()

    # -- list rows --------------------------------------------------------
    def upsert_civil_list(self, rows: Sequence[dict]) -> int:
        if not rows:
            return 0
        now = ts_kst()
        data = []
        for r in rows:
            fid = r.get(self._id_field("civil"))
            if not fid:
                continue
            data.append((
                str(fid),
                str(r.get("dutySctnNm") or ""),
                clean_text(r.get("title")),
                r.get("ancCode"),
                r.get("ancName"),
                norm_regdate(r.get("regDate")),
                now,
                now,
            ))
        self.conn.executemany(
            """
            INSERT INTO civil_list(faq_no,duty_sctn_nm,title,anc_code,anc_name,reg_date,
                                   first_seen_at,last_seen_at)
            VALUES(?,?,?,?,?,?,?,?)
            ON CONFLICT(faq_no) DO UPDATE SET
                duty_sctn_nm=excluded.duty_sctn_nm,
                title=excluded.title,
                anc_code=excluded.anc_code,
                anc_name=excluded.anc_name,
                reg_date=excluded.reg_date,
                last_seen_at=excluded.last_seen_at
            """,
            data,
        )
        self.conn.executemany(
            "INSERT OR IGNORE INTO fetch_queue(service,item_key,state,sort_key,"
            "attempts,queued_at,updated_at) VALUES('civil',?,'pending',?,0,?,?)",
            [(d[0], d[5], now, now) for d in data],
        )
        self.conn.commit()
        return len(data)

    def upsert_proposal_list(self, rows: Sequence[dict], detect_changes: bool = False) -> list[str]:
        if not rows:
            return []
        now = ts_kst()
        data, changed_keys = [], []
        peti_nos = [str(r.get("petiNo")) for r in rows if r.get("petiNo")]
        existing: dict[str, str | None] = {}
        if detect_changes and peti_nos:
            marks = ",".join("?" for _ in peti_nos)
            for row in self.conn.execute(
                f"SELECT peti_no, status_code FROM proposal_list WHERE peti_no IN ({marks})",
                peti_nos,
            ):
                existing[row["peti_no"]] = row["status_code"]
        for r in rows:
            pno = r.get("petiNo")
            if not pno:
                continue
            pno = str(pno)
            anc = str(r.get("ancName") or "")
            status = r.get("statusCode")
            data.append((
                pno, anc, clean_text(r.get("title")), norm_regdate(r.get("regDate")),
                status, r.get("statusName"), now, now,
            ))
            if detect_changes and pno in existing and existing[pno] != status:
                changed_keys.append(pno)
        self.conn.executemany(
            """
            INSERT INTO proposal_list(peti_no,anc_name,title,reg_date,status_code,status_name,
                                      first_seen_at,last_seen_at)
            VALUES(?,?,?,?,?,?,?,?)
            ON CONFLICT(peti_no,anc_name) DO UPDATE SET
                title=excluded.title,
                reg_date=excluded.reg_date,
                status_code=excluded.status_code,
                status_name=excluded.status_name,
                last_seen_at=excluded.last_seen_at
            """,
            data,
        )
        self.conn.executemany(
            "INSERT OR IGNORE INTO fetch_queue(service,item_key,state,sort_key,"
            "attempts,queued_at,updated_at) VALUES('proposal',?,'pending',?,0,?,?)",
            [(d[0], d[3], now, now) for d in data],
        )
        if changed_keys:
            # 내용(답변)이 바뀌었을 가능성이 있으므로 이미 받아둔 항목도 다시 큐에 올린다.
            uniq = sorted(set(changed_keys))
            marks = ",".join("?" for _ in uniq)
            self.conn.execute(
                "UPDATE fetch_queue SET state='pending', attempts=0, updated_at=? "
                f"WHERE service='proposal' AND item_key IN ({marks}) AND state IN ('done','failed')",
                [now, *uniq],
            )
        self.conn.commit()
        return changed_keys

    @staticmethod
    def _id_field(service: str) -> str:
        return "faqNo" if service == "civil" else "petiNo"

    # -- queue ------------------------------------------------------------
    def queue_stats(self, service: str) -> dict[str, int]:
        stats: dict[str, int] = {}
        for row in self.conn.execute(
            "SELECT state, COUNT(*) c FROM fetch_queue WHERE service=? GROUP BY state",
            (service,),
        ):
            stats[row["state"]] = int(row["c"])
        return stats

    def pending_queue(self, service: str, since: str | None = None) -> int:
        floor = since or "00000000"
        row = self.conn.execute(
            "SELECT COUNT(*) c FROM fetch_queue WHERE service=? AND state='pending' "
            "AND attempts<? AND (sort_key IS NULL OR sort_key >= ?)",
            (service, DETAIL_MAX_ATTEMPTS, floor),
        ).fetchone()
        return int(row["c"])

    def revive_deferred(self) -> None:
        """이전 실행에서 '다음 실행에 재시도'로 미뤄둔 항목을 다시 깨운다."""
        self.conn.execute("UPDATE fetch_queue SET state='pending' WHERE state='deferred'")
        self.conn.commit()

    def next_queue_batch(
        self, service: str, limit: int, since: str | None = None
    ) -> list[dict[str, Any]]:
        """상세 조회 우선순위(최신 등록일 우선) 순으로 대기 항목을 가져온다.

        since(YYYYMMDD)를 주면 그 이전 등록 항목은 건너뛴다(상세 범위 축소용).
        """
        floor = since or "00000000"
        if service == "civil":
            rows = self.conn.execute(
                """
                SELECT q.item_key, q.sort_key, c.duty_sctn_nm AS extra
                FROM fetch_queue q
                LEFT JOIN civil_list c ON c.faq_no = q.item_key
                WHERE q.service='civil' AND q.state='pending' AND q.attempts < ?
                  AND (q.sort_key IS NULL OR q.sort_key >= ?)
                ORDER BY q.sort_key IS NULL, q.sort_key DESC
                LIMIT ?
                """,
                (DETAIL_MAX_ATTEMPTS, floor, limit),
            ).fetchall()
        else:
            rows = self.conn.execute(
                """
                SELECT q.item_key, q.sort_key, NULL AS extra
                FROM fetch_queue q
                WHERE q.service='proposal' AND q.state='pending' AND q.attempts < ?
                  AND (q.sort_key IS NULL OR q.sort_key >= ?)
                ORDER BY q.sort_key IS NULL, q.sort_key DESC
                LIMIT ?
                """,
                (DETAIL_MAX_ATTEMPTS, floor, limit),
            ).fetchall()
        return [dict(r) for r in rows]

    def mark_queue(
        self,
        service: str,
        item_key: str,
        state: str,
        *,
        error: str | None = None,
        bump_attempt: bool = False,
    ) -> None:
        if bump_attempt:
            self.conn.execute(
                "UPDATE fetch_queue SET state=?, attempts=attempts+1, last_error=?, updated_at=? "
                "WHERE service=? AND item_key=?",
                (state, (error or "")[:500], ts_kst(), service, item_key),
            )
        else:
            self.conn.execute(
                "UPDATE fetch_queue SET state=?, last_error=?, updated_at=? "
                "WHERE service=? AND item_key=?",
                (state, (error or "")[:500], ts_kst(), service, item_key),
            )

    def flush_queue_states(self) -> None:
        self.conn.commit()

    def enqueue_refresh_candidates(self, limit: int) -> int:
        """OpenProposal: 미완료(답변 전) 상태로 오래된 항목을 재확인 대상으로 올린다."""
        if limit <= 0:
            return 0
        now = now_kst()
        checked_before = (now - timedelta(days=REFRESH_MIN_AGE_DAYS)).isoformat(timespec="seconds")
        reg_after = (today_kst() - timedelta(days=REFRESH_WINDOW_DAYS)).strftime("%Y%m%d") + "000000"
        rows = self.conn.execute(
            """
            SELECT peti_no FROM proposal_item
            WHERE peti_status IS NOT NULL AND peti_status != '10010004'
              AND reg_date IS NOT NULL AND reg_date >= ?
              AND last_checked_at < ?
            ORDER BY last_checked_at ASC
            LIMIT ?
            """,
            (reg_after, checked_before, limit),
        ).fetchall()
        keys = [r["peti_no"] for r in rows]
        if not keys:
            return 0
        now_s = ts_kst()
        marks = ",".join("?" for _ in keys)
        self.conn.execute(
            f"UPDATE fetch_queue SET state='pending', updated_at=? "
            f"WHERE service='proposal' AND item_key IN ({marks}) AND state IN ('done','failed')",
            [now_s, *keys],
        )
        self.conn.commit()
        return len(keys)

    # -- items ------------------------------------------------------------
    def save_civil_item(self, data: dict[str, Any], store_raw: bool) -> None:
        now = ts_kst()
        self.conn.execute(
            """
            INSERT INTO civil_item(faq_no,duty_sctn_nm,qna_title,question_text,answer_text,
                anc_name,dept_name,reg_date,anc_code,dept_code,law_list_json,subj_list_json,
                raw_gz,fetched_at,last_checked_at)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(faq_no) DO UPDATE SET
                duty_sctn_nm=excluded.duty_sctn_nm,
                qna_title=excluded.qna_title,
                question_text=excluded.question_text,
                answer_text=excluded.answer_text,
                anc_name=excluded.anc_name,
                dept_name=excluded.dept_name,
                reg_date=excluded.reg_date,
                anc_code=excluded.anc_code,
                dept_code=excluded.dept_code,
                law_list_json=excluded.law_list_json,
                subj_list_json=excluded.subj_list_json,
                raw_gz=COALESCE(excluded.raw_gz, civil_item.raw_gz),
                fetched_at=excluded.fetched_at,
                last_checked_at=excluded.last_checked_at
            """,
            (
                str(data.get("faqNo") or ""),
                data.get("dutySctnNm"),
                clean_text(data.get("qnaTitl")),
                clean_text(data.get("qstnCntnCl")),
                clean_text(data.get("ansCntnCl")),
                data.get("ancName"),
                data.get("deptName"),
                norm_regdate(data.get("regDate")),
                data.get("ancCode"),
                data.get("deptCode"),
                jdump(data.get("lawList")),
                jdump(data.get("subjList")),
                gz_dump(data) if store_raw else None,
                now,
                now,
            ),
        )

    def save_proposal_item(self, data: dict[str, Any], store_raw: bool) -> None:
        answers = data.get("answerList") or []
        answer_text = None
        if isinstance(answers, list) and answers:
            parts = [clean_text(a.get("ansContent")) for a in answers if isinstance(a, dict)]
            parts = [p for p in parts if p]
            answer_text = clean_text("\n\n".join(parts)) if parts else None
        now = ts_kst()
        self.conn.execute(
            """
            INSERT INTO proposal_item(peti_no,title,content_text,reg_date,anc_name,anc_code,
                peter_name,summary,improve_idea,effect_text,contribution,recom_cnt,anc_main_yn,
                peti_status,sec_status,inst_rcpt_sn,file_list_json,answer_list_json,answer_text,
                raw_gz,fetched_at,last_checked_at)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(peti_no) DO UPDATE SET
                title=excluded.title,
                content_text=excluded.content_text,
                reg_date=excluded.reg_date,
                anc_name=excluded.anc_name,
                anc_code=excluded.anc_code,
                peter_name=excluded.peter_name,
                summary=excluded.summary,
                improve_idea=excluded.improve_idea,
                effect_text=excluded.effect_text,
                contribution=excluded.contribution,
                recom_cnt=excluded.recom_cnt,
                anc_main_yn=excluded.anc_main_yn,
                peti_status=excluded.peti_status,
                sec_status=excluded.sec_status,
                inst_rcpt_sn=excluded.inst_rcpt_sn,
                file_list_json=excluded.file_list_json,
                answer_list_json=excluded.answer_list_json,
                answer_text=excluded.answer_text,
                raw_gz=COALESCE(excluded.raw_gz, proposal_item.raw_gz),
                fetched_at=excluded.fetched_at,
                last_checked_at=excluded.last_checked_at
            """,
            (
                str(data.get("petiNo") or ""),
                clean_text(data.get("title")),
                clean_text(data.get("content")),
                norm_regdate(data.get("regDate")),
                data.get("ancName"),
                data.get("ancCode"),
                data.get("peterName"),
                clean_text(data.get("summary")),
                clean_text(data.get("improveIdea")),
                clean_text(data.get("effect")),
                data.get("contribution"),
                data.get("recomCnt"),
                data.get("ancMainYN"),
                data.get("petiStatus"),
                data.get("secStatus"),
                data.get("instRcptSn"),
                jdump(data.get("fileList")),
                jdump(data.get("answerList")),
                answer_text,
                gz_dump(data) if store_raw else None,
                now,
                now,
            ),
        )

    # -- reporting --------------------------------------------------------
    def coverage_by_year(self, service: str) -> list[sqlite3.Row]:
        if service == "civil":
            return self.conn.execute(
                """
                SELECT substr(l.reg_date,1,4) AS year, COUNT(*) AS list_rows,
                       COUNT(i.faq_no) AS item_rows
                FROM civil_list l LEFT JOIN civil_item i ON i.faq_no = l.faq_no
                WHERE l.reg_date IS NOT NULL
                GROUP BY year ORDER BY year
                """
            ).fetchall()
        return self.conn.execute(
            """
            SELECT substr(l.reg_date,1,4) AS year, COUNT(*) AS list_rows,
                   COUNT(i.peti_no) AS item_rows
            FROM proposal_list l LEFT JOIN proposal_item i ON i.peti_no = l.peti_no
            WHERE l.reg_date IS NOT NULL
            GROUP BY year ORDER BY year
            """
        ).fetchall()

    def list_row_count(self, service: str) -> int:
        table = "civil_list" if service == "civil" else "proposal_list"
        return int(self.conn.execute(f"SELECT COUNT(*) c FROM {table}").fetchone()["c"])

    def item_row_count(self, service: str) -> int:
        table = "civil_item" if service == "civil" else "proposal_item"
        return int(self.conn.execute(f"SELECT COUNT(*) c FROM {table}").fetchone()["c"])

    def run_log_start(self, run_id: str, mode: str) -> None:
        self.conn.execute(
            "INSERT INTO run_log(run_id,mode,started_at) VALUES(?,?,?)",
            (run_id, mode, ts_kst()),
        )
        self.conn.commit()

    def run_log_finish(self, run_id: str, summary: dict[str, Any]) -> None:
        self.conn.execute(
            "UPDATE run_log SET ended_at=?, summary=? WHERE run_id=?",
            (ts_kst(), json.dumps(summary, ensure_ascii=False), run_id),
        )
        self.conn.commit()


# --------------------------------------------------------------------------- #
# 사용량 추적 + API 클라이언트
# --------------------------------------------------------------------------- #

class Usage:
    """API 오퍼레이션(목록/상세)별 일일 사용량.

    실측 결과 공공데이터포털은 목록 API와 상세 API의 일일 트래픽을 별도로 센다.
    응답 헤더의 X-RateLimit-Remaining(오퍼레이션별 잔여량)을 1차 기준으로 쓰고,
    헤더를 못 받은 경우에만 DB 로컬 카운터로 백업한다.
    """

    def __init__(
        self,
        store: Store,
        service: str,
        kind: str,
        day: str,
        budget: int = DEFAULT_BUDGET,
        reserve: int = DEFAULT_RESERVE,
    ) -> None:
        self.store = store
        self.service = service
        self.kind = kind
        self.day = day
        self.budget = budget          # 헤더가 없을 때의 로컬 상한
        self.reserve = reserve
        self.used = store.api_usage_get(service, kind, day)
        self._lock = threading.Lock()
        self._unflushed = 0
        self.remaining_quota: int | None = None   # 서버 헤더 기준 잔여량
        self.limit: int | None = None
        self._obs_dirty = False
        self._phase_cap: int | None = None
        self._phase_calls = 0

    @property
    def label(self) -> str:
        return f"{self.service}.{self.kind}"

    def _available_locked(self) -> int:
        local_left = self.budget - self.used - self._unflushed
        if self.remaining_quota is not None:
            return max(0, min(local_left, self.remaining_quota - self.reserve))
        return max(0, local_left)

    def consume(self) -> None:
        with self._lock:
            if self._available_locked() <= 0:
                raise BudgetExhausted(
                    f"{self.label}: 잔여 예산 없음 "
                    f"(서버 헤더 {self.remaining_quota}, 로컬 상한 {self.budget})"
                )
            if self._phase_cap is not None and self._phase_calls >= self._phase_cap:
                raise BudgetExhausted(f"{self.label}: 단계 예산 {self._phase_cap} 소진")
            self._unflushed += 1
            self._phase_calls += 1

    @contextlib.contextmanager
    def phase_cap(self, max_calls: int):
        with self._lock:
            previous_cap, previous_calls = self._phase_cap, self._phase_calls
            self._phase_cap, self._phase_calls = max_calls, 0
        try:
            yield
        finally:
            with self._lock:
                self._phase_cap, self._phase_calls = previous_cap, previous_calls

    def remaining_budget(self) -> int:
        with self._lock:
            return self._available_locked()

    def observe(self, headers: Any) -> None:
        # 워커 스레드에서 호출된다. SQLite는 메인 스레드에서만 접근하므로
        # 여기서는 메모리에만 기록하고, flush_observation()이 DB에 남긴다.
        try:
            remaining = int(headers.get("X-RateLimit-Remaining"))
            limit = int(headers.get("X-RateLimit-Limit"))
        except (TypeError, ValueError):
            return
        with self._lock:
            self.remaining_quota = remaining
            self.limit = limit
            self._obs_dirty = True

    def flush(self) -> None:
        with self._lock:
            pending = self._unflushed
            self._unflushed = 0
            # 서버 헤더(오퍼레이션별 잔여량)와 로컬 카운터를 정합화한다.
            # (프로세스가 중단되면 로컬 카운터가 실제보다 적을 수 있다.)
            if self.remaining_quota is not None and self.limit is not None:
                observed_used = max(0, self.limit - self.remaining_quota - pending)
                if observed_used > self.used:
                    self.used = observed_used
            self.used += pending
            total = self.used
        self.store.api_usage_set(self.service, self.kind, self.day, total)

    def flush_observation(self) -> None:
        with self._lock:
            remaining, limit = self.remaining_quota, self.limit
            if remaining is None or not self._obs_dirty:
                return
            self._obs_dirty = False
        self.store.quota_observe(self.service, self.kind, remaining, limit)


class ApiClient:
    """서비스 1개에 대한 HTTP 클라이언트. 목록/상세 사용량을 분리해서 센다."""

    def __init__(
        self,
        service_key: str,
        spec: ServiceSpec,
        usages: dict[str, Usage],
        *,
        rate_per_sec: float = DEFAULT_RATE_PER_SEC,
    ) -> None:
        self.service_key = service_key
        self.spec = spec
        self.usages = usages
        self.limiter = RateLimiter(rate_per_sec)
        self._stop_lock = threading.Lock()
        self._stop_reason: str | None = None

    # -- public -----------------------------------------------------------
    @property
    def list_usage(self) -> Usage:
        return self.usages["list"]

    @property
    def item_usage(self) -> Usage:
        return self.usages["item"]

    @property
    def stop_reason(self) -> str | None:
        return self._stop_reason

    def _stop(self, reason: str) -> None:
        with self._stop_lock:
            if self._stop_reason is None:
                self._stop_reason = reason

    def get(self, url: str, params: dict[str, Any], kind: str = "list") -> dict[str, Any]:
        if self._stop_reason:
            raise QuotaExceeded(self._stop_reason)
        last_error: Exception | None = None
        for attempt in range(1, 4):
            try:
                return self._get_once(url, params, kind)
            except (QuotaExceeded, FatalApiError, BudgetExhausted):
                raise
            except TransientError as exc:
                last_error = exc
                if attempt >= 3:
                    break
                time.sleep(min(8.0, 1.2 * attempt) + random.random() * 0.5)
        raise TransientError(f"{url.rsplit('/', 1)[-1]}: {last_error}")

    # -- internals --------------------------------------------------------
    def _get_once(
        self, url: str, params: dict[str, Any], kind: str = "list"
    ) -> dict[str, Any]:
        usage = self.usages[kind]
        query = dict(params)
        query["serviceKey"] = self.service_key
        full_url = f"{url}?{urllib.parse.urlencode(query)}"
        usage.consume()
        request = urllib.request.Request(
            full_url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"}
        )
        self.limiter.acquire()
        try:
            with urllib.request.urlopen(request, timeout=HTTP_TIMEOUT) as response:
                body = response.read()
                headers = response.headers
        except urllib.error.HTTPError as exc:
            body = exc.read() if hasattr(exc, "read") else b""
            usage.observe(getattr(exc, "headers", None))
            payload = self._try_json(body)
            if payload is not None:
                self._check_error(payload)
            raise TransientError(f"HTTP {exc.code}")
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise TransientError(f"network: {exc}") from exc

        usage.observe(headers)
        payload = self._try_json(body)
        if payload is None:
            raise TransientError("JSON 응답을 해석할 수 없음")
        self._check_error(payload)
        return payload

    @staticmethod
    def _try_json(body: bytes) -> dict[str, Any] | None:
        try:
            return json.loads(body.decode("utf-8"))
        except Exception:
            return None

    def _check_error(self, payload: dict[str, Any]) -> None:
        envelope = payload.get("OpenAPI_ServiceResponse")
        if envelope:
            header = envelope.get("cmmMsgHeader") or {}
            code = str(header.get("returnReasonCode") or "")
            msg = str(header.get("returnAuthMsg") or header.get("errMsg") or "")
            self._raise_for_code(code, msg)
            raise TransientError(f"API 오류 {code}: {msg}")
        code = str(payload.get("resultCode") or "")
        if code in ("", "S00", "E03"):
            return
        self._raise_for_code(code, str(payload.get("resultMessage") or ""))
        raise TransientError(f"API 오류 {code}: {payload.get('resultMessage')}")

    def _raise_for_code(self, code: str, msg: str) -> None:
        if code == "22":  # 일일 한도 초과
            self._stop(f"일일 쿼터 초과({code}): {msg}")
            raise QuotaExceeded(self._stop_reason)  # type: ignore[arg-type]
        if code == "23":  # 초당 한도 초과
            raise TransientError(f"초당 한도 초과({code})")
        if code in ("20", "29", "30", "31"):  # 권한/키/차단 문제 → 재시도 무의미
            raise FatalApiError(f"인증·권한 오류({code}): {msg}")


# --------------------------------------------------------------------------- #
# 수집 로직
# --------------------------------------------------------------------------- #

def _log(msg: str) -> None:
    print(f"[{now_kst().strftime('%m-%d %H:%M:%S')}] {msg}", flush=True)


def _chunks(seq: Sequence[Any], size: int) -> Iterable[Sequence[Any]]:
    for i in range(0, len(seq), size):
        yield seq[i:i + size]


def enumerate_backfill(
    store: Store,
    client: ApiClient,
    spec: ServiceSpec,
    *,
    workers: int,
    progress_every: int = 200,
) -> dict[str, Any]:
    """백필 목록 윈도우를 새것부터 열거한다."""
    calls_used = 0
    rows_added = 0
    windows_done = 0
    started = time.monotonic()
    while True:
        if client.list_usage.remaining_budget() <= 1:
            break
        window = store.next_pending_window(spec.key)
        if window is None:
            break
        start, end = window["start_date"], window["end_date"]
        try:
            calls, rows, done = _enumerate_one_window(
                store, client, spec, window, workers=workers, progress_every=progress_every
            )
        except BudgetExhausted:
            break
        except TransientError as exc:
            new_state = store.mark_window_failed(spec.key, start, end, str(exc))
            _log(
                f"[{spec.key}] 윈도우 {start}~{end} 열거 실패(→{new_state}): {exc}"
            )
            continue
        calls_used += calls
        rows_added += rows
        if done:
            windows_done += 1
            elapsed = time.monotonic() - started
            _log(
                f"[{spec.key}] 목록 완료 {start}~{end} "
                f"(누적 {calls_used:,}콜 / {rows_added:,}행 / {elapsed:.0f}s)"
            )
    return {"calls": calls_used, "rows": rows_added, "windows_done": windows_done}


def _enumerate_one_window(
    store: Store,
    client: ApiClient,
    spec: ServiceSpec,
    window: sqlite3.Row,
    *,
    workers: int,
    progress_every: int,
) -> tuple[int, int, bool]:
    """윈도우 하나를 끝까지(또는 예산까지) 열거한다. (호출수, 행수, 완료여부)"""
    start, end = window["start_date"], window["end_date"]
    params_base = {"regFrom": d2api(s2d(start)), "regTo": d2api(s2d(end))}
    calls = 0

    if not spec.paginated:
        # CivilPolicy: 윈도우 전체를 한 번에 받는다(실측상 대용량 허용).
        payload = client.get(
            spec.list_url,
            {**params_base, "firstIndex": 1, "recordCountPerPage": spec.page_size},
        )
        calls += 1
        rows = payload.get("resultList") or []
        expected = int(payload.get("resultCount") or 0)
        if expected > spec.page_size:
            _log(f"[{spec.key}] 윈도우 {start}~{end} {expected:,}행 → 분할")
            store.split_window(spec.key, start, end)
            return calls, 0, False
        store.upsert_civil_list(rows)
        store.update_window(
            spec.key, start, end,
            pages_done=1, expected_rows=expected, fetched_rows=len(rows), done=True,
        )
        return calls, len(rows), True

    # OpenProposal: 50행씩 페이지네이션
    pages_done = int(window["pages_done"] or 0)
    expected = int(window["expected_rows"] or 0)
    fetched = int(window["fetched_rows"] or 0)

    if pages_done == 0:
        payload = client.get(
            spec.list_url,
            {**params_base, "firstIndex": 1, "recordCountPerPage": spec.page_size},
        )
        calls += 1
        rows = payload.get("resultList") or []
        expected = int(payload.get("resultCount") or 0)
        if expected == 0:
            store.update_window(
                spec.key, start, end, pages_done=1, expected_rows=0,
                fetched_rows=0, done=True,
            )
            return calls, 0, True
        if expected > MAX_LIST_WINDOW_ROWS:
            _log(f"[{spec.key}] 윈도우 {start}~{end} {expected:,}행 → 분할")
            store.split_window(spec.key, start, end)
            return calls, 0, False
        want_first = min(spec.page_size, expected)
        if len(rows) < want_first:
            raise TransientError(
                f"첫 페이지 행수 부족(기대 {want_first}, 실제 {len(rows)}) — {start}~{end}"
            )
        store.upsert_proposal_list(rows)
        pages_done = 1
        fetched = len(rows)
        store.update_window(
            spec.key, start, end, pages_done=1,
            expected_rows=expected, fetched_rows=fetched,
        )

    total_pages = math.ceil(expected / spec.page_size) if expected else 0
    while pages_done < total_pages:
        pages = list(range(pages_done + 1, min(pages_done + workers, total_pages) + 1))
        payloads = _fetch_pages(client, spec, params_base, pages, expected)
        calls += len(pages)
        for _page, payload in payloads:
            rows = payload.get("resultList") or []
            store.upsert_proposal_list(rows)
            fetched += len(rows)
        pages_done = pages[-1]
        store.update_window(
            spec.key, start, end,
            pages_done=pages_done, expected_rows=expected, fetched_rows=fetched,
        )
        if pages_done % progress_every < workers:
            client.list_usage.flush()
            client.list_usage.flush_observation()
            _log(
                f"[{spec.key}] {start}~{end} 페이지 {pages_done}/{total_pages} "
                f"({client.list_usage.remaining_budget()}콜 남음)"
            )

    store.update_window(
        spec.key, start, end,
        pages_done=pages_done, expected_rows=expected, fetched_rows=fetched, done=True,
    )
    if fetched != expected:
        _log(f"[{spec.key}] 경고: {start}~{end} 기대 {expected:,}행 / 수집 {fetched:,}행")
    return calls, fetched, True


def _want_rows(page: int, expected: int, page_size: int) -> int:
    """해당 페이지에서 정상이라면 받아야 하는 행 수."""
    total_pages = math.ceil(expected / page_size) if expected else 0
    if page < total_pages:
        return page_size
    return max(0, expected - (page - 1) * page_size)


def _fetch_pages(
    client: ApiClient,
    spec: ServiceSpec,
    params_base: dict[str, Any],
    pages: Sequence[int],
    expected: int | None = None,
) -> list[tuple[int, dict[str, Any]]]:
    """여러 페이지를 병렬로 가져오되, 행 수가 기대와 다르면 재시도한다.

    data.go.kr은 간헐적으로 "S00 + 빈 resultList"를 돌려주는 경우가 있어
    (실측: 창당 2~50행 누락) 행 수 검증으로 누락을 방지한다.
    """

    def one(page: int) -> tuple[int, dict[str, Any]]:
        want = _want_rows(page, expected, spec.page_size) if expected is not None else None
        last_error: Exception | None = None
        for attempt in range(1, 4):
            payload = client.get(
                spec.list_url,
                {**params_base, "firstIndex": page, "recordCountPerPage": spec.page_size},
            )
            rows = payload.get("resultList") or []
            # 기대보다 "많이" 오는 것은 최근 구간에 데이터가 지연 반영되어
            # 페이지 경계가 밀린 경우다. 데이터를 버리지 않고 그대로 수용한다.
            if want is None or len(rows) >= want:
                return page, payload
            last_error = TransientError(
                f"페이지 {page} 행수 부족(기대 {want}, 실제 {len(rows)})"
            )
            if attempt < 3:
                time.sleep(0.6 * attempt + random.random() * 0.4)
        raise TransientError(str(last_error))

    results: list[tuple[int, dict[str, Any]]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(pages)) as pool:
        futures = {pool.submit(one, p): p for p in pages}
        for future in concurrent.futures.as_completed(futures):
            results.append(future.result())
    results.sort(key=lambda item: item[0])
    return results


def enumerate_incremental(
    store: Store,
    client: ApiClient,
    spec: ServiceSpec,
    *,
    workers: int,
) -> dict[str, Any]:
    """마지막 실행 이후 추가/변경된 목록을 재조회한다.

    시작일 = min(마지막 실행일 - 2일, 오늘 - 30일).
      - '마지막 실행일 - 2일': 실행 당일 오후에 API에 추가된 데이터(등록일이 전날인 경우 등)와
        하루~이틀 공백을 덮는다.
      - '오늘 - 30일': 등록일이 오래됐지만 API에 늦게 반영된 행(late-arriving)까지 잡기 위한
        재스캔 구간. 건수가 많지 않아(공개제안 기준 일 60~70행, 약 40페이지) 부담이 적다.
      - 실행일이 오래전이면(장기 공백) min 이 더 이른 날짜를 선택하므로 공백 전체가 커버된다.
    """
    today = today_kst()
    meta_key = f"last_incremental_day:{spec.key}"
    last_raw = store.get_meta(meta_key)
    if last_raw:
        last_day = s2d(last_raw)
        start = min(
            last_day - timedelta(days=INCREMENTAL_OVERLAP_DAYS),
            today - timedelta(days=INCREMENTAL_RESCAN_DAYS),
        )
    else:
        start = today - timedelta(days=FIRST_INCREMENTAL_LOOKBACK_DAYS)
    if start > today:
        start = today

    # 목록 API의 조회기간 상한(1년)을 넘지 않도록 나눠 조회
    windows: list[tuple[date, date]] = []
    cursor = start
    while cursor <= today:
        win_end = min(cursor + timedelta(days=300), today)
        windows.append((cursor, win_end))
        cursor = win_end + timedelta(days=1)

    rows_seen = 0
    calls = 0
    changed: list[str] = []
    for win_start, win_end in windows:
        params_base = {"regFrom": d2api(win_start), "regTo": d2api(win_end), "firstIndex": 1,
                       "recordCountPerPage": spec.page_size}
        payload = client.get(spec.list_url, params_base)
        calls += 1
        rows = payload.get("resultList") or []
        expected = int(payload.get("resultCount") or 0)
        if expected and len(rows) < min(spec.page_size, expected):
            raise TransientError(
                f"증분 첫 페이지 행수 부족(기대 {min(spec.page_size, expected)}, 실제 {len(rows)})"
            )
        if spec.key == "civil":
            rows_seen += store.upsert_civil_list(rows)
        else:
            changed.extend(store.upsert_proposal_list(rows, detect_changes=True))
            rows_seen += len(rows)
        if spec.paginated:
            total_pages = math.ceil(expected / spec.page_size)
            try:
                for pages in _chunks(list(range(2, total_pages + 1)), workers):
                    payloads = _fetch_pages(
                        client, spec,
                        {"regFrom": d2api(win_start), "regTo": d2api(win_end)},
                        pages, expected,
                    )
                    calls += len(pages)
                    for _page, page_payload in payloads:
                        page_rows = page_payload.get("resultList") or []
                        changed.extend(
                            store.upsert_proposal_list(page_rows, detect_changes=True)
                        )
                        rows_seen += len(page_rows)
            except TransientError as exc:
                # 증분 구간의 꼬리 페이지는 live 데이터라 count와 페이지가 어긋나기 쉽다.
                # 일부 페이지가 비어도 다음 실행의 재스캔(30일)이 다시 덮으므로 부분 수용한다.
                _log(f"[{spec.key}] 증분 일부 페이지 수집 실패(부분 수용): {exc}")
    store.set_meta(meta_key, d2s(today))
    return {"calls": calls, "rows": rows_seen,
            "changed": len(set(changed)),
            "start": d2s(start), "end": d2s(today)}


def drain_details(
    store: Store,
    client: ApiClient,
    spec: ServiceSpec,
    *,
    workers: int,
    max_items: int | None = None,
    batch_size: int = 200,
    store_raw: bool = True,
    progress_every: int = 1000,
    since: str | None = None,
) -> dict[str, int]:
    """대기열에서 상세를 받아 적재한다. 최신 등록일 우선."""
    stats = {"ok": 0, "not_found": 0, "deferred": 0, "failed": 0, "calls": 0}
    done_total = 0
    started = time.monotonic()
    while True:
        remaining_budget = client.item_usage.remaining_budget()
        if remaining_budget <= 0:
            break
        if max_items is not None and done_total >= max_items:
            break
        limit = batch_size
        if max_items is not None:
            limit = min(limit, max_items - done_total)
        limit = min(limit, remaining_budget)
        if limit <= 0:
            break
        batch = store.next_queue_batch(spec.key, limit, since=since)
        if not batch:
            break
        try:
            results = _fetch_detail_batch(client, spec, batch, workers)
        except BudgetExhausted:
            # 헤더 잔여량이 배치 도중 소진된 경우: 받은 것만 저장하고 종료
            break

        for item, (ok, data, error) in zip(batch, results):
            key = item["item_key"]
            if error == "__budget__":
                store.mark_queue(spec.key, key, "pending")
                continue
            if ok and data is not None:
                if spec.key == "civil":
                    store.save_civil_item(data, store_raw)
                else:
                    store.save_proposal_item(data, store_raw)
                store.mark_queue(spec.key, key, "done")
                stats["ok"] += 1
            elif ok and data is None:
                store.mark_queue(spec.key, key, "not_found", error="E03")
                stats["not_found"] += 1
            else:
                attempts = int(store.conn.execute(
                    "SELECT attempts FROM fetch_queue WHERE service=? AND item_key=?",
                    (spec.key, key),
                ).fetchone()["attempts"])
                if attempts + 1 >= DETAIL_MAX_ATTEMPTS:
                    store.mark_queue(spec.key, key, "failed", error=error, bump_attempt=True)
                    stats["failed"] += 1
                else:
                    # 같은 실행 안에서 무한 재시도하지 않도록 'deferred'로 두고
                    # 다음 실행 시작 시 revive_deferred()가 다시 pending으로 돌린다.
                    store.mark_queue(spec.key, key, "deferred", error=error, bump_attempt=True)
                    stats["deferred"] += 1
            stats["calls"] += 1
        store.conn.commit()
        done_total += len(batch)
        if done_total % progress_every < batch_size:
            elapsed = time.monotonic() - started
            rate = done_total / elapsed if elapsed > 0 else 0
            _log(
                f"[{spec.key}] 상세 {done_total:,}건 처리 "
                f"(성공 {stats['ok']:,}, 없음 {stats['not_found']}, "
                f"지연 {stats['deferred']}, 실패 {stats['failed']}, {rate:.1f}건/s)"
            )
    return stats


def _fetch_detail_batch(
    client: ApiClient,
    spec: ServiceSpec,
    batch: Sequence[dict[str, Any]],
    workers: int,
) -> list[tuple[bool, dict[str, Any] | None, str | None]]:
    def one(item: dict[str, Any]) -> tuple[bool, dict[str, Any] | None, str | None]:
        params: dict[str, Any] = {}
        if spec.key == "civil":
            extra = item.get("extra")
            if not extra:
                return False, None, "dutySctnNm 누락"
            params = {"faqNo": item["item_key"], "dutySctnNm": extra}
        else:
            params = {"petiNo": item["item_key"]}
        try:
            payload = client.get(spec.item_url, params, kind="item")
        except (QuotaExceeded, FatalApiError, BudgetExhausted):
            raise
        except Exception as exc:  # noqa: BLE001 - 개별 실패는 큐로 관리
            return False, None, str(exc)
        if str(payload.get("resultCode") or "") == "E03":
            return True, None, "E03"
        data = payload.get("resultData")
        if isinstance(data, dict):
            return True, data, None
        return True, None, "resultData 없음"

    out: list[tuple[bool, dict[str, Any] | None, str | None]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(workers, len(batch))) as pool:
        futures = [pool.submit(one, item) for item in batch]
        for future in futures:
            try:
                out.append(future.result())
            except BudgetExhausted:
                # 배치 도중 예산 소진: 남은 항목은 다음 실행으로 돌린다.
                out.append((False, None, "__budget__"))
            except (QuotaExceeded, FatalApiError):
                raise
    return out


# --------------------------------------------------------------------------- #
# 명령: run
# --------------------------------------------------------------------------- #

def cmd_run(store: Store, args: argparse.Namespace) -> int:
    service_keys = _resolve_services(args.service)
    run_id = now_kst().strftime("run-%Y%m%d-%H%M%S")
    store.run_log_start(run_id, "run")
    store.revive_deferred()
    today = today_kst()
    day_s = d2s(today)
    summary: dict[str, Any] = {"run_id": run_id, "services": {}}

    _log(
        f"실행 시작 {run_id} | 대상 {', '.join(service_keys)} | "
        f"오퍼레이션별 한도 {args.budget:,} (여유 {args.reserve}) | DB {store.path}"
    )

    for service_key in service_keys:
        spec = SERVICES[service_key]
        usages = {
            kind: Usage(store, spec.key, kind, day_s, args.budget, args.reserve)
            for kind in API_KINDS
        }
        client = ApiClient(args.service_key, spec, usages)
        list_usage, item_usage = usages["list"], usages["item"]
        info: dict[str, Any] = {
            "usage": {
                kind: {
                    "used_before": usages[kind].used,
                    "remaining_at_start": usages[kind].remaining_budget(),
                }
                for kind in API_KINDS
            }
        }
        _log(
            f"[{spec.key}] 오늘 사용(목록/상세) {list_usage.used:,}/{item_usage.used:,} "
            f"→ 잔여(목록/상세) {list_usage.remaining_budget():,}/{item_usage.remaining_budget():,}"
        )
        if list_usage.remaining_budget() <= 5 and item_usage.remaining_budget() <= 5:
            info["skipped"] = "잔여 예산 없음"
            _log(f"[{spec.key}] 잔여 예산 없음 → 건너뜀")
            summary["services"][spec.key] = info
            continue

        try:
            # 1) 증분 목록 (목록 API 예산 사용)
            if list_usage.remaining_budget() > 5:
                try:
                    inc = enumerate_incremental(store, client, spec, workers=args.list_workers)
                except (TransientError, BudgetExhausted) as exc:
                    inc = {"calls": 0, "rows": 0, "start": "-", "end": "-"}
                    _log(f"[{spec.key}] 증분 목록 실패/중단(다음 실행 재시도): {exc}")
                list_usage.flush()
                info["incremental"] = inc
                _log(
                    f"[{spec.key}] 증분 {inc['start']}~{inc['end']}: "
                    f"{inc['rows']:,}행 (호출 {inc['calls']})"
                )

            # 2) 미완료 제안 재확인 큐 보충 (상세 재조회 대상)
            if spec.key == "proposal" and args.refresh_budget > 0:
                revived = store.enqueue_refresh_candidates(args.refresh_budget)
                if revived:
                    _log(f"[{spec.key}] 미완료 제안 {revived}건 재확인 큐 등록")

            # 3) 백필 목록 열거 (목록 API 예산 사용)
            backfill_end = today - timedelta(days=1)
            store.ensure_yearly_windows(spec.key, spec.history_start, backfill_end)
            store.revive_deferred_windows(spec.key)
            deficient = store.deficient_windows(spec.key)
            if deficient:
                info["deficient_windows"] = len(deficient)
                _log(f"[{spec.key}] 행수 부족 윈도우 {len(deficient)}개 발견")
                if args.repair:
                    for win in deficient:
                        store.reset_window(spec.key, win["start_date"], win["end_date"])
                    store.conn.commit()
                    _log(f"[{spec.key}] --repair: 결손 윈도우 {len(deficient)}개 재수집 대기 전환")
                else:
                    _log(f"[{spec.key}] --repair 옵션으로 재수집할 수 있습니다")

            if store.pending_window_count(spec.key) > 0 and list_usage.remaining_budget() > 1:
                enum_cap = max(1, int(list_usage.remaining_budget() * args.enum_share))
                try:
                    with list_usage.phase_cap(enum_cap):
                        enum_result = enumerate_backfill(
                            store, client, spec, workers=args.list_workers
                        )
                except BudgetExhausted:
                    enum_result = {"calls": 0, "rows": 0, "windows_done": 0}
                list_usage.flush()
                list_usage.flush_observation()
                info["enumeration"] = enum_result
                _log(
                    f"[{spec.key}] 백필 목록 열거: {enum_result['windows_done']}개 윈도우, "
                    f"{enum_result['rows']:,}행, 호출 {enum_result['calls']:,}"
                )
            info["windows_pending"] = store.pending_window_count(spec.key)

            # 4) 상세 적재 (상세 API 예산 전부)
            item_usage.flush()
            if item_usage.remaining_budget() > 0:
                detail_stats = drain_details(
                    store, client, spec,
                    workers=args.detail_workers,
                    batch_size=args.batch_size,
                    store_raw=not args.no_raw,
                    since=args.detail_since,
                )
                item_usage.flush()
                info["details"] = detail_stats
                _log(
                    f"[{spec.key}] 상세 적재 완료: 성공 {detail_stats['ok']:,}, "
                    f"데이터없음 {detail_stats['not_found']}, 지연 {detail_stats['deferred']}, "
                    f"실패 {detail_stats['failed']}"
                )
            else:
                _log(f"[{spec.key}] 상세 API 잔여 예산 없음 → 상세 적재 생략")
        except BudgetExhausted as exc:
            info["stop"] = f"예산 소진: {exc}"
            _log(f"[{spec.key}] {exc}")
        except QuotaExceeded as exc:
            info["stop"] = f"쿼터 중단: {exc}"
            _log(f"[{spec.key}] 쿼터 중단: {exc}")
        except FatalApiError as exc:
            info["stop"] = f"치명적 오류: {exc}"
            _log(f"[{spec.key}] 치명적 오류: {exc}")
        except TransientError as exc:
            info["stop"] = f"일시 오류: {exc}"
            _log(f"[{spec.key}] 일시 오류(다음 실행 재시도): {exc}")
        finally:
            for kind in API_KINDS:
                usages[kind].flush()
                usages[kind].flush_observation()
            info["usage"] = {
                kind: {
                    "used_before": info["usage"][kind]["used_before"],
                    "used_after": store.api_usage_get(spec.key, kind, day_s),
                    "server_remaining": usages[kind].remaining_quota,
                }
                for kind in API_KINDS
            }
            info["queue"] = store.queue_stats(spec.key)
            info["list_rows"] = store.list_row_count(spec.key)
            info["item_rows"] = store.item_row_count(spec.key)
            summary["services"][spec.key] = info

    summary["finished_at"] = ts_kst()
    store.run_log_finish(run_id, summary)
    _print_summary(store, summary)
    return 0


# --------------------------------------------------------------------------- #
# 명령: smoke
# --------------------------------------------------------------------------- #

def cmd_smoke(store: Store, args: argparse.Namespace) -> int:
    service_keys = _resolve_services(args.service)
    day_s = d2s(today_kst())
    _log(f"스모크 테스트 시작 | 오퍼레이션당 최대 {args.budget:,}콜, 상세 {args.details}건")
    results: dict[str, Any] = {}
    for service_key in service_keys:
        spec = SERVICES[service_key]
        # 스모크는 "이번 실행에서 추가로 쓸 수 있는 호출 수"를 예산으로 받는다.
        usages = {}
        for kind in API_KINDS:
            already = store.api_usage_get(spec.key, kind, day_s)
            usages[kind] = Usage(
                store, spec.key, kind, day_s,
                budget=already + args.budget, reserve=0,
            )
        client = ApiClient(args.service_key, spec, usages)
        info: dict[str, Any] = {"used_before": {k: usages[k].used for k in API_KINDS}}
        try:
            inc = enumerate_incremental(store, client, spec, workers=args.list_workers)
            info["incremental"] = inc
            stats = drain_details(
                store, client, spec,
                workers=args.detail_workers,
                max_items=args.details,
                batch_size=args.batch_size,
                store_raw=not args.no_raw,
            )
            info["details"] = stats
        except (BudgetExhausted, QuotaExceeded, FatalApiError) as exc:
            info["stop"] = str(exc)
        finally:
            for kind in API_KINDS:
                usages[kind].flush()
                usages[kind].flush_observation()
            info["used_after"] = {
                k: store.api_usage_get(spec.key, k, day_s) for k in API_KINDS
            }
            info["server_remaining"] = {
                k: usages[k].remaining_quota for k in API_KINDS
            }
            info["samples"] = _sample_rows(store, spec)
            results[spec.key] = info

    print()
    print("=" * 78)
    print("스모크 테스트 결과")
    print("=" * 78)
    for service_key, info in results.items():
        spec = SERVICES[service_key]
        print(f"\n[{spec.key}] {spec.label}")
        inc = info.get("incremental", {})
        print(f"  증분 목록: {inc.get('start')}~{inc.get('end')} → {inc.get('rows', 0):,}행 "
              f"(호출 {inc.get('calls', 0)})")
        d = info.get("details", {})
        print(f"  상세 적재: 성공 {d.get('ok', 0)}, 데이터없음 {d.get('not_found', 0)}, "
              f"지연 {d.get('deferred', 0)}, 실패 {d.get('failed', 0)}")
        before = info.get("used_before", {})
        after = info.get("used_after", {})
        remain = info.get("server_remaining", {})
        print(f"  오늘 사용(목록/상세): {before.get('list')}/{before.get('item')} → "
              f"{after.get('list')}/{after.get('item')} "
              f"(서버 잔여 목록/상세: {fmt_int(remain.get('list'))}/{fmt_int(remain.get('item'))})")
        print(f"  적재 현황: 목록 {store.list_row_count(spec.key):,}행 / "
              f"상세 {store.item_row_count(spec.key):,}행 / 대기 {store.pending_queue(spec.key):,}건")
        if info.get("stop"):
            print(f"  중단 사유: {info['stop']}")
        for sample in info.get("samples", []):
            print(f"  - {sample}")
    print()
    return 0


# --------------------------------------------------------------------------- #
# 명령: status
# --------------------------------------------------------------------------- #

def cmd_status(store: Store, args: argparse.Namespace) -> int:
    service_keys = _resolve_services(args.service)
    today = today_kst()
    day_s = d2s(today)
    print("=" * 78)
    print(f"수집 현황 — {ts_kst()} (KST)")
    print(f"DB: {store.path}")
    print("=" * 78)
    for service_key in service_keys:
        spec = SERVICES[service_key]
        used = {kind: store.api_usage_get(spec.key, kind, day_s) for kind in API_KINDS}
        server_remaining = {
            kind: store.last_quota_remaining(spec.key, kind) for kind in API_KINDS
        }
        list_rows = store.list_row_count(spec.key)
        item_rows = store.item_row_count(spec.key)
        queue = store.queue_stats(spec.key)
        pending = store.pending_queue(spec.key)
        windows_pending = store.pending_window_count(spec.key)
        windows_done = store.window_done(spec.key)
        windows_deferred = int(store.conn.execute(
            "SELECT COUNT(*) c FROM list_window WHERE service=? AND state='deferred'",
            (spec.key,),
        ).fetchone()["c"])
        deficient_list = store.deficient_windows(spec.key)
        deficient = len(deficient_list)
        deficient_rows = sum(
            int(w["expected_rows"]) - int(w["actual_rows"]) for w in deficient_list
        )
        last_inc = store.get_meta(f"last_incremental_day:{spec.key}")

        print(f"\n[{spec.key}] {spec.label}")
        print(f"  목록 행: {list_rows:,} / 상세 행: {item_rows:,} "
              f"({(item_rows / list_rows * 100) if list_rows else 0:.1f}%)")
        print(f"  대기열: {queue}")
        print(f"  윈도우: 완료 {windows_done} / 미완료 {windows_pending} / "
              f"재시도대기 {windows_deferred} / 행수부족 {deficient}개"
              f"({deficient_rows:,}행)")
        print(f"  오늘 사용(목록/상세): {used['list']:,} / {used['item']:,} "
              f"(마지막 확인 서버 잔여: {fmt_int(server_remaining['list'])} / "
              f"{fmt_int(server_remaining['item'])})")
        print(f"  마지막 증분 수집일: {last_inc or '-'}")
        coverage = store.coverage_by_year(spec.key)
        if coverage:
            print("  연도별 목록/상세:")
            for row in coverage:
                lr, ir = int(row["list_rows"]), int(row["item_rows"])
                pct = (ir / lr * 100) if lr else 0.0
                bar = "#" * int(pct // 10)
                print(f"    {row['year']}: {lr:>7,}행 / {ir:>7,}건 ({pct:5.1f}%) {bar}")
        if args.detail_since:
            pending = store.pending_queue(spec.key, since=args.detail_since)
        if pending:
            eta = math.ceil(pending / max(1, args.budget - args.reserve))
            print(f"  남은 상세 {pending:,}건 → 오퍼레이션당 {args.budget - args.reserve:,}건 기준 "
                  f"약 {eta}일 (목록/상세 쿼터는 별도)")
    print()
    return 0


def _resolve_services(value: str) -> list[str]:
    if value == "all":
        return ["civil", "proposal"]
    if value not in SERVICES:
        raise SystemExit(f"알 수 없는 서비스: {value} (사용 가능: all, {', '.join(SERVICES)})")
    return [value]


def _sample_rows(store: Store, spec: ServiceSpec, limit: int = 3) -> list[str]:
    out: list[str] = []
    if spec.key == "civil":
        rows = store.conn.execute(
            "SELECT faq_no,qna_title,reg_date,length(question_text) q,length(answer_text) a "
            "FROM civil_item ORDER BY fetched_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
        for r in rows:
            out.append(
                f"faqNo={r['faq_no']} reg={r['reg_date']} 제목={str(r['qna_title'])[:34]!r} "
                f"질문 {r['q']}자/답변 {r['a'] or 0}자"
            )
    else:
        rows = store.conn.execute(
            "SELECT peti_no,title,reg_date,peti_status,length(content_text) c,length(answer_text) a "
            "FROM proposal_item ORDER BY fetched_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
        for r in rows:
            out.append(
                f"petiNo={r['peti_no']} reg={r['reg_date']} status={r['peti_status']} "
                f"제목={str(r['title'])[:30]!r} 본문 {r['c']}자/답변 {r['a'] or 0}자"
            )
    return out


def _print_summary(store: Store, summary: dict[str, Any]) -> None:
    print()
    print("=" * 78)
    print(f"실행 요약 — {summary.get('run_id')} ({summary.get('finished_at')})")
    print("=" * 78)
    for service_key, info in summary["services"].items():
        spec = SERVICES[service_key]
        print(f"\n[{spec.key}] {spec.label}")
        inc = info.get("incremental")
        if inc:
            print(f"  증분 목록: {inc['start']}~{inc['end']} {inc['rows']:,}행")
        enum = info.get("enumeration")
        if enum:
            print(f"  목록 열거: {enum['windows_done']}윈도우 / {enum['rows']:,}행 / "
                  f"{enum['calls']:,}콜")
        details = info.get("details")
        if details:
            print(f"  상세 적재: 성공 {details['ok']:,} / 없음 {details['not_found']} / "
                  f"지연 {details['deferred']} / 실패 {details['failed']}")
        usage = info.get("usage") or {}
        if usage:
            for kind in API_KINDS:
                u = usage.get(kind) or {}
                print(f"  오늘 {kind} 호출: {u.get('used_before', 0):,} → "
                      f"{u.get('used_after', 0):,} (서버 잔여 {fmt_int(u.get('server_remaining'))})")
        print(f"  누적: 목록 {info.get('list_rows', 0):,}행 / 상세 {info.get('item_rows', 0):,}행")
        if info.get("queue"):
            print(f"  대기열: {info['queue']}")
        if info.get("deficient_windows"):
            print(f"  행수 부족 윈도우: {info['deficient_windows']}개 (--repair 로 재수집)")
        if info.get("skipped"):
            print(f"  건너뜀: {info['skipped']}")
        if info.get("stop"):
            print(f"  중단: {info['stop']}")
    print()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="공공데이터포털 오픈API 수집기 (archive-docent)")
    parser.add_argument("--db", default=str(DEFAULT_DB_PATH), help="SQLite 경로")
    parser.add_argument("--service-key", default=None,
                        help="서비스 키 (기본: .env의 DATA_GO_KR_SERVICE_KEY)")
    parser.add_argument("--list-workers", type=int, default=12, help="목록 페이지 동시 요청 수")
    parser.add_argument("--detail-workers", type=int, default=6, help="상세 동시 요청 수")
    parser.add_argument("--batch-size", type=int, default=200, help="상세 배치 크기")
    parser.add_argument("--no-raw", action="store_true", help="원본 응답(gzip) 저장 생략")
    parser.add_argument("--service", default="all", choices=["all", *SERVICES],
                        help="대상 서비스")
    sub = parser.add_subparsers(dest="command", required=True)

    p_run = sub.add_parser("run", help="일일 수집 실행 (증분 → 목록 열거 → 상세 적재)")
    p_run.add_argument("--budget", type=int, default=DEFAULT_BUDGET,
                       help="API 오퍼레이션(목록/상세)별 1일 호출 예산 (기본 9,700)")
    p_run.add_argument("--reserve", type=int, default=DEFAULT_RESERVE, help="안전 여유분")
    p_run.add_argument("--enum-share", type=float, default=0.9,
                       help="목록 열거 단계에 쓸 예산 비율 (기본 0.9)")
    p_run.add_argument("--refresh-budget", type=int, default=REFRESH_BUDGET_DEFAULT,
                       help="미완료 제안 재확인 최대 건수 (기본 200)")
    p_run.add_argument("--detail-since", default=None, metavar="YYYYMMDD",
                       help="이 날짜 이후 등록 항목의 상세만 수집(과거 상세 백필 생략 시)")
    p_run.add_argument("--repair", action="store_true",
                       help="행수가 부족했던 목록 윈도우를 재수집 대기로 되돌린다")

    p_smoke = sub.add_parser("smoke", help="최근 구간만 소량 적재하는 스모크 테스트")
    p_smoke.add_argument("--budget", type=int, default=120,
                        help="오퍼레이션(목록/상세)별 추가 호출 예산")
    p_smoke.add_argument("--details", type=int, default=50, help="서비스별 상세 검증 건수")

    p_status = sub.add_parser("status", help="수집 현황 출력")
    p_status.add_argument("--budget", type=int, default=DEFAULT_BUDGET)
    p_status.add_argument("--reserve", type=int, default=DEFAULT_RESERVE)
    p_status.add_argument("--detail-since", default=None, metavar="YYYYMMDD",
                          help="이 날짜 이후 상세만 집계(예: 20200101)")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    load_dotenv(ENV_PATH)
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.service_key is None:
        args.service_key = os.environ.get("DATA_GO_KR_SERVICE_KEY")
    if not args.service_key:
        print(
            "서비스 키가 없습니다. .env 에 DATA_GO_KR_SERVICE_KEY=... 를 설정하세요.",
            file=sys.stderr,
        )
        return 2
    args.service_key = decode_service_key(args.service_key)

    store = Store(Path(args.db))
    if args.command == "run":
        return cmd_run(store, args)
    if args.command == "smoke":
        return cmd_smoke(store, args)
    if args.command == "status":
        return cmd_status(store, args)
    parser.error("unknown command")
    return 2


if __name__ == "__main__":
    sys.exit(main())
