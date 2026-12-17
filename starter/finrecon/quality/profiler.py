"""Data profiling: thống kê mô tả từng cột (Buổi 5).

Profile là "bằng chứng" đưa cho AI để đề xuất rule. Không đưa dữ liệu thô
(có thể chứa PII) vào prompt: chỉ đưa thống kê + vài giá trị mẫu đã che.
"""
from __future__ import annotations

import re

import pandas as pd

from ..config import SENSITIVE_COLUMNS


def _shape(v: str) -> str:
    """Biến giá trị thành 'mẫu hình' (pattern): TX0001234 -> AA9999999."""
    return re.sub(r"[0-9]", "9", re.sub(r"[A-Za-z]", "A", str(v)))


def profile_frame(df: pd.DataFrame, table: str, top_k: int = 5) -> dict:
    cols = {}
    for c in df.columns:
        s = df[c]
        as_str = s.astype(str)
        blank = s.isna() | (as_str.str.strip() == "")
        numeric = pd.to_numeric(s, errors="coerce")
        info = {
            "dtype": str(s.dtype), "rows": int(len(s)), "null_or_blank": int(blank.sum()),
            "null_pct": round(float(blank.mean()) * 100, 2) if len(s) else 0.0,
            "distinct": int(s.nunique(dropna=True)),
            "patterns": as_str.map(_shape).value_counts().head(3).to_dict(),
        }
        if numeric.notna().mean() > 0.95:
            info.update(min=float(numeric.min()), max=float(numeric.max()),
                        mean=round(float(numeric.mean()), 2), negative=int((numeric < 0).sum()))
        if f"{table}.{c}" in SENSITIVE_COLUMNS:
            info["top_values"] = "<redacted: sensitive column>"
        else:
            info["top_values"] = as_str.value_counts().head(top_k).to_dict()
        cols[c] = info
    dup_rows = int(df.duplicated().sum())
    return {"table": table, "rows": int(len(df)), "duplicate_rows": dup_rows, "columns": cols}
