"""SQL Guard: cho phép agent chạy SQL an toàn trên warehouse (Buổi 3-4).

Phòng thủ nhiều lớp (defense in depth) — không tin vào "prompt dặn model":
1. Kiểm tra cú pháp: 1 câu lệnh, bắt đầu bằng SELECT/WITH.
2. Mở DB ở chế độ read-only (mode=ro).
3. SQLite authorizer: chỉ cho phép đọc; chặn cột nhạy cảm (PII).
4. Giới hạn số dòng trả về và thời gian chạy.
"""
from __future__ import annotations

import re
import sqlite3
import time
from pathlib import Path

from ..config import SENSITIVE_COLUMNS

FORBIDDEN = re.compile(r"\b(insert|update|delete|drop|alter|create|replace|attach|detach|pragma|vacuum|reindex)\b", re.I)


class GuardError(PermissionError):
    pass


class SensitiveDataError(GuardError):
    """Truy vấn đọc cột PII -> cần người duyệt."""


def strip_comments(sql: str) -> str:
    sql = re.sub(r"/\*.*?\*/", " ", sql, flags=re.S)
    return re.sub(r"--[^\n]*", "", sql)


def check_sql(sql: str) -> str:
    # TODO (Buổi 3): 1 câu lệnh, chỉ SELECT/WITH, chặn từ khoá ghi — prompt P3.1
    raise NotImplementedError("TODO Buổi 3: check_sql")


def run_readonly(db_path: Path, sql: str, max_rows: int = 200, timeout_s: float = 5.0,
                 allow_sensitive: bool = False) -> dict:
    s = check_sql(sql)
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    touched: set[str] = set()

    def authorizer(action, arg1, arg2, dbname, source):
        if action == sqlite3.SQLITE_READ:
            col = f"{arg1}.{arg2}"
            touched.add(col)
            if col in SENSITIVE_COLUMNS and not allow_sensitive:
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK
        if action in (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_FUNCTION, getattr(sqlite3, "SQLITE_RECURSIVE", 33)):
            return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY

    deadline = time.monotonic() + timeout_s
    con.set_authorizer(authorizer)
    con.set_progress_handler(lambda: 1 if time.monotonic() > deadline else 0, 10_000)
    t0 = time.perf_counter()
    try:
        cur = con.execute(f"SELECT * FROM ({s}) LIMIT {max_rows + 1}")
        cols = [d[0] for d in cur.description]
        rows = [dict(zip(cols, r)) for r in cur.fetchall()]
    except sqlite3.DatabaseError as e:
        sens = sorted(c for c in touched if c in SENSITIVE_COLUMNS)
        if sens and ("prohibited" in str(e) or "not authorized" in str(e)):
            raise SensitiveDataError(f"truy vấn đọc cột nhạy cảm {sens} — cần phê duyệt") from e
        if "interrupted" in str(e):
            raise GuardError(f"quá thời gian {timeout_s}s") from e
        raise
    finally:
        con.close()
    return {"columns": cols, "rows": rows[:max_rows], "truncated": len(rows) > max_rows,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1)}
