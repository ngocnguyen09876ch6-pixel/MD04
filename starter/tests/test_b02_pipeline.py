"""Buổi 2 — Python ETL, PySpark parity, Airflow DAG: test bất biến, case biên, idempotency."""
import ast
import importlib.util

import pandas as pd
import pytest

from finrecon.config import PATHS
from finrecon.etl.pipeline import run
from finrecon.etl.transform import clean_transactions, daily_merchant_revenue, reconcile

BASE = dict(txn_id="TX0000001", merchant_id="M001", customer_id="C0001", txn_time="2026-11-01T10:00:00Z",
            amount_vnd="100000", currency="VND", channel="QR", status="SUCCESS")


def frame(*overrides):
    return pd.DataFrame([{**BASE, **o} for o in overrides])


@pytest.mark.parametrize("override, reason", [
    ({"merchant_id": ""}, "missing_merchant_id"),
    ({"amount_vnd": "-5000"}, "amount_not_positive"),
    ({"amount_vnd": "1,250,000"}, "amount_not_integer"),
    ({"amount_vnd": "99.5"}, "amount_not_integer"),
    ({"status": "SUCESS"}, "invalid_status"),
    ({"currency": "USD"}, "unsupported_currency"),
    ({"txn_time": "2026-11-01 10:00:00"}, "timezone_missing_or_invalid"),
])
def test_bad_rows_go_to_quarantine(override, reason):
    clean, q, _ = clean_transactions(frame(override))
    assert clean.empty and q.loc[0, "reason"] == reason


def test_business_date_uses_vietnam_time():
    clean, _, _ = clean_transactions(frame({"txn_time": "2026-11-04T17:30:00Z"}))  # 00:30 ngày 05/11 giờ VN
    assert clean.loc[0, "business_date"] == "2026-11-05"
    assert clean.loc[0, "txn_time_utc"] == "2026-11-04 17:30:00"


def test_row_conservation_invariant():
    raw = frame({}, {}, {"txn_id": "TX0000002", "amount_vnd": "0"}, {"txn_id": "TX0000003"})
    clean, q, stats = clean_transactions(raw)
    assert len(raw) == len(clean) + len(q) + stats["exact_duplicates"]


def test_conflicting_duplicate_is_quarantined():
    clean, q, _ = clean_transactions(frame({}, {"amount_vnd": "200000"}))  # cùng txn_id, khác tiền
    assert clean.empty and set(q["reason"]) == {"conflicting_duplicate"}


def test_reconcile_four_outcomes():
    tx = pd.DataFrame({"txn_id": ["A", "B", "C", "D"], "merchant_id": "M1", "business_date": "2026-11-01",
                       "amount_vnd": [100, 200, 300, 400], "status": ["SUCCESS"] * 3 + ["FAILED"]})
    st = pd.DataFrame({"bank_ref": ["r1", "r2", "r9"], "txn_id": ["A", "B", "Z"], "settle_date": "2026-11-02",
                       "settled_amount_vnd": [100, 150, 50], "fee_vnd": 0})
    got = reconcile(tx, st).set_index("txn_id")["result"].to_dict()
    assert got == {"A": "MATCHED", "B": "AMOUNT_MISMATCH", "C": "MISSING_IN_BANK", "Z": "ORPHAN_IN_BANK"}


def test_fee_is_integer_floor_per_transaction():
    tx = pd.DataFrame({"txn_id": ["A", "B"], "merchant_id": "M1", "business_date": "2026-11-01",
                       "amount_vnd": [150_001, 99_999], "status": ["SUCCESS", "SUCCESS"]})
    mer = pd.DataFrame({"merchant_id": ["M1"], "category": ["Retail"], "fee_rate_bps": [120]})
    r = daily_merchant_revenue(tx, mer).iloc[0]
    assert r["fee_vnd"] == 150_001 * 120 // 10_000 + 99_999 * 120 // 10_000
    assert r["net_vnd"] == r["gross_vnd"] - r["fee_vnd"]


def test_pipeline_is_idempotent(warehouse):
    again = run(echo=False)
    assert again["tables"] == warehouse["tables"] and again["reconciliation"] == warehouse["reconciliation"]


def test_dag_follows_best_practices():
    tree = ast.parse((PATHS.root / "dags" / "finrecon_daily_dag.py").read_text(encoding="utf-8"))
    src = ast.unparse(tree)
    top_imports = [n for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom))]
    assert not any("finrecon" in ast.unparse(n) for n in top_imports), "không import code nặng ở top-level"
    for needle in ("'retries': 2", "catchup=False", "execution_timeout", "on_failure_callback", "max_active_runs=1"):
        assert needle in src, needle


@pytest.mark.skipif(importlib.util.find_spec("pyspark") is None, reason="pyspark chưa cài")
def test_spark_parity_with_pandas():
    import sqlite3
    import sys
    from pyspark.sql import SparkSession
    sys.path.insert(0, str(PATHS.root / "spark_jobs"))
    from daily_revenue_spark import daily_revenue
    con = sqlite3.connect(PATHS.warehouse)
    tx, mer = pd.read_sql("SELECT * FROM stg_transactions", con), pd.read_sql("SELECT * FROM dim_merchants", con)
    spark = SparkSession.builder.master("local[1]").getOrCreate()
    got = daily_revenue(spark.createDataFrame(tx), spark.createDataFrame(mer)).toPandas()
    exp = daily_merchant_revenue(tx, mer)
    pd.testing.assert_frame_equal(got[exp.columns].reset_index(drop=True), exp, check_dtype=False)
    spark.stop()
