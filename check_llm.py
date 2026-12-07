import os

from src.config import MODELS, PROVIDERS
from src.llm_client import LLMError, chat

for model_id, spec in MODELS.items():
    env = PROVIDERS[spec["provider"]]["key_env"]
    key = "local" if env is None else (os.getenv(env) or "").strip()
    print(f"{model_id}: key loaded = {bool(key)}, starts with {key[:4]!r}, length {len(key)}")
    try:
        out = chat(model_id, [{"role": "user", "content": "Reply with the single word: ready"}], max_tokens=10)
        print(f"  OK in {out['latency_s']} s -> {out['text']!r}")
    except LLMError as exc:
        print(f"  FAILED -> {exc}")
