import os
import re
import time

import requests

from src.config import LLM_TEMPERATURE, LLM_TIMEOUT, MODELS, PROVIDERS


class LLMError(Exception):
    pass


THINK = re.compile(r"<think>.*?</think>", re.DOTALL)
REASONING_FLOOR = 1024


def has_key(model_id):
    provider = PROVIDERS[MODELS[model_id]["provider"]]
    if provider["key_env"] is None:
        return True
    return bool((os.getenv(provider["key_env"]) or "").strip())


def _post(url, key, body):
    try:
        return requests.post(url, headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                             json=body, timeout=LLM_TIMEOUT)
    except requests.RequestException as exc:
        raise LLMError(str(exc)) from exc


def chat(model_id, messages, max_tokens=600, temperature=LLM_TEMPERATURE):
    spec = MODELS[model_id]
    provider = PROVIDERS[spec["provider"]]
    key = "local" if provider["key_env"] is None else (os.getenv(provider["key_env"]) or "").strip().strip('"').strip("'")
    if not key:
        raise LLMError("missing API key")
    budget = max(max_tokens, REASONING_FLOOR) if spec.get("reasoning") else max_tokens
    body = {"model": spec["model"], "messages": messages, "temperature": temperature, "max_tokens": budget}
    body.update(spec.get("extra", {}))
    start = time.perf_counter()
    response = _post(provider["url"], key, body)
    for _ in range(4):
        if response.status_code != 429 or "per day" in response.text:
            break
        wait = re.search(r"try again in ([\d.]+)(ms|s)", response.text)
        seconds = float(wait.group(1)) / (1000 if wait and wait.group(2) == "ms" else 1) if wait else 3.0
        time.sleep(min(seconds + 0.5, 20))
        start = time.perf_counter()
        response = _post(provider["url"], key, body)
    if response.status_code == 400 and spec.get("extra"):
        for k in spec["extra"]:
            body.pop(k, None)
        start = time.perf_counter()
        response = _post(provider["url"], key, body)
    latency = time.perf_counter() - start
    if response.status_code != 200:
        raise LLMError(f"HTTP {response.status_code}: {response.text[:300]}")
    data = response.json()
    message = data["choices"][0]["message"]
    text = THINK.sub("", message.get("content") or "").strip()
    if not text:
        raise LLMError("empty completion (reasoning used the whole token budget)")
    usage = data.get("usage", {})
    details = usage.get("completion_tokens_details") or {}
    return {
        "text": text,
        "model": model_id,
        "provider_model": spec["model"],
        "latency_s": round(latency, 3),
        "input_tokens": usage.get("prompt_tokens"),
        "output_tokens": usage.get("completion_tokens"),
        "reasoning_tokens": details.get("reasoning_tokens"),
    }
