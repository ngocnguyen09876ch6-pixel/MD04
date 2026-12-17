"""AI Log Analysis (Buổi 6) — bước 1: thu gọn log TRƯỚC khi đưa cho LLM.

Không dán 10.000 dòng log vào chatbot. Ta:
1. parse (JSON log của pipeline hoặc text log kiểu Airflow),
2. "template hoá" bằng cách che phần biến (số, id, đường dẫn) -> gom nhóm,
   giống ý tưởng của Drain / LogPrompt,
3. lấy timeline quanh lỗi đầu tiên,
rồi mới đưa bản tóm tắt nhỏ gọn cho LLM giải thích.
"""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

MASKS = [
    (re.compile(r"\b\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:[.,]\d+)?(?:Z|[+-]\d{2}:?\d{2})?"), "<TS>"),
    (re.compile(r"\b[0-9a-f]{6,}\b"), "<HEX>"),
    (re.compile(r"\b(TX|BR|M|C)\d{3,}\b"), r"<\1_ID>"),
    (re.compile(r"[A-Za-z]:\\[^\s'\"]+|/[\w./-]+"), "<PATH>"),
    (re.compile(r"\b\d+(\.\d+)?\b"), "<NUM>"),
]
TEXT_LINE = re.compile(r"^\[?(?P<ts>\d{4}-\d{2}-\d{2}[T ][\d:.,]+[^\]\s]*)\]?\s*\{?[^}]*\}?\s*(?P<level>INFO|WARNING|WARN|ERROR|CRITICAL|DEBUG)\s*-?\s*(?P<msg>.*)$")


def template(msg: str) -> str:
    # TODO (Buổi 6): che phần biến bằng MASKS — prompt P6.1
    raise NotImplementedError("TODO Buổi 6: template")


def parse(path: Path) -> list[dict]:
    events = []
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        if line.lstrip().startswith("{"):
            r = json.loads(line)
            msg = f"{r.get('step', '')}.{r.get('event', '')}: {r.get('msg', '')}"
            events.append({"line": i, "ts": r.get("ts"), "level": r.get("level", "INFO"), "msg": msg,
                           "run_id": r.get("run_id")})
        else:
            m = TEXT_LINE.match(line)
            if m:
                lvl = m["level"].replace("WARNING", "WARN").replace("CRITICAL", "ERROR")
                events.append({"line": i, "ts": m["ts"], "level": lvl, "msg": m["msg"], "run_id": None})
            elif events:  # dòng tiếp theo của traceback
                events[-1]["msg"] += "\n" + line
    return events


def summarize(path: Path, context_lines: int = 5) -> dict:
    # TODO (Buổi 6): đếm theo level/template, lỗi đầu tiên, timeline — prompt P6.1
    raise NotImplementedError("TODO Buổi 6: summarize")
