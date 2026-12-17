"""Cấu hình chung của dự án FinRecon.

Mọi đường dẫn đều tính từ thư mục gốc dự án (thư mục chứa pyproject.toml),
nên có thể chạy `python -m finrecon ...` từ thư mục `project/`.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import timedelta, timezone
from pathlib import Path

ROOT = Path(os.environ.get("FINRECON_ROOT", Path(__file__).resolve().parents[1]))

# Múi giờ nghiệp vụ: Việt Nam (UTC+7, không có DST) -> dùng offset cố định,
# tránh phụ thuộc tzdata trên Windows.
VN_TZ = timezone(timedelta(hours=7))


@dataclass(frozen=True)
class Paths:
    root: Path = ROOT
    raw: Path = ROOT / "data" / "raw"
    warehouse: Path = ROOT / "data" / "warehouse" / "finrecon.db"
    output: Path = ROOT / "output"
    logs: Path = ROOT / "logs"
    sql: Path = ROOT / "sql"
    rules: Path = ROOT / "quality_rules"
    prompts: Path = ROOT / "prompt_library"
    fixtures: Path = ROOT / "fixtures"
    approvals: Path = ROOT / "output" / "approvals"

    def ensure(self) -> "Paths":
        for p in (self.raw, self.warehouse.parent, self.output, self.logs, self.approvals):
            p.mkdir(parents=True, exist_ok=True)
        return self


PATHS = Paths()

# Cột nhạy cảm: agent không được đọc nếu chưa có phê duyệt (Buổi 4 - governance).
SENSITIVE_COLUMNS = {"customers.phone", "customers.full_name", "dim_customers.phone", "dim_customers.full_name"}
