"""Rule engine cho Data Quality, khai báo bằng YAML (Buổi 5).

Vì sao tự viết engine nhỏ thay vì dùng ngay Great Expectations / Soda?
- Để học viên hiểu bản chất: rule = (cột, loại kiểm tra, tham số, mức độ).
- Cú pháp YAML gần giống Soda/dbt tests -> chuyển sang công cụ thật rất dễ.

Mỗi rule:
  - id: tx_amount_positive
    table: stg_transactions
    column: amount_vnd
    check: range            # not_null | unique | accepted_values | range | regex
    params: {min: 1}        # | row_count_between | foreign_key | max_null_pct | freshness_days
    severity: error         # error -> chặn pipeline ; warn -> chỉ cảnh báo
    owner: data-team
    rationale: "Số tiền phải dương"
"""
from __future__ import annotations

import re
from dataclasses import dataclass, asdict
from datetime import date
from pathlib import Path

import pandas as pd
import yaml

ALLOWED_CHECKS = {"not_null", "unique", "accepted_values", "range", "regex",
                  "row_count_between", "foreign_key", "max_null_pct", "freshness_days"}
REQUIRED_KEYS = {"id", "table", "check", "severity"}


class RuleError(ValueError):
    pass


@dataclass
class CheckResult:
    rule_id: str
    table: str
    column: str | None
    check: str
    severity: str
    passed: bool
    failed_rows: int
    detail: str


def load_rules(path: Path) -> list[dict]:
    rules = []
    files = sorted(path.glob("*.yaml")) if path.is_dir() else [path]
    for f in files:
        data = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
        rules += data.get("rules", [])
    for r in rules:
        validate_rule(r)
    return rules


def validate_rule(rule: dict) -> None:
    """Kiểm tra rule hợp lệ — đặc biệt quan trọng với rule do AI đề xuất."""
    missing = REQUIRED_KEYS - set(rule)
    if missing:
        raise RuleError(f"rule {rule.get('id')}: thiếu {sorted(missing)}")
    if rule["check"] not in ALLOWED_CHECKS:
        raise RuleError(f"rule {rule['id']}: check '{rule['check']}' không được hỗ trợ")
    if rule["severity"] not in {"error", "warn"}:
        raise RuleError(f"rule {rule['id']}: severity phải là error|warn")
    if rule["check"] not in {"row_count_between", "freshness_days"} and not rule.get("column"):
        raise RuleError(f"rule {rule['id']}: check {rule['check']} cần column")


def _run_one(rule: dict, tables: dict[str, pd.DataFrame], today: date | None) -> CheckResult:
    # TODO (Buổi 5): cài đặt 9 loại check — prompt P5.2
    raise NotImplementedError("TODO Buổi 5: _run_one")


def run_checks(rules: list[dict], tables: dict[str, pd.DataFrame], today: date | None = None) -> dict:
    try:
        results = [_run_one(r, tables, today) for r in rules]
    except NotImplementedError:
        # starter: _run_one là TODO Buổi 5 -> chưa chấm được, nhưng không chặn pipeline/agent của Buổi 2-4.
        return {"passed": True, "score": None, "total": len(rules), "errors": 0, "warnings": 0, "skipped": True,
                "results": [{"rule_id": r.get("id"), "table": r.get("table"), "column": r.get("column"),
                             "check": r.get("check"), "severity": r.get("severity"), "passed": None,
                             "failed_rows": None, "detail": "chưa dry-run: rule engine là TODO Buổi 5"}
                            for r in rules]}
    errors = [r for r in results if not r.passed and r.severity == "error"]
    warns = [r for r in results if not r.passed and r.severity == "warn"]
    score = round(100 * sum(r.passed for r in results) / len(results), 1) if results else 100.0
    return {"passed": not errors, "score": score, "total": len(results),
            "errors": len(errors), "warnings": len(warns), "results": [asdict(r) for r in results]}
