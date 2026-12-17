"""AI Root Cause Analysis + Incident Troubleshooting (Buổi 6).

Quy trình (theo tinh thần RCACopilot - Microsoft, EuroSys'24):
  thu thập bằng chứng có ID (E1, E2, ...)  ->  LLM đưa ra giả thuyết, MỖI giả thuyết
  phải trích dẫn ID bằng chứng  ->  code kiểm tra trích dẫn (chống bịa)  ->
  kỹ sư xác minh bằng "next_check" rồi mới hành động.
"""
from __future__ import annotations

import json
from pathlib import Path

from .. import prompt_lib
from ..config import PATHS
from ..llm import LLM
from .log_analyzer import summarize


SYSTEM_CONTEXT = ("Pipeline đối soát FinRecon: extract CSV (gateway + file settlement ngân hàng) -> "
                  "transform -> quality gate -> load SQLite. Chạy hằng ngày 06:00 bằng Airflow.")


def build_evidence(incident_dir: Path) -> list[dict]:
    """Gom bằng chứng từ thư mục sự cố: *.log, metrics, thay đổi gần đây, DQ report."""
    ev: list[dict] = []

    def add(kind, source, content):
        ev.append({"id": f"E{len(ev) + 1}", "kind": kind, "source": source, "content": content})

    for log in sorted(incident_dir.glob("*.log")):
        s = summarize(log)
        if s["first_error"]:
            add("log_first_error", log.name, s["first_error"])
        for t in s["top_templates"][:4]:
            add("log_pattern", log.name, t)
    for name, kind in (("metrics_history.jsonl", "metrics"), ("dq_report.json", "dq_report")):
        p = incident_dir / name
        if p.exists():
            text = p.read_text(encoding="utf-8")
            if name.endswith(".jsonl"):
                rows = [json.loads(x) for x in text.splitlines() if x.strip()][-4:]
                add(kind, name, [{k: r.get(k) for k in ("run_id", "status", "duration_s", "tables", "error_type")}
                                 for r in rows])
            else:
                d = json.loads(text)
                add(kind, name, [r for r in d.get("results", []) if not r["passed"]])
    changes = incident_dir / "recent_changes.md"
    if changes.exists():
        add("change_log", changes.name, changes.read_text(encoding="utf-8")[:1500])
    return ev


def analyze(incident_dir: Path, llm: LLM | None = None) -> dict:
    # TODO (Buổi 6): gọi ops.rca, chỉ giữ giả thuyết trích dẫn bằng chứng tồn tại — prompt P6.2
    raise NotImplementedError("TODO Buổi 6: analyze")


def analyze_logs_only(log_path: Path, llm: LLM | None = None) -> dict:
    """Bản rút gọn dùng trong orchestrator khi pipeline vừa lỗi."""
    tmp = PATHS.ensure().output / "incident_live"
    tmp.mkdir(exist_ok=True)
    (tmp / "pipeline.log").write_text(log_path.read_text(encoding="utf-8"), encoding="utf-8")
    hist = PATHS.output / "metrics_history.jsonl"
    if hist.exists():
        (tmp / "metrics_history.jsonl").write_text(hist.read_text(encoding="utf-8"), encoding="utf-8")
    return analyze(tmp, llm)
