"""Prompt Library cho Data Team (Buổi 7).

Mỗi prompt là một file YAML có phiên bản, chủ sở hữu, input bắt buộc,
định dạng đầu ra và bộ eval case -> prompt được quản lý như code:
review qua Pull Request, chạy eval trong CI, không copy-paste rời rạc.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from .config import PATHS

PLACEHOLDER = re.compile(r"\{\{\s*(\w+)\s*\}\}")
REQUIRED = {"id", "version", "owner", "task", "description", "inputs", "system", "template", "output_format"}
SEMVER = re.compile(r"^\d+\.\d+\.\d+$")


@dataclass
class PromptTemplate:
    id: str
    version: str
    owner: str
    task: str
    description: str
    inputs: list[str]
    system: str
    template: str
    output_format: str
    eval_cases: list[dict]
    path: Path

    def render(self, **values) -> list[dict]:
        missing = [k for k in self.inputs if k not in values]
        if missing:
            raise KeyError(f"prompt {self.id}: thiếu input {missing}")
        body = PLACEHOLDER.sub(lambda m: str(values[m.group(1)]), self.template)
        return [{"role": "system", "content": self.system.strip()},
                {"role": "user", "content": body.strip()}]


def lint(data: dict, path: Path) -> list[str]:
    """Trả về danh sách lỗi; rỗng = hợp lệ."""
    # TODO (Buổi 7): kiểm tra trường bắt buộc, semver, placeholder — prompt P7.1
    raise NotImplementedError("TODO Buổi 7: lint")


def load(prompt_id: str, root: Path | None = None) -> PromptTemplate:
    path = (root or PATHS.prompts) / f"{prompt_id.replace('.', '_')}.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    missing = REQUIRED - set(data)          # kiểm tra tối thiểu; kiểm tra đầy đủ nằm ở lint()
    if missing:
        raise ValueError(f"{path.name}: thiếu trường {sorted(missing)}")
    return PromptTemplate(**{k: data[k] for k in REQUIRED}, eval_cases=data.get("eval_cases", []), path=path)


def lint_all(root: Path | None = None) -> dict[str, list[str]]:
    out = {}
    for p in sorted((root or PATHS.prompts).glob("*.yaml")):
        out[p.name] = lint(yaml.safe_load(p.read_text(encoding="utf-8")) or {}, p)
    return out
