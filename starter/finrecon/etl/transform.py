"""Transform: làm sạch, chuẩn hoá, đối soát và tổng hợp doanh thu.

Nguyên tắc (được dùng làm "contract" khi nhờ AI sinh / review code ở Buổi 2):
- Tiền là số nguyên VND (không dùng float).
- Thời gian lưu UTC; ngày nghiệp vụ (business_date) theo giờ Việt Nam (UTC+7).
- Bản ghi lỗi KHÔNG bị xoá âm thầm: đưa vào bảng quarantine kèm reason.
- Hàm thuần (pure function): nhận DataFrame, trả DataFrame -> dễ test.
"""
from __future__ import annotations

from datetime import datetime, timezone

import pandas as pd

from ..config import VN_TZ

VALID_STATUS = {"SUCCESS", "FAILED", "REFUNDED", "PENDING"}
VALID_CHANNEL = {"QR", "CARD", "WALLET", "BANK_TRANSFER"}


def _parse_utc(value: str) -> datetime | None:
    """Chỉ chấp nhận timestamp có múi giờ; trả None nếu thiếu/sai."""
    try:
        ts = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        return None
    if ts.tzinfo is None:
        return None
    return ts


def _reject_reason(row: pd.Series) -> str | None:
    # TODO (Buổi 2): trả về mã lỗi đầu tiên của dòng hoặc None — prompt P2.1
    raise NotImplementedError("TODO Buổi 2: _reject_reason")


def clean_transactions(raw: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Trả về (clean, quarantine, stats)."""
    df = raw.apply(lambda s: s.str.strip())
    before = len(df)
    df = df.drop_duplicates()                      # 1) bỏ bản ghi trùng hoàn toàn
    exact_dups = before - len(df)

    reasons = df.apply(_reject_reason, axis=1)     # 2) validate từng dòng
    quarantine = df[reasons.notna()].assign(reason=reasons[reasons.notna()])
    good = df[reasons.isna()].copy()

    conflict = good["txn_id"].duplicated(keep=False)  # 3) cùng txn_id nhưng khác nội dung
    quarantine = pd.concat([quarantine, good[conflict].assign(reason="conflicting_duplicate")])
    good = good[~conflict]

    ts = good["txn_time"].map(_parse_utc)
    good["txn_time_utc"] = ts.map(lambda t: t.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"))
    good["business_date"] = ts.map(lambda t: t.astimezone(VN_TZ).date().isoformat())
    good["amount_vnd"] = good["amount_vnd"].astype("int64")
    clean = good[["txn_id", "merchant_id", "customer_id", "txn_time_utc", "business_date",
                  "amount_vnd", "channel", "status"]].sort_values("txn_id").reset_index(drop=True)
    stats = {"input_rows": before, "exact_duplicates": exact_dups, "clean_rows": len(clean),
             "quarantined": len(quarantine),
             "quarantine_by_reason": quarantine["reason"].value_counts().sort_index().to_dict()}
    return clean, quarantine.reset_index(drop=True), stats


def clean_settlements(raw: pd.DataFrame) -> pd.DataFrame:
    df = raw.apply(lambda s: s.str.strip()).drop_duplicates()
    df["settled_amount_vnd"] = df["settled_amount_vnd"].astype("int64")
    df["fee_vnd"] = df["fee_vnd"].astype("int64")
    return df.sort_values("bank_ref").reset_index(drop=True)


def reconcile(tx: pd.DataFrame, st: pd.DataFrame) -> pd.DataFrame:
    """Đối soát giao dịch SUCCESS của gateway với file settlement của ngân hàng.

    Kết quả: MATCHED | AMOUNT_MISMATCH | MISSING_IN_BANK | ORPHAN_IN_BANK.
    Dùng FULL OUTER JOIN để không bỏ sót phía nào.
    """
    # TODO (Buổi 2): FULL OUTER JOIN theo txn_id, 4 kết quả — prompt P2.2
    raise NotImplementedError("TODO Buổi 2: reconcile")


def daily_merchant_revenue(tx: pd.DataFrame, merchants: pd.DataFrame) -> pd.DataFrame:
    """Doanh thu theo (business_date, merchant). Grain: 1 dòng / ngày / merchant."""
    # TODO (Buổi 2): group by business_date, merchant_id; phí làm tròn xuống từng giao dịch — prompt P2.2
    raise NotImplementedError("TODO Buổi 2: daily_merchant_revenue")
