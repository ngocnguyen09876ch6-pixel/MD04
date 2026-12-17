"""SQL Agent cho Data Analysis (Buổi 3).

Vòng lặp có giới hạn (bounded loop), lấy cảm hứng từ ReAct và DIN-SQL self-correction:
  câu hỏi + schema + business rules  ->  LLM sinh SQL (JSON)
  -> guard + chạy read-only  -> lỗi? gửi lỗi lại cho LLM sửa (tối đa max_steps)
  -> đọc cột PII? dừng, tạo yêu cầu phê duyệt (human-in-the-loop)
"""
from __future__ import annotations

import json
import sqlite3

from .. import prompt_lib
from ..config import PATHS
from ..llm import LLM, LLMError
from .governance import ApprovalStore, AuditLog
from .guard import GuardError, SensitiveDataError, run_readonly
from .tools import BUSINESS_RULES, describe_schema


def ask(question: str, llm: LLM | None = None, max_steps: int = 3, approval_id: str | None = None) -> dict:
    # TODO (Buổi 3): vòng lặp sinh SQL -> guard -> chạy -> sửa lỗi; PII -> phê duyệt — prompt P3.2
    raise NotImplementedError("TODO Buổi 3: ask")
