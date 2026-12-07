import json
import time

from src.config import LOGS


def log_turn(record, path=None):
    LOGS.mkdir(parents=True, exist_ok=True)
    path = path or LOGS / "turns.jsonl"
    record = {"timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"), **record}
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
