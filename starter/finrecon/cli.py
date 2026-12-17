"""Giao diện dòng lệnh: python -m finrecon <lệnh>. Gõ `python -m finrecon -h` để xem danh sách."""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

from .config import PATHS


def _print(obj) -> None:
    print(json.dumps(obj, ensure_ascii=False, indent=2, default=str))


def _table(rows: list[dict], limit: int = 30) -> None:
    if not rows:
        print("(không có dòng nào)")
        return
    cols = list(rows[0])
    width = {c: min(28, max(len(c), *(len(str(r[c])) for r in rows[:limit]))) for c in cols}
    print(" | ".join(c.ljust(width[c]) for c in cols))
    print("-+-".join("-" * width[c] for c in cols))
    for r in rows[:limit]:
        print(" | ".join(str(r[c])[:28].ljust(width[c]) for c in cols))
    if len(rows) > limit:
        print(f"... ({len(rows)} dòng, hiển thị {limit})")


def _warehouse_tables() -> dict:
    import pandas as pd
    con = sqlite3.connect(PATHS.warehouse)
    try:
        names = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        return {n: pd.read_sql_query(f'SELECT * FROM "{n}"', con) for n in names}
    finally:
        con.close()


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="python -m finrecon", description="FinRecon — Module 4 AI-Native DE")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("seed", help="[B1] sinh dữ liệu giả lập vào data/raw")
    p = sub.add_parser("run", help="[B2] chạy pipeline ETL + quality gate")
    p.add_argument("--no-gate", action="store_true")
    p = sub.add_parser("sql", help="[B1] chạy file .sql (read-only) trên warehouse")
    p.add_argument("file")
    p = sub.add_parser("ask", help="[B3] hỏi SQL Agent bằng tiếng Việt")
    p.add_argument("question")
    p.add_argument("--approval", help="id yêu cầu đã được duyệt (đọc PII)")
    sub.add_parser("approvals", help="[B3-4] liệt kê yêu cầu đang chờ duyệt")
    p = sub.add_parser("show", help="xem chi tiết 1 yêu cầu phê duyệt")
    p.add_argument("id")
    p = sub.add_parser("approve", help="[B3-4] duyệt/từ chối yêu cầu (phải nhập đúng digest)")
    p.add_argument("id")
    p.add_argument("--reviewer", required=True)
    p.add_argument("--digest", required=True)
    p.add_argument("--reject", action="store_true")
    p.add_argument("--note", default="")
    p = sub.add_parser("etl-agent", help="[B3] ETL Development Agent từ spec YAML")
    p.add_argument("spec")
    p = sub.add_parser("profile", help="[B5] profile một file nguồn trong data/raw")
    p.add_argument("table", nargs="?", default="transactions")
    sub.add_parser("dq", help="[B5] chạy quality rules (đã duyệt) trên warehouse hiện tại")
    p = sub.add_parser("suggest-rules", help="[B4-5] Validation Agent đề xuất rule")
    p.add_argument("table", nargs="?", default="transactions")
    sub.add_parser("catalog", help="[B4] Documentation Agent sinh data catalog")
    sub.add_parser("workflow", help="[B4] chạy workflow Human + Agent hằng ngày")
    p = sub.add_parser("publish", help="[B4] publish báo cáo đã được duyệt")
    p.add_argument("id")
    p = sub.add_parser("plan", help="[B4] Agent planner lập kế hoạch (được kiểm tra chính sách)")
    p.add_argument("goal")
    p = sub.add_parser("logs", help="[B6] phân tích & template hoá file log")
    p.add_argument("file")
    p = sub.add_parser("rca", help="[B6] RCA có trích dẫn bằng chứng cho thư mục sự cố")
    p.add_argument("incident_dir")
    sub.add_parser("monitor", help="[B6] đánh giá alert rules trên metrics_history")
    sub.add_parser("perf", help="[B6] so sánh query chậm/nhanh + query plan")
    p = sub.add_parser("postmortem", help="[B6] sinh nháp postmortem")
    p.add_argument("incident_dir")
    p = sub.add_parser("drill", help="[B6/B8] tạo sự cố giả lập: schema_drift | late_settlement | duplicate_resend | amount_format")
    p.add_argument("name")
    p = sub.add_parser("prompts", help="[B7] lint | eval | render <id> k=v ...")
    p.add_argument("action", choices=["lint", "eval", "render", "list"])
    p.add_argument("args", nargs="*")
    a = ap.parse_args(argv)

    if a.cmd == "seed":
        from .data_gen import generate
        _print(generate())
    elif a.cmd == "run":
        from .etl.pipeline import run
        _print(run(quality_gate=not a.no_gate))
    elif a.cmd == "sql":
        from .agents import guard
        sql_text = Path(a.file).read_text(encoding="utf-8")
        try:
            res = guard.run_readonly(PATHS.warehouse, sql_text, max_rows=500)
        except NotImplementedError:
            # Buổi 1-2: check_sql là TODO Buổi 3. Vẫn an toàn vì DB mở read-only + authorizer chặn ghi/PII.
            print("[cảnh báo] guard.check_sql chưa hoàn thành (TODO Buổi 3) -> tạm chạy ở chế độ chỉ đọc, "
                  "không kiểm tra cú pháp.", file=sys.stderr)
            orig = guard.check_sql
            guard.check_sql = lambda s: guard.strip_comments(s).strip().rstrip(";").strip()
            try:
                res = guard.run_readonly(PATHS.warehouse, sql_text, max_rows=500)
            finally:
                guard.check_sql = orig
        _table(res["rows"])
        print(f"\n{len(res['rows'])} dòng, {res['elapsed_ms']} ms")
    elif a.cmd == "ask":
        from .agents.sql_agent import ask
        r = ask(a.question, approval_id=a.approval)
        if r["status"] == "OK":
            print(f"SQL:\n{r['sql']}\n\nGiải thích: {r['explanation']}\nGiả định: {r['assumptions']}\n")
            _table(r["rows"], 15)
            print(f"\nTrace: {json.dumps(r['trace'], ensure_ascii=False)}")
        else:
            _print(r)
    elif a.cmd == "approvals":
        from .agents.governance import ApprovalStore
        _print(ApprovalStore().pending())
    elif a.cmd == "show":
        from .agents.governance import ApprovalStore
        _print(ApprovalStore().get(a.id))
    elif a.cmd == "approve":
        from .agents.governance import ApprovalStore
        _print(ApprovalStore().decide(a.id, a.reviewer, a.digest, not a.reject, a.note))
    elif a.cmd == "etl-agent":
        from .agents.etl_agent import develop
        _print(develop(Path(a.spec)))
    elif a.cmd == "profile":
        from .etl.extract import read_source
        from .quality.profiler import profile_frame
        _print(profile_frame(read_source(PATHS.raw, a.table), a.table))
    elif a.cmd == "dq":
        from .quality.engine import load_rules, run_checks
        r = run_checks(load_rules(PATHS.rules), _warehouse_tables())
        _table([{k: x[k] for k in ("rule_id", "severity", "passed", "failed_rows", "detail")} for x in r["results"]], 50)
        print(f"\nScore {r['score']} | errors {r['errors']} | warnings {r['warnings']}")
    elif a.cmd == "suggest-rules":
        from .agents.validation_agent import suggest_rules
        r = suggest_rules(a.table)
        _table([{"id": x["id"], "check": x["check"], "severity": x["severity"],
                 "dry_run_failed": x["dry_run_failed_rows"], "detail": x["dry_run_detail"]} for x in r["accepted"]])
        print("\nBị loại (không hợp lệ):")
        _print(r["rejected"])
        print(f"\nFile: {r['file']}\nPhê duyệt: python -m finrecon show {r['approval']}")
    elif a.cmd == "catalog":
        from .agents.doc_agent import generate_catalog
        _print(generate_catalog())
    elif a.cmd == "workflow":
        from .agents.orchestrator import daily_workflow
        _print(daily_workflow())
    elif a.cmd == "publish":
        from .agents.orchestrator import publish
        _print(publish(a.id))
    elif a.cmd == "plan":
        from .agents.orchestrator import plan
        _print(plan(a.goal))
    elif a.cmd == "logs":
        from .ops.log_analyzer import summarize
        _print(summarize(Path(a.file)))
    elif a.cmd == "rca":
        from .ops import rca
        inc = Path(a.incident_dir)
        try:
            r = rca.analyze(inc)
            _print({k: r[k] for k in ("incident", "summary", "hypotheses", "unsupported_hypotheses", "immediate_actions")})
        except NotImplementedError:
            # Trước Lab 6.3: tự điều tra với trợ lý AI bằng bằng chứng + prompt chuẩn.
            print("[cảnh báo] rca.analyze chưa hoàn thành (TODO Lab 6.3) -> in BẰNG CHỨNG + PROMPT ops.rca.\n"
                  "Dán phần SYSTEM/USER vào trợ lý AI; chỉ tin giả thuyết trích đúng id bằng chứng (E1, E2...).\n",
                  file=sys.stderr)
            from . import prompt_lib
            ev = rca.build_evidence(inc)
            for m in prompt_lib.load("ops.rca").render(
                    system_context=rca.SYSTEM_CONTEXT, evidence=json.dumps(ev, ensure_ascii=False, indent=1)):
                print(f"===== {m['role'].upper()} =====\n{m['content']}\n")
    elif a.cmd == "monitor":
        from .ops.monitor import evaluate, load_history
        try:
            alerts = evaluate(load_history())
            _print(alerts if alerts else "Không có cảnh báo — mọi chỉ số trong ngưỡng")
        except NotImplementedError:
            # Trước Lab 6.3: in chỉ số lần chạy gần nhất để tự so với ngưỡng.
            print("[cảnh báo] monitor.evaluate chưa hoàn thành (TODO Lab 6.3) -> in chỉ số lần chạy gần nhất; "
                  "tự so với ngưỡng trong ops_config/alert_rules.yaml.\n", file=sys.stderr)
            hist = load_history()
            _print(hist[-1] if hist else "Chưa có lịch sử chạy (output/metrics_history.jsonl)")
    elif a.cmd == "perf":
        from .ops.perf import compare
        _print(compare(PATHS.sql / "perf" / "slow_customer_stats.sql", PATHS.sql / "perf" / "fast_customer_stats.sql"))
    elif a.cmd == "postmortem":
        from .ops.postmortem import draft
        from .ops.rca import analyze
        inc = Path(a.incident_dir)
        print(f"Đã tạo: {draft(inc, analyze(inc)).relative_to(PATHS.root)}")
    elif a.cmd == "drill":
        from .ops.drills import run_drill
        _print(run_drill(a.name))
    elif a.cmd == "prompts":
        from . import prompt_lib
        if a.action == "lint":
            res = prompt_lib.lint_all()
            for name, errs in res.items():
                print(f"{'OK  ' if not errs else 'FAIL'} {name} {'; '.join(errs)}")
            return 0 if all(not e for e in res.values()) else 1
        if a.action == "list":
            for p in sorted(PATHS.prompts.glob("*.yaml")):
                t = prompt_lib.load(p.stem)
                print(f"{t.id:<22} v{t.version:<7} {t.owner:<16} {t.description}")
        elif a.action == "eval":
            from .prompt_eval import run_all
            r = run_all()
            for x in r["results"]:
                print(f"{'PASS' if x['passed'] else 'FAIL'} {x['prompt']}@{x['version']} [{x['case']}] {'; '.join(x['failures'])}")
            print(f"\n{r['passed']}/{r['total']} case đạt ({r['provider']}/{r['model']})")
            return 0 if r["passed"] == r["total"] else 1
        elif a.action == "render":
            from .prompt_eval import _defaults, _resolve
            tpl = prompt_lib.load(a.args[0])
            vals = {k: v for k, v in _defaults().items() if k in tpl.inputs}
            vals.update({k: _resolve(v) for k, v in (x.split("=", 1) for x in a.args[1:])})
            for m in tpl.render(**{k: vals.get(k, f"<{k}>") for k in tpl.inputs}):
                print(f"===== {m['role'].upper()} =====\n{m['content']}\n")
    return 0
