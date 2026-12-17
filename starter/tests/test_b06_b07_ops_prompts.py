"""Buổi 6-7 — log analysis, RCA có grounding, monitoring, performance, prompt library."""
import json

import pytest

from finrecon import prompt_lib
from finrecon.config import PATHS
from finrecon.ops import drills, monitor, perf, rca
from finrecon.ops.log_analyzer import summarize, template
from finrecon.prompt_eval import run_all


def test_template_masks_variables():
    assert template("loaded 2800 rows from /data/raw/tx.csv for TX0001234") == "loaded <NUM> rows from <PATH> for <TX_ID>"


def test_airflow_log_first_error_and_retries():
    s = summarize(PATHS.fixtures / "logs" / "airflow_task_failed.log")
    assert s["by_level"]["ERROR"] == 3
    assert "SchemaDriftError" in s["first_error"]["msg"]
    assert s["top_templates"][0]["count"] == 3


@pytest.fixture(scope="module")
def schema_incident():
    return drills.run_drill("schema_drift")


def test_drill_creates_real_failure(schema_incident):
    assert schema_incident["pipeline_status"] == "FAILED" and "SchemaDriftError" in schema_incident["error"]


def test_rca_keeps_only_grounded_hypotheses(schema_incident):
    r = rca.analyze(PATHS.root / schema_incident["incident_dir"])
    assert r["hypotheses"] and all(set(h["evidence"]) <= {e["id"] for e in r["evidence"]} for h in r["hypotheses"])
    assert any("E99" in h["evidence"] for h in r["unsupported_hypotheses"])
    assert r["hypotheses"][0]["confidence"] >= r["hypotheses"][-1]["confidence"]


def test_monitor_threshold_and_zscore():
    base = {"status": "SUCCESS", "dq_score": 100, "quarantined_rows": 12, "duration_s": 2,
            "reconciliation": {"MISSING_IN_BANK": 12}, "tables": {"stg_transactions": 2780}}
    hist = [dict(base, tables={"stg_transactions": 2780 + i}) for i in range(7)]
    hist.append(dict(base, status="FAILED", tables={"stg_transactions": 1500}, quarantined_rows=600))
    names = {a["alert"] for a in monitor.evaluate(hist)}
    assert {"pipeline_failed", "quarantine_spike", "volume_anomaly"} <= names
    assert not monitor.evaluate(hist[:-1])


def test_perf_rewrite_keeps_result():
    r = perf.compare(PATHS.sql / "perf" / "slow_customer_stats.sql", PATHS.sql / "perf" / "fast_customer_stats.sql", repeat=2)
    assert r["same_result"] and any("CORRELATED" in p for p in r["slow"]["plan"])


def test_prompt_library_lint_clean():
    assert all(not errs for errs in prompt_lib.lint_all().values())


def test_prompt_render_requires_inputs():
    with pytest.raises(KeyError):
        prompt_lib.load("sql.generate").render(question="x")


def test_prompt_eval_all_pass_in_mock():
    r = run_all()
    assert r["passed"] == r["total"], json.dumps([x for x in r["results"] if not x["passed"]], ensure_ascii=False)
