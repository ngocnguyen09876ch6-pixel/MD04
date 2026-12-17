"""Governance cho AI Agent (Buổi 4): audit log, phê duyệt theo digest, chính sách quyền.

Ba nguyên tắc:
1. Least privilege: agent chỉ gọi tool trong allowlist, mặc định read-only.
2. Human-in-the-loop: hành động có rủi ro (ghi, publish, đọc PII) cần người duyệt.
3. Traceability: mọi bước được ghi audit log (ai, lúc nào, tool gì, input hash, kết quả).
"""
from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

from ..config import PATHS


def digest(payload: dict) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class AuditLog:
    def __init__(self, path: Path | None = None):
        self.path = path or PATHS.ensure().output / "audit.jsonl"

    def write(self, actor: str, action: str, **fields) -> None:
        rec = {"ts": _now(), "actor": actor, "action": action, **fields}
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")


class ApprovalStore:
    """Lưu yêu cầu phê duyệt dạng file JSON trong output/approvals/.

    Người duyệt phải gửi lại đúng digest của nội dung đã xem -> nếu agent
    sửa nội dung sau khi duyệt, digest đổi và phê duyệt không còn hiệu lực.
    """

    def __init__(self, folder: Path | None = None):
        self.folder = folder or PATHS.ensure().approvals
        self.folder.mkdir(parents=True, exist_ok=True)

    def request(self, kind: str, payload: dict, requested_by: str, reason: str) -> dict:
        req = {"id": uuid.uuid4().hex[:8], "kind": kind, "status": "PENDING", "requested_by": requested_by,
               "reason": reason, "created_at": _now(), "digest": digest(payload), "payload": payload}
        (self.folder / f"{req['id']}.json").write_text(json.dumps(req, ensure_ascii=False, indent=2), "utf-8")
        AuditLog().write(requested_by, "approval_requested", request_id=req["id"], kind=kind, reason=reason)
        return req

    def get(self, req_id: str) -> dict:
        return json.loads((self.folder / f"{req_id}.json").read_text(encoding="utf-8"))

    def decide(self, req_id: str, reviewer: str, digest_seen: str, approve: bool, note: str = "") -> dict:
        # TODO (Buổi 4): kiểm tra trạng thái, digest, separation of duties — prompt P4.1
        raise NotImplementedError("TODO Buổi 4: ApprovalStore.decide")

    def is_approved(self, req_id: str) -> bool:
        req = self.get(req_id)
        return req["status"] == "APPROVED" and digest(req["payload"]) == req["digest"]

    def pending(self) -> list[dict]:
        out = []
        for p in sorted(self.folder.glob("*.json")):
            r = json.loads(p.read_text(encoding="utf-8"))
            if r["status"] == "PENDING":
                out.append({k: r[k] for k in ("id", "kind", "requested_by", "reason", "digest", "created_at")})
        return out
