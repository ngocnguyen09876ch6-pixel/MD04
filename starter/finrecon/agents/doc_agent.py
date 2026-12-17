"""Documentation Agent (Buổi 4, dùng lại Buổi 8).

Tách rõ "sự thật" và "diễn giải":
- Sự thật (schema, số dòng, % null, lineage, rule đang áp dụng) do code tính -> luôn đúng.
- Diễn giải (mô tả bảng/cột) do LLM viết -> gắn nhãn AI-DRAFT, cần người review.
Mô tả cho cột không tồn tại (hallucination) sẽ bị loại và ghi cảnh báo.
"""
from __future__ import annotations

import json
import sqlite3

from .. import prompt_lib
from ..config import PATHS, SENSITIVE_COLUMNS
from ..llm import LLM
from ..quality.engine import load_rules
from .governance import AuditLog
from .tools import describe_schema

LINEAGE = {
    "stg_transactions": "raw/transactions.csv -> clean_transactions() (validate, dedup, UTC, business_date)",
    "quarantine_transactions": "raw/transactions.csv -> các dòng bị loại kèm reason",
    "stg_settlements": "raw/settlements.csv -> clean_settlements()",
    "mart_reconciliation": "stg_transactions (SUCCESS) FULL OUTER JOIN stg_settlements ON txn_id",
    "mart_daily_merchant_revenue": "stg_transactions + dim_merchants -> group by business_date, merchant_id",
    "dim_merchants": "raw/merchants.csv", "dim_customers": "raw/customers.csv",
}


def _facts() -> dict:
    con = sqlite3.connect(f"file:{PATHS.warehouse}?mode=ro", uri=True)
    try:
        facts = {}
        for (t,) in con.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"):
            n = con.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
            cols = {}
            for _, c, typ, *_ in con.execute(f'PRAGMA table_info("{t}")'):
                nulls = con.execute(f'SELECT COUNT(*) FROM "{t}" WHERE "{c}" IS NULL OR "{c}" = \'\'').fetchone()[0]
                cols[c] = {"type": typ or "TEXT", "null_pct": round(100 * nulls / n, 2) if n else 0,
                           "pii": f"{t}.{c}" in SENSITIVE_COLUMNS}
            facts[t] = {"rows": n, "columns": cols}
        return facts
    finally:
        con.close()


def generate_catalog(llm: LLM | None = None) -> dict:
    llm = llm or LLM()
    facts = _facts()
    tpl = prompt_lib.load("doc.data_catalog")
    resp = llm.chat("doc_catalog", tpl.render(schema=describe_schema(),
                                              lineage=json.dumps(LINEAGE, ensure_ascii=False, indent=1)))
    desc = resp.json()
    warnings = []
    rules = load_rules(PATHS.rules)
    md = ["# Data Catalog — FinRecon warehouse", "",
          f"> Sinh tự động. Số liệu (rows, null %, lineage, rule) do code tính. Mô tả có nhãn **AI-DRAFT** "
          f"({resp.provider}/{resp.model}) — cần data owner review trước khi công bố.", ""]
    for t, info in facts.items():
        d = desc.get(t, {})
        md += [f"## `{t}`", "", f"- **Mô tả (AI-DRAFT):** {d.get('description', '_chưa có_')}",
               f"- **Số dòng:** {info['rows']:,}", f"- **Lineage:** {LINEAGE.get(t, '_chưa khai báo_')}"]
        tr = [r["id"] for r in rules if r["table"] == t]
        md += [f"- **Rule chất lượng đang áp dụng:** {', '.join(tr) if tr else 'chưa có'}", "",
               "| Cột | Kiểu | Null % | PII | Mô tả (AI-DRAFT) |", "|---|---|---|---|---|"]
        for c, ci in info["columns"].items():
            md.append(f"| `{c}` | {ci['type']} | {ci['null_pct']} | {'có' if ci['pii'] else ''} | "
                      f"{d.get('columns', {}).get(c, '')} |")
        for c in d.get("columns", {}):
            if c not in info["columns"]:
                warnings.append(f"{t}.{c}: AI mô tả cột không tồn tại -> đã loại")
        md.append("")
    md += ["## Checklist review", "", "- [ ] Mô tả đúng nghiệp vụ", "- [ ] Owner & SLA đã điền",
           "- [ ] Cột PII được đánh dấu đúng", ""]
    if warnings:
        md += ["## Cảnh báo", ""] + [f"- {w}" for w in warnings]
    target = PATHS.ensure().output / "data_catalog.md"
    target.write_text("\n".join(md), encoding="utf-8")
    AuditLog().write("doc_agent", "catalog_generated", tables=len(facts), warnings=len(warnings))
    return {"file": str(target.relative_to(PATHS.root).as_posix()), "tables": len(facts), "warnings": warnings}
