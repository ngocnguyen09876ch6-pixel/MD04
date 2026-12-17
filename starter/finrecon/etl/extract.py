"""Extract: đọc file nguồn, kiểm tra schema (contract) trước khi xử lý."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

CONTRACTS = {
    "transactions": ["txn_id", "merchant_id", "customer_id", "txn_time", "amount_vnd",
                     "currency", "channel", "status"],
    "settlements": ["bank_ref", "txn_id", "settle_date", "settled_amount_vnd", "fee_vnd"],
    "merchants": ["merchant_id", "merchant_name", "category", "city", "fee_rate_bps",
                  "status", "onboard_date"],
    "customers": ["customer_id", "full_name", "phone", "segment", "kyc_level", "created_at"],
}


class SchemaDriftError(ValueError):
    """File nguồn không đúng contract (thiếu/thừa/đổi tên cột)."""


def read_source(raw_dir: Path, name: str) -> pd.DataFrame:
    path = raw_dir / f"{name}.csv"
    # Đọc tất cả là chuỗi: việc ép kiểu là trách nhiệm của bước transform,
    # để bản ghi lỗi được đưa vào quarantine thay vì làm hỏng cả file.
    df = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8")
    expected = CONTRACTS[name]
    if list(df.columns) != expected:
        missing = sorted(set(expected) - set(df.columns))
        extra = sorted(set(df.columns) - set(expected))
        raise SchemaDriftError(f"{path.name}: missing={missing} extra={extra}")
    return df


def extract_all(raw_dir: Path) -> dict[str, pd.DataFrame]:
    return {name: read_source(raw_dir, name) for name in CONTRACTS}
