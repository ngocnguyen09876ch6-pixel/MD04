"""Airflow DAG (Buổi 2): chạy pipeline đối soát hằng ngày lúc 06:00 giờ Việt Nam.

Viết theo TaskFlow API. Tương thích Airflow 2.7+ và 3.x (import có fallback).
Nguyên tắc DAG tốt (dùng làm checklist khi review DAG do AI sinh):
- Không chạy code nặng ở top-level (scheduler parse file liên tục).
- Task idempotent: chạy lại cùng ngày cho cùng kết quả.
- Có retries, retry_delay, execution_timeout; catchup=False nếu không cần backfill.
- Truyền qua XCom chỉ METADATA nhỏ (đường dẫn, số dòng), không truyền DataFrame.
- Thất bại phải có cảnh báo (on_failure_callback).
"""
from __future__ import annotations

from datetime import datetime, timedelta

try:  # Airflow 3.x
    from airflow.sdk import dag, task
except ImportError:  # Airflow 2.x
    from airflow.decorators import dag, task

PROJECT_ROOT = "/opt/airflow/finrecon"  # thư mục mount project trong container


def notify_failure(context) -> None:
    ti = context["task_instance"]
    # Thực tế: gửi Slack/Teams/Email. Ở đây ghi log để bài Buổi 6 phân tích.
    print(f"[ALERT] DAG {ti.dag_id} task {ti.task_id} failed, try={ti.try_number}")


DEFAULT_ARGS = {
    "owner": "data-team",
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
    "execution_timeout": timedelta(minutes=30),
    "on_failure_callback": notify_failure,
}


@dag(
    dag_id="finrecon_daily_reconciliation",
    schedule="0 23 * * *",            # 23:00 UTC = 06:00 giờ Việt Nam
    start_date=datetime(2026, 11, 1),
    catchup=False,
    max_active_runs=1,
    default_args=DEFAULT_ARGS,
    tags=["finrecon", "module4"],
)
def finrecon_daily():
    @task
    def check_sources() -> dict:
        import sys
        from pathlib import Path
        sys.path.insert(0, PROJECT_ROOT)
        from finrecon.etl.extract import extract_all  # import trong task, không ở top-level
        src = extract_all(Path(PROJECT_ROOT) / "data" / "raw")   # raise SchemaDriftError nếu sai contract
        return {k: len(v) for k, v in src.items()}

    @task
    def run_pipeline(source_counts: dict) -> dict:
        import sys
        sys.path.insert(0, PROJECT_ROOT)
        from finrecon.etl.pipeline import run
        metrics = run(echo=False)          # gồm quality gate; lỗi -> raise -> Airflow retry/alert
        return {"run_id": metrics["run_id"], "reconciliation": metrics["reconciliation"],
                "dq_score": metrics["dq_score"]}

    @task
    def evaluate_alerts(result: dict) -> list:
        import sys
        sys.path.insert(0, PROJECT_ROOT)
        from finrecon.ops.monitor import evaluate, load_history
        alerts = evaluate(load_history())
        for a in alerts:
            print(f"[{a['severity'].upper()}] {a['alert']}: {a['message']} -> {a['runbook']}")
        return alerts

    evaluate_alerts(run_pipeline(check_sources()))


finrecon_daily()
