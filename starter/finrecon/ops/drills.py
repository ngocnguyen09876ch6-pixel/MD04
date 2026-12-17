"""Incident drills (Buổi 6, 8): tạo sự cố THẬT trên bản sao dữ liệu để luyện debug.

Mỗi drill: copy data/raw -> data/drills/<name>/raw, "phá" một chỗ, chạy pipeline,
gom log + metrics + mô tả thay đổi vào incidents/<name>/ để phân tích bằng AI.
"""
from __future__ import annotations

import csv
import json
import shutil
from pathlib import Path

from ..config import PATHS
from ..etl import pipeline

DRILLS = {
    "schema_drift": "Ngân hàng đổi tên cột settled_amount_vnd -> settle_amount trong file settlement",
    "late_settlement": "File settlement của 2 ngày cuối (13-14/11) chưa về",
    "duplicate_resend": "Ngân hàng gửi lại 40 dòng settlement với bank_ref mới (trùng txn_id)",
    "amount_format": "Gateway xuất amount dạng '1,250,000' cho kênh CARD sau khi nâng cấp",
}


def _rw(path: Path, fn) -> None:
    with path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    fields, rows = fn(list(rows[0].keys()), rows)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def _mutate(name: str, raw: Path) -> None:
    st, tx = raw / "settlements.csv", raw / "transactions.csv"
    if name == "schema_drift":
        _rw(st, lambda f, r: ([("settle_amount" if c == "settled_amount_vnd" else c) for c in f],
                              [{("settle_amount" if k == "settled_amount_vnd" else k): v for k, v in x.items()} for x in r]))
    elif name == "late_settlement":
        _rw(st, lambda f, r: (f, [x for x in r if x["settle_date"] < "2026-11-14"]))
    elif name == "duplicate_resend":
        _rw(st, lambda f, r: (f, r + [{**x, "bank_ref": "RS" + x["bank_ref"][2:]} for x in r[:40]]))
    elif name == "amount_format":
        _rw(tx, lambda f, r: (f, [{**x, "amount_vnd": f"{int(x['amount_vnd']):,}"}
                                  if x["channel"] == "CARD" and x["amount_vnd"].isdigit() else x for x in r]))
    else:
        raise KeyError(f"drill không tồn tại: {name}. Có: {', '.join(DRILLS)}")


def run_drill(name: str) -> dict:
    if name not in DRILLS:
        raise KeyError(f"drill không tồn tại: {name}. Có: {', '.join(DRILLS)}")
    work = PATHS.root / "data" / "drills" / name
    shutil.rmtree(work, ignore_errors=True)
    shutil.copytree(PATHS.raw, work / "raw")
    _mutate(name, work / "raw")
    inc = PATHS.root / "incidents" / name
    shutil.rmtree(inc, ignore_errors=True)
    inc.mkdir(parents=True)
    log_path = PATHS.ensure().logs / "pipeline.log"
    start = log_path.stat().st_size if log_path.exists() else 0
    status, error = "SUCCESS", None
    try:
        pipeline.run(raw_dir=work / "raw", db_path=work / "warehouse.db", echo=False)
    except Exception as e:  # noqa: BLE001 - drill mong đợi lỗi
        status, error = "FAILED", f"{type(e).__name__}: {e}"
    with log_path.open(encoding="utf-8") as f:
        f.seek(start)
        (inc / "pipeline.log").write_text(f.read(), encoding="utf-8")
    hist = PATHS.output / "metrics_history.jsonl"
    shutil.copyfile(hist, inc / "metrics_history.jsonl")
    if (PATHS.output / "dq_report.json").exists():
        shutil.copyfile(PATHS.output / "dq_report.json", inc / "dq_report.json")
    (inc / "recent_changes.md").write_text(
        "# Thay đổi gần đây (change log)\n\n- 2026-11-14: nâng cấp thư viện pandas trong image pipeline\n"
        "- 2026-11-14: thêm dashboard doanh thu theo kênh\n- 2026-11-15 05:30: đối tác ngân hàng thông báo "
        "'chuẩn hoá định dạng file đối soát v2' (email chưa được đọc)\n", encoding="utf-8")
    meta = {"id": f"INC-20261115-{name.upper().replace('_', '-')}", "title": DRILLS[name], "owner": "data-oncall",
            "severity": "SEV2" if status == "FAILED" else "SEV3", "status": status, "error": error,
            "impact_window": "06:00 - 09:10 (UTC+7) ngày 15/11/2026",
            "business_impact": "Báo cáo đối soát gửi bộ phận Tài chính bị trễ; dashboard hiển thị số liệu ngày 14/11",
            "timeline": [{"time": "05:30", "event": "Ngân hàng gửi email 'chuẩn hoá định dạng file đối soát v2'"},
                         {"time": "06:00", "event": f"DAG finrecon_daily_reconciliation chạy, kết quả: {status}"},
                         {"time": "06:12", "event": "Alert gửi tới kênh #data-oncall"},
                         {"time": "06:40", "event": "Người trực bắt đầu điều tra với log + AI RCA"},
                         {"time": "08:30", "event": "Xác định nguyên nhân, thống nhất cách xử lý với ngân hàng"},
                         {"time": "09:10", "event": "Chạy lại pipeline thành công, báo cáo được gửi"}]}
    (inc / "incident.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"drill": name, "description": DRILLS[name], "pipeline_status": status, "error": error,
            "incident_dir": str(inc.relative_to(PATHS.root).as_posix())}


def drill_summary() -> str:
    return json.dumps(DRILLS, ensure_ascii=False, indent=2)
