"""Pipeline ETL end-to-end: extract -> transform -> quality gate -> load -> metrics.

Đây là "xương sống" của dự án. Các buổi sau gắn thêm:
- Buổi 2: Airflow DAG gọi lại từng bước; PySpark thay cho bước tổng hợp.
- Buổi 5: quality gate dùng rule YAML.
- Buổi 6: log JSON + metrics_history là đầu vào cho monitoring / RCA.
"""
from __future__ import annotations

import json
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from ..config import PATHS
from ..logutil import JsonLogger
from ..quality.engine import load_rules, run_checks
from .extract import SchemaDriftError, extract_all
from .load import load_tables
from .transform import clean_settlements, clean_transactions, daily_merchant_revenue, reconcile


class QualityGateError(RuntimeError):
    pass


def run(raw_dir: Path | None = None, db_path: Path | None = None, rules_dir: Path | None = None,
        quality_gate: bool = True, echo: bool = True) -> dict:
    paths = PATHS.ensure()
    raw_dir, db_path = raw_dir or paths.raw, db_path or paths.warehouse
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:6]
    log = JsonLogger(paths.logs / "pipeline.log", run_id, echo=echo)
    t0 = time.perf_counter()
    metrics: dict = {"run_id": run_id, "started_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    log.info("pipeline", "run_started", f"raw={raw_dir.name}")
    try:
        # 1) Extract
        src = extract_all(raw_dir)
        log.info("extract", "sources_read", ", ".join(f"{k}={len(v)}" for k, v in src.items()),
                 rows={k: len(v) for k, v in src.items()})

        # 2) Transform
        tx, quarantine, tx_stats = clean_transactions(src["transactions"])
        st = clean_settlements(src["settlements"])
        merchants = src["merchants"].assign(fee_rate_bps=src["merchants"]["fee_rate_bps"].astype("int64"))
        recon = reconcile(tx, st)
        revenue = daily_merchant_revenue(tx, merchants)
        log.info("transform", "transactions_cleaned",
                 f"clean={tx_stats['clean_rows']} quarantined={tx_stats['quarantined']}", **tx_stats)
        if tx_stats["quarantined"]:
            log.warn("transform", "rows_quarantined", json.dumps(tx_stats["quarantine_by_reason"]))
        recon_counts = recon["result"].value_counts().sort_index().to_dict()
        log.info("transform", "reconciled", json.dumps(recon_counts), counts=recon_counts)

        tables = {"dim_merchants": merchants, "dim_customers": src["customers"],
                  "stg_transactions": tx, "stg_settlements": st, "quarantine_transactions": quarantine,
                  "mart_reconciliation": recon, "mart_daily_merchant_revenue": revenue}

        # 3) Quality gate — chặn trước khi publish
        try:
            dq = run_checks(load_rules(rules_dir or paths.rules), tables)
        except NotImplementedError:  # starter: rule engine được hoàn thiện ở Buổi 5
            dq = {"passed": True, "score": None, "errors": 0, "warnings": 0, "results": [], "skipped": True}
        (paths.output / "dq_report.json").write_text(json.dumps(dq, ensure_ascii=False, indent=2), "utf-8")
        log.info("quality", "checks_done", f"score={dq['score']} errors={dq['errors']} warnings={dq['warnings']}")
        for r in dq["results"]:
            if r["passed"] is not None and not r["passed"]:  # None = chưa chấm (starter trước Buổi 5)
                (log.error if r["severity"] == "error" else log.warn)(
                    "quality", "check_failed", f"{r['rule_id']}: {r['detail']}", rule_id=r["rule_id"])
        if quality_gate and not dq["passed"]:
            raise QualityGateError(f"{dq['errors']} rule mức error không đạt — không publish")

        # 4) Load (atomic)
        counts = load_tables(db_path, tables)
        log.info("load", "warehouse_published", f"db={db_path.name}", tables=counts)
        metrics.update(status="SUCCESS", tables=counts, quarantine=tx_stats["quarantine_by_reason"],
                       input_rows=tx_stats["input_rows"], quarantined_rows=tx_stats["quarantined"],
                       exact_duplicates=tx_stats["exact_duplicates"], reconciliation=recon_counts,
                       dq_score=dq["score"], dq_errors=dq["errors"])
    except SchemaDriftError as e:
        log.error("extract", "schema_drift", str(e))
        metrics.update(status="FAILED", error_type="SchemaDriftError", error=str(e))
        raise
    except Exception as e:  # noqa: BLE001 - log mọi lỗi rồi ném lại cho orchestrator
        log.error("pipeline", "run_failed", f"{type(e).__name__}: {e}")
        metrics.update(status="FAILED", error_type=type(e).__name__, error=str(e))
        raise
    finally:
        metrics["duration_s"] = round(time.perf_counter() - t0, 3)
        with (paths.output / "metrics_history.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(metrics, ensure_ascii=False) + "\n")
        (paths.output / "run_metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), "utf-8")
        log.info("pipeline", "run_finished", f"status={metrics.get('status')} {metrics['duration_s']}s")
    return metrics
