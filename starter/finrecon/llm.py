"""Client LLM dùng chung cho mọi agent.

Hai chế độ (đặt bằng biến môi trường FINRECON_LLM):
- mock (mặc định): trả lời cố định từ fixtures/mock_llm.yaml -> chạy offline,
  kết quả lặp lại được, dùng cho lớp học và CI. KHÔNG dùng để đánh giá model.
- openai_compat: gọi API dạng OpenAI Chat Completions. Dùng được với
  Ollama (http://localhost:11434/v1), OpenAI, Gemini (OpenAI-compatible endpoint),
  Groq, OpenRouter, vLLM... chỉ cần đổi LLM_BASE_URL, LLM_MODEL, LLM_API_KEY.

Mọi lời gọi được ghi vào output/llm_calls.jsonl (audit trail - Buổi 4).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
import unicodedata
import urllib.error
import urllib.request

import yaml
from dataclasses import dataclass, field

from .config import PATHS


class LLMError(RuntimeError):
    pass


@dataclass
class LLMResponse:
    text: str
    provider: str
    model: str
    latency_ms: int
    usage: dict = field(default_factory=dict)

    def json(self) -> dict:
        return parse_json(self.text)


def parse_json(text: str) -> dict:
    """Lấy JSON từ câu trả lời của model (chấp nhận ```json ... ```)."""
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.S)
    raw = m.group(1) if m else text[text.find("{"): text.rfind("}") + 1]
    try:
        return json.loads(raw)
    except json.JSONDecodeError as e:
        raise LLMError(f"Model không trả JSON hợp lệ: {e}; output={text[:200]!r}") from e


class LLM:
    def __init__(self, provider: str | None = None, model: str | None = None,
                 base_url: str | None = None, api_key: str | None = None, timeout: int = 120):
        self.provider = provider or os.environ.get("FINRECON_LLM", "mock")
        self.model = model or os.environ.get("LLM_MODEL", "mock-1" if self.provider == "mock" else "qwen2.5:7b")
        self.base_url = (base_url or os.environ.get("LLM_BASE_URL", "http://localhost:11434/v1")).rstrip("/")
        self.api_key = api_key or os.environ.get("LLM_API_KEY", "ollama")
        self.timeout = timeout

    # ------------------------------------------------------------------ public
    def chat(self, task: str, messages: list[dict], temperature: float = 0.0,
             max_tokens: int = 1500) -> LLMResponse:
        t0 = time.perf_counter()
        if self.provider == "mock":
            text, usage = self._mock(task, messages), {}
        elif self.provider == "openai_compat":
            text, usage = self._openai_compat(messages, temperature, max_tokens)
        else:
            raise LLMError(f"provider không hỗ trợ: {self.provider}")
        resp = LLMResponse(text, self.provider, self.model, int((time.perf_counter() - t0) * 1000), usage)
        self._audit(task, messages, resp)
        return resp

    # ----------------------------------------------------------------- private
    def _mock(self, task: str, messages: list[dict]) -> str:
        fixtures = yaml.safe_load((PATHS.fixtures / "mock_llm.yaml").read_text(encoding="utf-8"))
        def norm(x: str) -> str:
            return unicodedata.normalize("NFC", x).lower()

        prompt = norm(messages[-1]["content"])
        for case in fixtures.get(task, []):
            if all(norm(k) in prompt for k in case.get("match", [])):
                out = case["response"]
                return out if isinstance(out, str) else json.dumps(out, ensure_ascii=False, indent=2)
        raise LLMError(f"[mock] chưa có câu trả lời mẫu cho task='{task}'. "
                       "Dùng FINRECON_LLM=openai_compat để gọi model thật.")

    def _openai_compat(self, messages, temperature, max_tokens) -> tuple[str, dict]:
        body = json.dumps({"model": self.model, "messages": messages, "temperature": temperature,
                           "max_tokens": max_tokens}).encode()
        req = urllib.request.Request(f"{self.base_url}/chat/completions", data=body, headers={
            "Content-Type": "application/json", "Authorization": f"Bearer {self.api_key}"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                data = json.loads(r.read())
        except urllib.error.URLError as e:
            raise LLMError(f"Không gọi được {self.base_url}: {e}") from e
        return data["choices"][0]["message"]["content"], data.get("usage", {})

    def _audit(self, task, messages, resp: LLMResponse) -> None:
        PATHS.ensure()
        prompt_hash = hashlib.sha256(json.dumps(messages, ensure_ascii=False).encode()).hexdigest()[:16]
        rec = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "task": task, "provider": resp.provider,
               "model": resp.model, "prompt_sha": prompt_hash, "latency_ms": resp.latency_ms,
               "usage": resp.usage, "output_chars": len(resp.text)}
        with (PATHS.output / "llm_calls.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")
