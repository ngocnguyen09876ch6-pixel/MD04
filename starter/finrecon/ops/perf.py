"""AI hỗ trợ Performance Tuning (Buổi 6) — đo trước, tối ưu sau.

So sánh query chậm (sql/perf/slow_*.sql) với bản tối ưu (fast_*.sql):
- EXPLAIN QUERY PLAN để thấy SCAN (quét toàn bảng) vs SEARCH ... USING INDEX.
- Thời gian chạy trung vị qua nhiều lần (tránh kết luận từ 1 lần đo).
- Kiểm tra KẾT QUẢ GIỐNG NHAU — tối ưu mà sai kết quả là lỗi, không phải tối ưu.
"""
from __future__ import annotations

import shutil
import sqlite3
import statistics
import time
from pathlib import Path

from ..config import PATHS

INDEXES = [
    "CREATE INDEX IF NOT EXISTS ix_tx_customer ON stg_transactions(customer_id, status)",
    "CREATE INDEX IF NOT EXISTS ix_tx_merchant_date ON stg_transactions(merchant_id, business_date)",
]


def _time(con, sql: str, repeat: int) -> tuple[float, list]:
    times, rows = [], []
    for _ in range(repeat):
        t0 = time.perf_counter()
        rows = con.execute(sql).fetchall()
        times.append((time.perf_counter() - t0) * 1000)
    return round(statistics.median(times), 2), rows


def compare(slow: Path, fast: Path, repeat: int = 5, with_indexes: bool = True) -> dict:
    work = PATHS.ensure().output / "perf_copy.db"   # làm trên BẢN SAO, không đụng warehouse thật
    shutil.copyfile(PATHS.warehouse, work)
    con = sqlite3.connect(work)
    try:
        s_sql, f_sql = slow.read_text(encoding="utf-8"), fast.read_text(encoding="utf-8")
        def plan(q: str) -> list[str]:
            return [r[3] for r in con.execute("EXPLAIN QUERY PLAN " + q)]

        before = {"plan": plan(s_sql)}
        before["ms"], s_rows = _time(con, s_sql, repeat)
        if with_indexes:
            for ddl in INDEXES:
                con.execute(ddl)
            con.execute("ANALYZE")
        after = {"plan": plan(f_sql)}
        after["ms"], f_rows = _time(con, f_sql, repeat)
        same = sorted(map(tuple, s_rows)) == sorted(map(tuple, f_rows))
        return {"slow": before, "fast": after, "same_result": same, "rows": len(f_rows),
                "speedup": round(before["ms"] / after["ms"], 1) if after["ms"] else None,
                "indexes": INDEXES if with_indexes else []}
    finally:
        con.close()
        work.unlink(missing_ok=True)
