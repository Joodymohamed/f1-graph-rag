import json
import re

from src.config import EVAL_DIR
from src.templates import TEMPLATES, build_params, used_params

RESULTS = EVAL_DIR / "results"
RESULTS.mkdir(parents=True, exist_ok=True)

CAUSAL_TERMS = re.compile(r"\b(caus\w*|because of|leads? to|led to|results? in|guarantee\w*|ensures?|due to|thanks to|makes? him|made him)\b", re.I)
NEGATION = re.compile(r"\b(not|no|never|none|nor|without|cannot|rather than)\b|n't\b", re.I)


def causal_language(text):
    for m in CAUSAL_TERMS.finditer(text):
        window = text[max(0, m.start() - 60):m.start()]
        clause = re.split(r"[.;:!?]", window)[-1]
        if not NEGATION.search(clause):
            return True
    return False


def load_json(name):
    return json.loads((EVAL_DIR / name).read_text(encoding="utf-8"))


def resolve_expected_slots(gaz, spec):
    slots = {}
    for k, v in spec.items():
        if k in ("driver", "driver_a", "driver_b"):
            slots[k] = gaz.driver_by_ref[v]
        elif k == "constructor":
            slots[k] = gaz.constructor_by_ref[v]
        elif k == "circuit":
            slots[k] = gaz.circuit_by_ref[v]
        elif k == "race":
            name, year = v
            slots[k] = gaz.find_races(names=[name], year=year)[0]["raceId"]
        else:
            slots[k] = v
    if "driver" in slots and "driver_a" not in slots:
        slots["driver_a"] = slots["driver"]
    if "driver_a" in slots and "driver" not in slots:
        slots["driver"] = slots["driver_a"]
    return slots


def gold_rows(graph, question_id, slots):
    template = TEMPLATES[question_id]
    return graph.run(template["cypher"], used_params(template["cypher"], build_params(slots)))


def slots_match(expected, actual):
    for k, v in expected.items():
        if actual.get(k) != v:
            return False
    return True


def norm_number(x):
    try:
        f = float(x)
    except (TypeError, ValueError):
        return None
    return f


def numbers_in(text):
    vals = []
    for m in re.finditer(r"(?<![\w.])(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)(?![\w])", text):
        vals.append(float(m.group(1).replace(",", "")))
    pct = []
    for m in re.finditer(r"(\d+(?:\.\d+)?)\s?%", text):
        pct.append(float(m.group(1)) / 100.0)
    return vals, pct


def flatten(obj):
    if isinstance(obj, dict):
        for v in obj.values():
            yield from flatten(v)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            yield from flatten(v)
    else:
        yield obj


NUMBER_WORDS = {"once": 1, "twice": 2, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
                "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16,
                "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20, "no": 0, "zero": 0, "none": 0}


def value_present(value, text):
    if isinstance(value, str):
        tokens = [t for t in re.split(r"\W+", value) if len(t) > 2]
        surname = tokens[-1] if tokens else value
        return surname.lower() in text.lower()
    f = norm_number(value)
    if f is None:
        return False
    nums, pcts = numbers_in(text)
    nums += [v for w, v in NUMBER_WORDS.items() if re.search(rf"\b{w}\b", text, re.I)]
    for n in nums:
        if abs(n - f) < 0.006 or abs(n - round(f, 1)) < 0.051 and abs(f) >= 1:
            return True
        if 0 < f <= 1 and abs(n / 100.0 - f) < 0.006:
            return True
    for p in pcts:
        if abs(p - f) < 0.006:
            return True
    return False


def correctness(answer, rows, keys, rows_used=None):
    if not rows or not keys:
        return None
    target = rows[: rows_used or len(rows)]
    checks = []
    for row in target[:10]:
        for k in keys:
            v = row.get(k)
            if isinstance(v, list):
                checks.extend(value_present(x, answer) for x in v[:3])
            elif v is not None:
                checks.append(value_present(v, answer))
    return all(checks) if checks else None


def faithfulness(answer, rows, question, entities, gaz=None, scope=""):
    context = json.dumps(rows, default=str, ensure_ascii=False) + " " + question + " " + json.dumps(entities, default=str, ensure_ascii=False) + " " + scope
    ctx_nums = set()
    for v in flatten(rows):
        f = norm_number(v)
        if f is not None and not isinstance(v, bool):
            ctx_nums.update({round(f, 2), round(f, 1), round(f), round(f * 100, 1), round(f * 100)})
    raw_nums, _ = numbers_in(context.replace(":", " "))
    ctx_nums.update(round(n, 2) for n in raw_nums)
    ctx_nums.update(round(n) for n in raw_nums)
    nums, _ = numbers_in(answer.replace(":", " "))
    extra_numbers = [n for n in nums if round(n, 2) not in ctx_nums and round(n, 1) not in ctx_nums and round(n) not in ctx_nums
                     and n not in (0, 1, 2, 3)]
    extra_names = []
    if gaz is not None:
        low_ctx = context.lower()
        for d in gaz.drivers.values():
            full = f"{d['forename']} {d['surname']}"
            if full.lower() in answer.lower() and d["surname"].lower() not in low_ctx:
                extra_names.append(full)
        for c in gaz.constructors.values():
            name = c["constructor_name"]
            if len(name) > 3 and re.search(rf"\b{re.escape(name)}\b", answer) and name.lower() not in low_ctx:
                extra_names.append(name)
    return {"faithful": not extra_numbers and not extra_names, "extra_numbers": extra_numbers, "extra_names": extra_names}


def stop_if_daily_limit(detail):
    import sys
    if detail and ("tokens per day" in detail or "requests per day" in detail):
        print("\nSTOPPED: the Groq daily limit for this model is used up. Nothing after this point was evaluated.")
        print(detail[:300])
        sys.exit(2)
    if detail and ("NameResolutionError" in detail or "Failed to resolve" in detail or "Max retries exceeded" in detail):
        print("\nSTOPPED: api.groq.com cannot be reached (no internet connection or DNS failure). Nothing after this point was evaluated; check the connection and run the same command again.")
        print(detail[:300])
        sys.exit(3)
