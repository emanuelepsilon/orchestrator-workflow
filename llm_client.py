from __future__ import annotations

import json
import os
import socket
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from reliability import ModelCall, estimate_tokens


class LLMError(RuntimeError):
    pass


@dataclass(frozen=True)
class LLMConfig:
    provider: str
    model: str
    temperature: float = 0.2
    timeout_seconds: int = 120
    base_url: str = ""


def load_dotenv(path: Path) -> None:
    if not path.exists():
        return

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def detect_provider() -> str:
    configured = os.getenv("ORCHESTRATOR_PROVIDER", "").strip().lower()
    if configured:
        return configured
    if os.getenv("GEMINI_API_KEY"):
        return "gemini"
    if os.getenv("OPENAI_API_KEY") or os.getenv("OPENAI_COMPATIBLE_API_KEY"):
        return "openai"
    if os.getenv("OLLAMA_MODEL") or os.getenv("OLLAMA_BASE_URL"):
        return "ollama"
    return "template"


def default_model(provider: str) -> str:
    provider = provider.lower()
    if provider == "gemini":
        return os.getenv("GEMINI_MODEL", "gemini-3.5-flash")
    if provider == "openai":
        return os.getenv("OPENAI_MODEL", os.getenv("OPENAI_COMPATIBLE_MODEL", "gpt-4.1-mini"))
    if provider == "ollama":
        return os.getenv("OLLAMA_MODEL", "qwen2.5:7b")
    return "template"


def make_config(provider: str = "auto", model: str = "", temperature: float = 0.2) -> LLMConfig:
    selected_provider = detect_provider() if provider == "auto" else provider.lower()
    selected_model = model or default_model(selected_provider)
    base_url = ""
    if selected_provider == "ollama":
        base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    elif selected_provider == "openai":
        base_url = os.getenv("OPENAI_BASE_URL", os.getenv("OPENAI_COMPATIBLE_BASE_URL", "https://api.openai.com/v1"))

    return LLMConfig(
        provider=selected_provider,
        model=selected_model,
        temperature=temperature,
        base_url=base_url.rstrip("/"),
        timeout_seconds=int(os.getenv("ORCHESTRATOR_TIMEOUT_SECONDS", "240")),
    )


def post_json(url: str, headers: dict[str, str], payload: dict[str, Any], timeout: int) -> dict[str, Any]:
    data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read().decode("utf-8")
            return json.loads(body)
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        raise LLMError(f"HTTP {error.code} from model provider: {detail}") from error
    except (TimeoutError, socket.timeout) as error:
        raise LLMError(f"Timed out waiting for model provider after {timeout} seconds.") from error
    except urllib.error.URLError as error:
        raise LLMError(f"Could not reach model provider: {error}") from error
    except json.JSONDecodeError as error:
        raise LLMError("Model provider returned invalid JSON.") from error


class LLMClient:
    def __init__(self, config: LLMConfig) -> None:
        self.config = config

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        return self.generate_with_metrics(system_prompt, user_prompt).text

    def generate_with_metrics(self, system_prompt: str, user_prompt: str) -> ModelCall:
        started = time.perf_counter()
        text = self._generate_text(system_prompt, user_prompt)
        latency_ms = (time.perf_counter() - started) * 1000
        input_tokens = estimate_tokens(system_prompt + "\n" + user_prompt)
        output_tokens = estimate_tokens(text)
        return ModelCall(
            text=text,
            latency_ms=latency_ms,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            estimated_cost_usd=self._estimate_cost(input_tokens, output_tokens),
        )

    def _generate_text(self, system_prompt: str, user_prompt: str) -> str:
        provider = self.config.provider
        if provider == "template":
            return self._template_response(system_prompt, user_prompt)
        if provider == "gemini":
            return self._gemini(system_prompt, user_prompt)
        if provider == "ollama":
            return self._ollama(system_prompt, user_prompt)
        if provider == "openai":
            return self._openai_compatible(system_prompt, user_prompt)
        raise LLMError(f"Unknown provider: {provider}")

    def _estimate_cost(self, input_tokens: int, output_tokens: int) -> float | None:
        if self.config.provider == "template":
            return 0.0
        input_rate = os.getenv("ORCHESTRATOR_INPUT_COST_PER_MILLION", "").strip()
        output_rate = os.getenv("ORCHESTRATOR_OUTPUT_COST_PER_MILLION", "").strip()
        if not input_rate or not output_rate:
            return None
        return (input_tokens * float(input_rate) + output_tokens * float(output_rate)) / 1_000_000

    def _template_response(self, system_prompt: str, user_prompt: str) -> str:
        return (
            "Template provider active. No external model was called.\n\n"
            "Use this mode for dry runs, CLI testing, and portfolio demos without API keys.\n\n"
            "System role summary:\n"
            f"{system_prompt[:700].strip()}\n\n"
            "Task summary:\n"
            f"{user_prompt[:1200].strip()}\n"
        )

    def _gemini(self, system_prompt: str, user_prompt: str) -> str:
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise LLMError("GEMINI_API_KEY is not set.")

        model = self.config.model
        if not model.startswith("models/"):
            model = f"models/{model}"
        url = f"https://generativelanguage.googleapis.com/v1beta/{model}:generateContent"
        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {"temperature": self.config.temperature},
        }
        data = post_json(
            url,
            headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
            payload=payload,
            timeout=self.config.timeout_seconds,
        )
        try:
            parts = data["candidates"][0]["content"]["parts"]
            return "\n".join(part.get("text", "") for part in parts).strip()
        except (KeyError, IndexError, TypeError) as error:
            raise LLMError(f"Unexpected Gemini response shape: {data}") from error

    def _ollama(self, system_prompt: str, user_prompt: str) -> str:
        url = f"{self.config.base_url}/api/chat"
        payload = {
            "model": self.config.model,
            "stream": False,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "options": {
                "temperature": self.config.temperature,
                "num_predict": int(os.getenv("OLLAMA_NUM_PREDICT", "550")),
            },
        }
        data = post_json(url, headers={"Content-Type": "application/json"}, payload=payload, timeout=self.config.timeout_seconds)
        try:
            return data["message"]["content"].strip()
        except (KeyError, TypeError) as error:
            raise LLMError(f"Unexpected Ollama response shape: {data}") from error

    def _openai_compatible(self, system_prompt: str, user_prompt: str) -> str:
        api_key = os.getenv("OPENAI_API_KEY") or os.getenv("OPENAI_COMPATIBLE_API_KEY")
        if not api_key:
            raise LLMError("OPENAI_API_KEY or OPENAI_COMPATIBLE_API_KEY is not set.")

        url = f"{self.config.base_url}/chat/completions"
        payload = {
            "model": self.config.model,
            "temperature": self.config.temperature,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        data = post_json(
            url,
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
            payload=payload,
            timeout=self.config.timeout_seconds,
        )
        try:
            return data["choices"][0]["message"]["content"].strip()
        except (KeyError, IndexError, TypeError) as error:
            raise LLMError(f"Unexpected OpenAI-compatible response shape: {data}") from error
