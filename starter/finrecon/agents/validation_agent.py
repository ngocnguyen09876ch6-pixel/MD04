"""Data Validation Agent (Buổi 4, dùng lại ở Buổi 5).

profile dữ liệu -> LLM đề xuất rule (YAML) -> kiểm tra rule hợp lệ ->
chạy thử (dry-run) để biết mỗi rule bắt bao nhiêu dòng -> lưu vào
quality_rules/suggested/ ở trạng thái PENDING_REVIEW + yêu cầu phê duyệt.
Agent không tự kích hoạt rule: người quyết định rule nào thành "luật".
"""
from __future__ import annotations

import json
from datetime import date

import yaml

from .. import prompt_lib
from ..config import PATHS
from ..etl.extract import read_source
from ..llm import LLM
from ..quality.engine import RuleError, run_checks, validate_rule
from ..quality.profiler import profile_frame
from .governance import ApprovalStore, AuditLog


def suggest_rules(table: str = "transactions", llm: LLM | None = None) -> dict:
    # TODO (Buổi 4): profile -> LLM -> validate -> dry-run -> PENDING_REVIEW — prompt P4.3
    raise NotImplementedError("TODO Buổi 4: suggest_rules")
