"""Chạy eval cho Prompt Library (Buổi 7-8) — "unit test cho prompt".

Mỗi eval case khai báo vars + expect. Các loại kỳ vọng hỗ trợ:
  json_keys     : output là JSON và có đủ các khoá
  contains      : output chứa các chuỗi (không phân biệt hoa thường)
  sql_runs      : khoá "sql" trong JSON chạy được qua SQL guard
  sql_runs_key  : giống sql_runs nhưng chỉ định khoá khác (vd fixed_sql)
  sql_equals    : kết quả SQL của model == kết quả SQL tham chiếu (so kết quả, không so chữ)
Giá trị var bắt đầu bằng "@" được đọc từ file trong project.
"""
from __future__ import annotations

import json

from . import prompt_lib
from .agents.guard import run_readonly
from .config import PATHS
from .llm import LLM, LLMError, parse_json


def _defaults() -> dict:
    from .agents.doc_agent import LINEAGE
    from .agents.orchestrator import ALLOWED_STEPS
    from .agents.tools import BUSINESS_RULES, describe_schema
    from .etl.extract import read_source
    from .quality.profiler import profile_frame
    return {"schema": describe_schema(), "business_rules": BUSINESS_RULES,
            "lineage": json.dumps(LINEAGE, ensure_ascii=False), "tools": json.dumps(ALLOWED_STEPS, ensure_ascii=False),
            "profile": json.dumps(profile_frame(read_source(PATHS.raw, "transactions"), "transactions"), ensure_ascii=False),
            "business_context": "Cổng thanh toán BKPay, tiền VND nguyên dương", "dialect": "SQLite",
            "audience": "Data Engineer", "max_steps": 5}


def _resolve(v):
    if isinstance(v, str) and v.startswith("@"):
        return (PATHS.root / v[1:]).read_text(encoding="utf-8")
    return v


def _rows(sql: str) -> list[tuple]:
    res = run_readonly(PATHS.warehouse, sql, max_rows=5000)
    return sorted(tuple(r.values()) for r in res["rows"])


def run_case(tpl: prompt_lib.PromptTemplate, case: dict, llm: LLM, defaults: dict) -> dict:
    # TODO (Buổi 7): json_keys, contains, sql_runs, sql_equals — prompt P7.2
    raise NotImplementedError("TODO Buổi 7: run_case")


def run_all(llm: LLM | None = None) -> dict:
    llm = llm or LLM()
    defaults = _defaults()
    results = []
    for p in sorted(PATHS.prompts.glob("*.yaml")):
        tpl = prompt_lib.load(p.stem)
        for case in tpl.eval_cases:
            try:
                results.append(run_case(tpl, case, llm, defaults))
            except LLMError as e:
                results.append({"prompt": tpl.id, "version": tpl.version, "case": case["name"],
                                "passed": False, "failures": [str(e)[:160]]})
    passed = sum(r["passed"] for r in results)
    report = {"provider": llm.provider, "model": llm.model, "passed": passed, "total": len(results), "results": results}
    (PATHS.ensure().output / "prompt_eval.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), "utf-8")
    return report
