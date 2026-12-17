"""AI hỗ trợ Incident Report & Postmortem (Buổi 6).

Khung blameless postmortem (theo Google SRE): tóm tắt, ảnh hưởng, timeline,
nguyên nhân gốc, điều gì tốt/chưa tốt, action items có owner + deadline.
Phần số liệu & timeline lấy từ dữ liệu sự cố; LLM chỉ viết phần diễn giải và
đề xuất action items -> người phụ trách sự cố duyệt lại.
"""
from __future__ import annotations

import json
from pathlib import Path

from .. import prompt_lib
from ..config import PATHS
from ..llm import LLM


def draft(incident_dir: Path, rca_result: dict, llm: LLM | None = None) -> Path:
    llm = llm or LLM()
    meta = json.loads((incident_dir / "incident.json").read_text(encoding="utf-8"))
    tpl = prompt_lib.load("ops.postmortem")
    resp = llm.chat("ops_postmortem", tpl.render(
        incident=json.dumps(meta, ensure_ascii=False, indent=1),
        rca=json.dumps({k: rca_result.get(k) for k in ("summary", "hypotheses", "immediate_actions")},
                       ensure_ascii=False, indent=1)))
    body = resp.json()
    lines = [f"# Postmortem {meta['id']}: {meta['title']}", "",
             f"*Trạng thái: DRAFT (AI hỗ trợ: {resp.provider}/{resp.model}) — người phụ trách: {meta['owner']}*", "",
             "## Tóm tắt", body.get("summary", ""), "",
             "## Ảnh hưởng", f"- Mức độ: **{meta['severity']}**", f"- Thời gian ảnh hưởng: {meta['impact_window']}",
             f"- Ảnh hưởng nghiệp vụ: {meta['business_impact']}", "",
             "## Timeline (UTC+7)", "| Thời điểm | Sự kiện |", "|---|---|"]
    lines += [f"| {t['time']} | {t['event']} |" for t in meta["timeline"]]
    lines += ["", "## Nguyên nhân gốc", body.get("root_cause", ""), "",
              "## Điều gì diễn ra tốt", *[f"- {x}" for x in body.get("went_well", [])], "",
              "## Điều gì cần cải thiện", *[f"- {x}" for x in body.get("to_improve", [])], "",
              "## Action items", "| # | Hành động | Loại | Owner | Hạn |", "|---|---|---|---|---|"]
    lines += [f"| {i} | {a['action']} | {a['type']} | {a.get('owner', 'TBD')} | {a.get('due', 'TBD')} |"
              for i, a in enumerate(body.get("action_items", []), 1)]
    lines += ["", "> Blameless: tập trung vào hệ thống và quy trình, không quy lỗi cá nhân."]
    target = PATHS.ensure().output / f"postmortem_{meta['id']}.md"
    target.write_text("\n".join(lines), encoding="utf-8")
    return target
