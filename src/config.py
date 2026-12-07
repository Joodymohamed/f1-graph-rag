import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
ARTIFACTS = ROOT / "artifacts"
LOGS = ROOT / "logs"
EVAL_DIR = ROOT / "eval"

load_dotenv(ROOT / ".env")


def read_neo4j_config(path=ROOT / "config.txt"):
    config = {}
    with open(path, "r", encoding="utf-8-sig") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            config[key.strip().upper()] = value.strip()
    return config


PROVIDERS = {
    "groq": {
        "url": "https://api.groq.com/openai/v1/chat/completions",
        "key_env": "GROQ_API_KEY",
    },
    "openrouter": {
        "url": "https://openrouter.ai/api/v1/chat/completions",
        "key_env": "OPENROUTER_API_KEY",
    },
    "ollama": {
        "url": "http://localhost:11434/v1/chat/completions",
        "key_env": None,
    },
}

MODELS = {
    "gpt-oss-120b": {"provider": "groq", "model": "openai/gpt-oss-120b", "family": "OpenAI GPT-OSS", "size": "120B (MoE)",
                     "extra": {"reasoning_effort": "low"}, "reasoning": True},
    "qwen3.8-27b": {"provider": "groq", "model": "qwen/qwen3.8-27b", "family": "Alibaba Qwen", "size": "27B",
                    "extra": {"reasoning_effort": "none"}, "reasoning": True},
    "llama3.2-3b": {"provider": "ollama", "model": "llama3.2:3b", "family": "Meta Llama", "size": "3B", "extra": {}, "reasoning": False},
}

COMPARED_MODELS = ["gpt-oss-120b", "qwen3.8-27b", "llama3.2-3b"]
INTENT_MODEL = "gpt-oss-120b"
DEPLOYED_CLASSIFIER = os.getenv("DEPLOYED_CLASSIFIER", "llm")
DEFAULT_PROMPT_STYLE = "few_shot"
LLM_TIMEOUT = 60
LLM_TEMPERATURE = 0.0

TRAIN_YEARS = (2003, 2019)
MODEL_YEARS = (2003, 2024)