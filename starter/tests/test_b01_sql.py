"""Buổi 1 — SQL sinh bởi AI phải được kiểm chứng bằng ORACLE độc lập (pandas / số liệu cấy sẵn)."""
import json
import sqlite3

import pandas as pd
import pytest

from finrecon.config import PATHS


def sql_df(name: str) -> pd.DataFrame:
    """Chạy file SQL trên warehouse ở chế độ read-only (không phụ thuộc guard của Buổi 3)."""
    con = sqlite3.connect(f"file:{PATHS.warehouse}?mode=ro", uri=True)
    try:
        return pd.read_sql_query((PATHS.sql / name).read_text(encoding="utf-8"), con)
    finally:
        con.close()


@pytest.fixture(scope="module")
def stg():
    con = sqlite3.connect(PATHS.warehouse)
    yield pd.read_sql("SELECT * FROM stg_transactions", con)
    con.close()


@pytest.mark.parametrize("name", sorted(p.name for p in PATHS.sql.glob("q*.sql")))
def test_every_business_query_runs(name):
    assert len(sql_df(name)) > 0


def test_q01_gmv_matches_pandas_oracle(stg):
    got = sql_df("q01_daily_gmv.sql").set_index("business_date")["gmv_vnd"]
    exp = stg[stg.status == "SUCCESS"].groupby("business_date")["amount_vnd"].sum()
    pd.testing.assert_series_equal(got, exp, check_names=False)
    assert len(got) == 14  # 01..14/11 giờ VN


def test_q04_recon_matches_injected_issues():
    issues = json.loads((PATHS.raw / "_injected_issues.json").read_text(encoding="utf-8"))
    got = sql_df("q04_recon_summary.sql").set_index("result")["n_txn"].to_dict()
    assert got["MISSING_IN_BANK"] == len(issues["missing_in_bank"])
    assert got["AMOUNT_MISMATCH"] == len(issues["amount_mismatch"])
    assert got["ORPHAN_IN_BANK"] == len(issues["orphan_in_bank"])


@pytest.fixture(scope="module")
def mart():
    con = sqlite3.connect(PATHS.warehouse)
    yield pd.read_sql("SELECT * FROM mart_daily_merchant_revenue", con)
    con.close()


def test_q02_top5_sorted_and_in_week(mart):
    df = sql_df("q02_top_merchants_net.sql")
    assert len(df) == 5 and df["net_vnd"].is_monotonic_decreasing
    week1 = mart[(mart.business_date >= "2026-11-01") & (mart.business_date <= "2026-11-07")]
    exp = week1.groupby("merchant_id")["net_vnd"].sum().sort_values(ascending=False).head(5)
    assert df["merchant_id"].tolist() == exp.index.tolist(), "sai merchant/thứ tự: kiểm tra lọc tuần 01-07/11 theo business_date"
    assert df["net_vnd"].tolist() == exp.tolist()


def test_q03_success_rate_matches_pandas_oracle(stg):
    df = sql_df("q03_success_rate_by_channel.sql")
    assert {"channel", "total_txn", "success_txn", "success_rate"} <= set(df.columns)
    g = stg.groupby("channel")
    exp = pd.DataFrame({"total_txn": g.size(), "success_txn": g["status"].apply(lambda s: int((s == "SUCCESS").sum()))})
    exp["success_rate"] = (exp.success_txn / exp.total_txn).round(4)
    got = df.set_index("channel")
    assert got["total_txn"].sum() == len(stg)  # mẫu số gồm mọi trạng thái
    pd.testing.assert_series_equal(got["success_txn"].sort_index(), exp["success_txn"].sort_index(), check_names=False, check_dtype=False)
    assert (got["success_rate"].sort_index() - exp["success_rate"].sort_index()).abs().max() < 1e-4, "success_rate = 0? (chia số nguyên)"
    assert df["success_rate"].is_monotonic_decreasing


def test_q05_mismatch_detail_matches_injected_issues():
    issues = json.loads((PATHS.raw / "_injected_issues.json").read_text(encoding="utf-8"))
    df = sql_df("q05_mismatch_detail.sql")
    exp = set(issues["missing_in_bank"]) | set(issues["amount_mismatch"]) | set(issues["orphan_in_bank"])
    assert set(df["txn_id"]) == exp, "thiếu giao dịch? ORPHAN cần LEFT JOIN"
    assert len(df) == len(exp)
    assert "merchant_name" in df.columns
    assert df["diff_vnd"].abs().is_monotonic_decreasing


def test_q07_category_wow_matches_pandas_oracle(mart):
    df = sql_df("q07_category_wow.sql")
    assert {"category", "wow_pct"} <= set(df.columns)
    w = mart.assign(week_no=(mart.business_date > "2026-11-07").astype(int) + 1)
    p = w.pivot_table(index="category", columns="week_no", values="gross_vnd", aggfunc="sum")
    exp = (100.0 * (p[2] - p[1]) / p[1]).round(2)
    got = df.dropna(subset=["wow_pct"]).set_index("category")["wow_pct"]
    assert len(got) == len(exp), "mỗi ngành phải có đúng 1 giá trị wow_pct"
    assert (got.sort_index() - exp.sort_index()).abs().max() < 0.011


def test_q06_no_pii_and_max_three_per_segment():
    df = sql_df("q06_top_customers_by_segment.sql")
    assert not {"phone", "full_name"} & set(df.columns)
    assert df.groupby("segment")["rnk"].max().le(3).all()


def test_bad_query_differs_from_correct_definition(stg):
    """Query 'bad_daily_revenue' sai: cộng cả giao dịch không SUCCESS -> tổng lớn hơn đúng."""
    bad = sql_df("../sql/review/bad_daily_revenue.sql")["net_revenue"].sum()
    success_gross = stg[stg.status == "SUCCESS"]["amount_vnd"].sum()
    assert bad > success_gross * 0.95  # gồm cả FAILED/PENDING/REFUNDED -> phình to
