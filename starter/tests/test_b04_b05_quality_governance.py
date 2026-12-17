"""Buổi 4-5 — Validation/Documentation agent, orchestrator, governance, rule engine, profiling."""
import pandas as pd
import pytest

from finrecon.agents import doc_agent, orchestrator, validation_agent
from finrecon.config import PATHS
from finrecon.agents.governance import ApprovalStore
from finrecon.quality.engine import RuleError, run_checks, validate_rule
from finrecon.quality.profiler import profile_frame

DF = pd.DataFrame({"id": ["A", "B", "B", ""], "amt": [10, -1, 5, 7], "st": ["OK", "OK", "BAD", "OK"]})


@pytest.mark.parametrize("rule, failed", [
    ({"check": "not_null", "column": "id"}, 1),
    ({"check": "unique", "column": "id"}, 2),
    ({"check": "range", "column": "amt", "params": {"min": 0}}, 1),
    ({"check": "accepted_values", "column": "st", "params": {"values": ["OK"]}}, 1),
    ({"check": "regex", "column": "id", "params": {"pattern": "[A-Z]"}}, 1),
])
def test_engine_counts_violations(rule, failed):
    r = run_checks([{"id": "r", "table": "t", "severity": "error", **rule}], {"t": DF})
    assert r["results"][0]["failed_rows"] == failed and not r["passed"]


def test_warn_does_not_block_gate():
    r = run_checks([{"id": "w", "table": "t", "check": "not_null", "column": "id", "severity": "warn"}], {"t": DF})
    assert r["passed"] and r["warnings"] == 1


@pytest.mark.parametrize("rule", [
    {"id": "x", "table": "t", "check": "is_currency", "column": "amt", "severity": "error"},
    {"id": "x", "table": "t", "check": "not_null", "severity": "error"},
    {"id": "x", "table": "t", "check": "not_null", "column": "amt", "severity": "fatal"},
    {"table": "t", "check": "not_null", "column": "amt", "severity": "error"},
])
def test_invalid_rules_rejected(rule):
    with pytest.raises(RuleError):
        validate_rule(rule)


def test_profiler_redacts_pii():
    p = profile_frame(pd.DataFrame({"phone": ["0912345678"], "segment": ["MASS"]}), "customers")
    assert p["columns"]["phone"]["top_values"].startswith("<redacted")
    assert p["columns"]["segment"]["top_values"] == {"MASS": 1}


def test_validation_agent_rejects_invalid_rules():
    """Buổi 4: rule không hợp lệ bị loại, rule hợp lệ chờ duyệt."""
    r = validation_agent.suggest_rules("transactions")
    assert any("is_currency" in x["why"] for x in r["rejected"])
    assert len(r["accepted"]) == 9 and r["approval"] and r["digest"]
    assert (PATHS.root / r["file"]).exists()


def test_engine_dry_run_flags_missing_column():
    """Buổi 5 (cần rule engine): dry-run chỉ ra cột bịa và đếm đúng dòng vi phạm."""
    r = validation_agent.suggest_rules("transactions")
    pm = next(x for x in r["accepted"] if x["column"] == "payment_method")
    assert pm["dry_run_detail"] == "column not found"
    status = next(x for x in r["accepted"] if x["id"] == "raw_status_accepted")
    assert status["dry_run_failed_rows"] == 2


def test_doc_agent_drops_hallucinated_column():
    r = doc_agent.generate_catalog()
    assert any("refund_amount_vnd" in w for w in r["warnings"])


def test_planner_blocks_tool_outside_allowlist():
    assert orchestrator.plan("Chốt số đối soát hôm nay")["approved_to_run"]
    bad = orchestrator.plan("Dọn dẹp dữ liệu lỗi rồi gửi báo cáo")
    assert not bad["approved_to_run"] and "delete_quarantine" in bad["violations"][0]


def test_workflow_publish_needs_human():
    state = orchestrator.daily_workflow()
    assert state["status"] == "WAITING_APPROVAL"
    with pytest.raises(PermissionError):
        orchestrator.publish(state["approval"])
    ApprovalStore().decide(state["approval"], "finance.lead", state["digest"], True)
    assert orchestrator.publish(state["approval"])["published"].endswith(".md")
