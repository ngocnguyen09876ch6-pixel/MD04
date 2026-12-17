"""Monitoring & Alerting (Buổi 6).

Đọc metrics_history.jsonl (mỗi lần chạy pipeline ghi 1 dòng) và đánh giá các
alert rule khai báo trong ops_config/alert_rules.yaml. Có 2 loại:
- threshold: so sánh giá trị với ngưỡng cố định (vd dq_score < 95).
- zscore: phát hiện bất thường so với N lần chạy trước (vd khối lượng giao dịch tụt).
AI dùng để: đề xuất ngưỡng ban đầu từ lịch sử, viết nội dung cảnh báo dễ hiểu,
gợi ý runbook — KHÔNG thay thế rule xác định.
"""
from __future__ import annotations

import json
import statistics
from pathlib import Path

import yaml

from ..config import PATHS


def _get(m: dict, path: str):
    cur = m
    for part in path.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur


def load_history(path: Path | None = None) -> list[dict]:
    p = path or PATHS.output / "metrics_history.jsonl"
    if not p.exists():
        return []
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


def evaluate(history: list[dict], rules_path: Path | None = None) -> list[dict]:
    # TODO (Buổi 6): threshold, equals, zscore — prompt P6.3
    raise NotImplementedError("TODO Buổi 6: evaluate")
