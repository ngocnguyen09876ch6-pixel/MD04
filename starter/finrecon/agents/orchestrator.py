"""Agent phối hợp nhiều tác vụ + workflow Human + Agent cho Data Team (Buổi 4).

Hai kiểu điều phối được so sánh trong bài giảng:
1. daily_workflow(): WORKFLOW — đồ thị bước cố định do kỹ sư thiết kế, LLM chỉ làm
   việc bên trong từng bước. Dễ kiểm soát, dễ audit -> khuyến nghị cho production.
2. plan(): AGENT PLANNER — LLM tự chọn bước từ allowlist. Linh hoạt hơn nhưng phải
   kiểm tra TOÀN BỘ kế hoạch (tool hợp lệ, số bước, tham số) trước khi chạy.
"""
from __future__ import annotations

import json

from .. import prompt_lib
from ..config import PATHS
from ..etl import pipeline
from ..llm import LLM
from . import doc_agent, validation_agent
from .governance import ApprovalStore, AuditLog

ALLOWED_STEPS = {
    "run_pipeline": "Chạy ETL + quality gate, cập nhật warehouse",
    "suggest_rules": "Validation agent đề xuất rule chất lượng mới",
    "document": "Documentation agent cập nhật data catalog",
    "triage_incident": "Phân tích log/metrics khi pipeline lỗi",
    "publish_report": "Gửi báo cáo đối soát cho bộ phận Tài chính (cần phê duyệt)",
}
MAX_STEPS = 5


def _report(metrics: dict) -> str:
    r = metrics.get("reconciliation", {})
    return "\n".join([
        f"# Báo cáo đối soát — run {metrics['run_id']}", "",
        f"- Trạng thái pipeline: **{metrics['status']}**, DQ score: {metrics.get('dq_score')}",
        f"- MATCHED: {r.get('MATCHED', 0):,} | AMOUNT_MISMATCH: {r.get('AMOUNT_MISMATCH', 0)} | "
        f"MISSING_IN_BANK: {r.get('MISSING_IN_BANK', 0)} | ORPHAN_IN_BANK: {r.get('ORPHAN_IN_BANK', 0)}",
        f"- Giao dịch bị cách ly (quarantine): {sum(metrics.get('quarantine', {}).values())}", "",
        "Đề nghị bộ phận Tài chính tra soát các giao dịch lệch theo bảng mart_reconciliation."])


def daily_workflow(llm: LLM | None = None) -> dict:
    llm = llm or LLM()
    audit, state = AuditLog(), {"steps": [], "status": "RUNNING"}

    def record(step, **info):
        state["steps"].append({"step": step, **info})
        audit.write("orchestrator", "step_done", step=step, **info)

    try:
        metrics = pipeline.run(echo=False)
        record("run_pipeline", status=metrics["status"], dq_score=metrics["dq_score"])
    except Exception as e:  # noqa: BLE001
        from ..ops import rca
        triage = rca.analyze_logs_only(PATHS.logs / "pipeline.log", llm=llm)
        record("triage_incident", error=f"{type(e).__name__}: {e}", top_hypothesis=triage.get("top"))
        state["status"] = "NEEDS_HUMAN"
        return state

    sug = validation_agent.suggest_rules("transactions", llm=llm)
    record("suggest_rules", accepted=len(sug["accepted"]), approval=sug["approval"])
    doc = doc_agent.generate_catalog(llm=llm)
    record("document", file=doc["file"], warnings=len(doc["warnings"]))

    req = ApprovalStore().request("publish_report", {"report": _report(metrics)}, "orchestrator",
                                  "Báo cáo gửi ra ngoài data team")
    record("publish_report", status="WAITING_APPROVAL", approval=req["id"])
    state.update(status="WAITING_APPROVAL", approval=req["id"], digest=req["digest"])
    return state


def publish(approval_id: str) -> dict:
    store = ApprovalStore()
    if not store.is_approved(approval_id):
        raise PermissionError("báo cáo chưa được phê duyệt (hoặc nội dung đã thay đổi)")
    req = store.get(approval_id)
    out = PATHS.ensure().output / "reports"
    out.mkdir(exist_ok=True)
    target = out / f"reconciliation_report_{approval_id}.md"
    target.write_text(req["payload"]["report"], encoding="utf-8")
    AuditLog().write("orchestrator", "report_published", approval=approval_id, reviewer=req["reviewer"])
    return {"published": str(target.relative_to(PATHS.root).as_posix())}


def plan(goal: str, llm: LLM | None = None) -> dict:
    """LLM lập kế hoạch; kế hoạch bị từ chối nếu có bất kỳ bước nào vi phạm chính sách."""
    # TODO (Buổi 4): kiểm tra TOÀN BỘ kế hoạch trước khi chạy — prompt P4.2
    raise NotImplementedError("TODO Buổi 4: plan")
