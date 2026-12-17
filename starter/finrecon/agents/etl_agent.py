"""ETL Development Agent (Buổi 3).

Input: một spec YAML do người viết (mô tả nghiệp vụ + ví dụ input/output).
Agent: sinh hàm pandas -> kiểm tra an toàn tĩnh (AST) -> chạy test sinh từ
ví dụ của NGƯỜI viết spec (oracle không do AI tự nghĩ ra) -> tự sửa nếu test fail
-> tạo yêu cầu phê duyệt để merge vào codebase. Agent KHÔNG tự merge.
"""
from __future__ import annotations

import ast
import json
from pathlib import Path

import pandas as pd
import yaml

from .. import prompt_lib
from ..config import PATHS
from ..llm import LLM
from .governance import ApprovalStore, AuditLog

ALLOWED_IMPORTS = {"pandas", "numpy"}
BANNED_CALLS = {"open", "exec", "eval", "compile", "__import__", "input", "globals", "locals"}
BANNED_NAMES = {"os", "sys", "subprocess", "shutil", "socket", "requests", "pathlib"}


def extract_code(text: str) -> str:
    if "```" in text:
        block = text.split("```python")[-1] if "```python" in text else text.split("```")[1]
        return block.split("```")[0].strip()
    return text.strip()


def static_check(code: str, func_name: str) -> list[str]:
    """Kiểm tra an toàn + đúng interface trước khi chạy bất kỳ dòng code nào."""
    # TODO (Buổi 3): duyệt AST: import, hàm cấm, đúng tên hàm — prompt P3.3
    raise NotImplementedError("TODO Buổi 3: static_check")


def run_examples(code: str, spec: dict) -> list[str]:
    """Chạy hàm sinh ra trên các ví dụ trong spec, so với kết quả mong đợi."""
    ns: dict = {}
    exec(compile(code, "<generated>", "exec"), ns)  # chỉ chạy SAU static_check, trong namespace riêng
    fn = ns[spec["function"]]
    failures = []
    for ex in spec["examples"]:
        args = {k: pd.DataFrame(v) for k, v in ex["input"].items()}
        got = fn(**args).reset_index(drop=True)
        exp = pd.DataFrame(ex["expected"])
        try:
            pd.testing.assert_frame_equal(got[exp.columns].reset_index(drop=True), exp,
                                          check_dtype=False, check_exact=False, rtol=1e-4)
        except (AssertionError, KeyError) as e:
            failures.append(f"{ex['name']}: {str(e).splitlines()[0][:200]}")
    return failures


def develop(spec_path: Path, llm: LLM | None = None, max_attempts: int = 3) -> dict:
    llm = llm or LLM()
    spec = yaml.safe_load(spec_path.read_text(encoding="utf-8"))
    tpl = prompt_lib.load("etl.generate")
    messages = tpl.render(spec=yaml.safe_dump(spec, allow_unicode=True, sort_keys=False),
                          function=spec["function"],
                          conventions="Tiền là int VND; không dùng float cho tiền; không đọc/ghi file; "
                                      "hàm thuần nhận DataFrame trả DataFrame; chỉ import pandas/numpy.")
    history = []
    for attempt in range(1, max_attempts + 1):
        code = extract_code(llm.chat("etl_generate", messages).text)
        problems = static_check(code, spec["function"])
        if not problems:
            problems = run_examples(code, spec)
        history.append({"attempt": attempt, "problems": problems})
        AuditLog().write("etl_agent", "attempt", spec=spec["name"], attempt=attempt, problems=problems)
        if not problems:
            out_dir = PATHS.ensure().output / "generated"
            out_dir.mkdir(exist_ok=True)
            target = out_dir / f"{spec['function']}.py"
            target.write_text(f'"""AI-generated from {spec_path.name} — PENDING REVIEW."""\n{code}\n', "utf-8")
            req = ApprovalStore().request("merge_code", {"file": target.name, "code": code, "spec": spec["name"]},
                                          "etl_agent", "Code mới cần review trước khi merge vào finrecon/etl")
            return {"status": "PENDING_REVIEW", "file": str(target.relative_to(PATHS.root).as_posix()),
                    "approval": req["id"], "digest": req["digest"], "attempts": history}
        messages += [{"role": "assistant", "content": f"```python\n{code}\n```"},
                     {"role": "user", "content": "Code chưa đạt:\n- " + "\n- ".join(problems) +
                      "\nSửa lại, chỉ trả về code Python hoàn chỉnh."}]
    return {"status": "FAILED", "attempts": history, "message": "hết số lần thử — cần kỹ sư xử lý"}


def summary(result: dict) -> str:
    return json.dumps(result, ensure_ascii=False, indent=2)
