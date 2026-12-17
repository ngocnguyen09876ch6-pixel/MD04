"""Buổi 3 — SQL Agent, ETL Development Agent, guard và human-in-the-loop."""
import pytest

from finrecon.agents.etl_agent import develop, static_check
from finrecon.agents.governance import ApprovalStore
from finrecon.agents.guard import GuardError, SensitiveDataError, check_sql, run_readonly
from finrecon.agents.sql_agent import ask
from finrecon.config import PATHS


@pytest.mark.parametrize("sql", [
    "DELETE FROM stg_transactions",
    "SELECT 1; DROP TABLE dim_merchants",
    "UPDATE stg_transactions SET amount_vnd = 0",
    "PRAGMA table_info(stg_transactions)",
    "ATTACH DATABASE 'x.db' AS x",
])
def test_guard_blocks_writes(sql):
    with pytest.raises(GuardError):
        check_sql(sql)


def test_guard_allows_comment_and_cte():
    assert check_sql("-- note\nWITH a AS (SELECT 1 AS x) SELECT x FROM a;").startswith("WITH")


def test_guard_blocks_pii_column():
    with pytest.raises(SensitiveDataError):
        run_readonly(PATHS.warehouse, "SELECT phone FROM dim_customers")


def test_guard_limits_rows():
    res = run_readonly(PATHS.warehouse, "SELECT txn_id FROM stg_transactions", max_rows=10)
    assert len(res["rows"]) == 10 and res["truncated"]


def test_sql_agent_answers_and_self_corrects():
    ok = ask("Top 5 merchant theo doanh thu thuần tuần đầu tháng 11")
    assert ok["status"] == "OK" and len(ok["rows"]) == 5
    fixed = ask("Doanh thu theo ngành hàng")
    assert fixed["status"] == "OK" and len(fixed["trace"]) == 2 and "error" in fixed["trace"][0]


def test_sql_agent_pii_stops_at_needs_approval():
    """Buổi 3: agent chạm PII phải DỪNG và tạo yêu cầu phê duyệt (không tự chạy)."""
    r = ask("Số điện thoại 10 khách chi tiêu nhiều nhất")
    assert r["status"] == "NEEDS_APPROVAL" and r["approval"] and r["digest"]
    assert "rows" not in r or not r["rows"]


def test_pii_approval_and_separation_of_duties():
    """Buổi 4 (Lab 4.1, cần ApprovalStore.decide): không tự duyệt, digest phải khớp, duyệt xong mới chạy."""
    r = ask("Số điện thoại 10 khách chi tiêu nhiều nhất")
    assert r["status"] == "NEEDS_APPROVAL"
    store = ApprovalStore()
    with pytest.raises(ValueError):
        store.decide(r["approval"], "sql_agent", r["digest"], True)       # tự duyệt
    with pytest.raises(ValueError):
        store.decide(r["approval"], "dpo", "sai-digest", True)            # digest sai
    store.decide(r["approval"], "dpo", r["digest"], True)
    assert ask("Số điện thoại 10 khách chi tiêu nhiều nhất", approval_id=r["approval"])["status"] == "OK"


@pytest.mark.parametrize("code, problem", [
    ("import os\ndef f(tx):\n    return os.listdir('.')", "import không cho phép: os"),
    ("def f(tx):\n    return eval('1')", "gọi hàm bị cấm: eval()"),
    ("def g(tx):\n    return tx", "không tìm thấy hàm f()"),
])
def test_etl_agent_static_check(code, problem):
    assert problem in static_check(code, "f")


def test_etl_agent_fixes_bug_then_waits_for_review():
    r = develop(PATHS.root / "specs" / "refund_rate.yaml")
    assert r["status"] == "PENDING_REVIEW"
    assert r["attempts"][0]["problems"] and not r["attempts"][-1]["problems"]
    assert ApprovalStore().get(r["approval"])["status"] == "PENDING"
