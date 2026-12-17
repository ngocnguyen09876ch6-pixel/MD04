"""Structured logging (JSON lines) — đầu vào cho AI Log Analysis ở Buổi 6."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path


class JsonLogger:
    def __init__(self, path: Path, run_id: str, echo: bool = True):
        self.path, self.run_id, self.echo = path, run_id, echo
        path.parent.mkdir(parents=True, exist_ok=True)

    def log(self, level: str, step: str, event: str, msg: str = "", **fields) -> None:
        rec = {"ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
               "level": level, "run_id": self.run_id, "step": step, "event": event, "msg": msg, **fields}
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")
        if self.echo:
            print(f"[{level:<5}] {step:<12} {event:<22} {msg}", file=sys.stderr)

    def info(self, step, event, msg="", **kw):
        self.log("INFO", step, event, msg, **kw)

    def warn(self, step, event, msg="", **kw):
        self.log("WARN", step, event, msg, **kw)

    def error(self, step, event, msg="", **kw):
        self.log("ERROR", step, event, msg, **kw)
