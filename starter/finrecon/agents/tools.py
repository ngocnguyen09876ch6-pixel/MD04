"""Tool registry: những "bàn tay" mà agent được phép dùng.

Mỗi tool khai báo: tên, mô tả (cho LLM đọc), mức rủi ro, tham số.
Agent chỉ được gọi tool có trong registry -> LLM không thể "bịa" ra hành động mới.
Định dạng gần giống function calling / MCP tool để dễ chuyển sang framework thật.
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import pandas as pd

from ..config import PATHS, SENSITIVE_COLUMNS
from ..quality.profiler import profile_frame
from .guard import run_readonly

BUSINESS_RULES = """- Doanh thu gộp (gross_vnd) = SUM(amount_vnd) của giao dịch status = 'SUCCESS'.
- Phí = gross * fee_rate_bps / 10000 ; doanh thu thuần net_vnd = gross_vnd - fee_vnd.
- business_date là ngày theo giờ Việt Nam (UTC+7), đã tính sẵn; txn_time_utc là giờ UTC.
- Tỷ lệ thành công = success_count / txn_count (tính trên mọi trạng thái).
- Kết quả đối soát (mart_reconciliation.result): MATCHED, AMOUNT_MISMATCH, MISSING_IN_BANK, ORPHAN_IN_BANK.
- Tiền là số nguyên VND. Dữ liệu từ 2026-11-01 đến 2026-11-14."""


def describe_schema(db_path: Path | None = None) -> str:
    db = db_path or PATHS.warehouse
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        lines = []
        tables = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
        for t in tables:
            n = con.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
            cols = []
            for _, name, typ, *_ in con.execute(f'PRAGMA table_info("{t}")'):
                tag = " [PII]" if f"{t}.{name}" in SENSITIVE_COLUMNS else ""
                cols.append(f"{name} {typ or 'TEXT'}{tag}")
            lines.append(f"{t}({', '.join(cols)})  -- {n} rows")
        return "\n".join(lines)
    finally:
        con.close()


def _profile(table: str) -> dict:
    con = sqlite3.connect(f"file:{PATHS.warehouse}?mode=ro", uri=True)
    try:
        df = pd.read_sql_query(f'SELECT * FROM "{table}"', con)
    finally:
        con.close()
    return profile_frame(df, table)


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    risk: str              # read | compute | write
    params: dict
    fn: Callable


REGISTRY: dict[str, Tool] = {
    "list_schema": Tool("list_schema", "Liệt kê bảng, cột, kiểu dữ liệu và số dòng của warehouse",
                        "read", {}, lambda: describe_schema()),
    "run_sql": Tool("run_sql", "Chạy 1 câu SELECT read-only, tối đa 200 dòng", "read",
                    {"sql": "string"}, lambda sql: run_readonly(PATHS.warehouse, sql)),
    "profile_table": Tool("profile_table", "Thống kê mô tả các cột của một bảng", "read",
                          {"table": "string"}, _profile),
}


def call(name: str, **kwargs):
    if name not in REGISTRY:
        raise PermissionError(f"tool '{name}' không có trong allowlist")
    tool = REGISTRY[name]
    unknown = set(kwargs) - set(tool.params)
    if unknown:
        raise ValueError(f"tham số không hợp lệ cho {name}: {sorted(unknown)}")
    return tool.fn(**kwargs)
