import json
import re

from src.config import INTENT_MODEL
from src.intents import INTENTS, LABELS
from src.llm_client import chat


def build_prompt(text, cached_intent=None):
    lines = []
    for label, spec in INTENTS.items():
        examples = "; ".join(f'"{e}"' for e in spec["examples"])
        lines.append(f"- {label}: {spec['description']} Examples: {examples}")
    label_block = "\n".join(lines)
    context = f"\nThe previous turn's intent was: {cached_intent}." if cached_intent else ""
    system = (
        "You are the intent router of a Formula 1 question-answering assistant backed by a knowledge graph of "
        "drivers, constructors, circuits, races, seasons, race results, qualifying results and pit stops (1950-2024, Grand Prix only, no sprints).\n"
        "Choose exactly one label for the user's message from this list:\n"
        f"{label_block}\n\n"
        "Rules:\n"
        "- Answer with JSON only: {\"intent\": \"<label>\"}.\n"
        "- If the message is ambiguous between labels or you are not sure, answer {\"intent\": \"unsure\"}.\n"
        "- Questions the graph cannot answer (tyres, weather, salaries, lap times, sprints, opinions, non-F1 topics) are out_of_scope.\n"
        "- A request to predict a driver's podium chances is podium_prediction for any season, including races after 2024: the prediction model takes manually entered values, so a race outside the graph is still in scope.\n"
        "- Pronouns such as he, his, she or they refer to the subject of the previous turn: classify the message by what it asks, not by the missing name."
    )
    user = f"Message: {text}{context}"
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def parse_label(raw):
    match = re.search(r"\{.*?\}", raw, re.DOTALL)
    candidate = None
    if match:
        try:
            candidate = json.loads(match.group(0)).get("intent")
        except json.JSONDecodeError:
            candidate = None
    if candidate is None:
        stripped = raw.strip().strip('"').strip()
        candidate = stripped if stripped in LABELS or stripped == "unsure" else None
    if candidate in LABELS:
        return candidate
    return None


def classify(text, cached_intent=None, model_id=INTENT_MODEL):
    messages = build_prompt(text, cached_intent)
    result = chat(model_id, messages, max_tokens=30)
    label = parse_label(result["text"])
    return {
        "label": label,
        "raw": result["text"],
        "needs_rephrase": label is None,
        "latency_s": result["latency_s"],
        "input_tokens": result["input_tokens"],
        "output_tokens": result["output_tokens"],
    }
