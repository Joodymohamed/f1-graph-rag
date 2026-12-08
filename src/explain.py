import json
import re

from src.llm_client import LLMError, chat
from src.prediction import READABLE, top_contributions

PERSONA = (
    "You are Pit Wall, a Formula 1 analyst who explains a machine-learning podium prediction to non-technical fans. "
    "You only use the facts you are given and you never claim that a feature causes a podium."
)

TASK = (
    "Task: write a short explanation (4-6 sentences) for a Formula 1 fan.\n"
    "1. State the podium probability and the predicted class exactly as given.\n"
    "2. Name the features that pushed the probability UP and DOWN the most, with their rough size in percentage points (use the SHAP numbers, e.g. '+12 points').\n"
    "3. Use plain language for feature names (e.g. 'starting from 2nd on the grid').\n"
    "4. Say the model RELIES ON these features; never say a feature causes, guarantees or leads to a podium.\n"
    "5. You may add one or two supporting facts from 'Graph facts before the race', only if present.\n"
    "6. Values and contributions marked 'default placeholder' are NOT known facts about this driver or race. Never describe them as the driver's or team's real situation (for example, do not say 'McLaren's 6th place'). If such a feature is among the strongest contributions, say that a typical default value was used for it and that the user can enter the real value.\n"
    "7. Do not invent any feature, value, result or fact that is not in the context."
)


def build_context(driver_label, race_label, result, shap_out, lime_list, global_shap, graph_facts, defaults_used, actual):
    contribs = shap_out["contributions"]
    derived = {"grid_penalty": ("grid", "qualifying_position"), "grid_zero_start": ("grid",), "qualifying_missing": ("qualifying_position",),
               "qual_time_missing": ("q1_gap_pct",), "driver_standing_missing": ("driver_position_before",),
               "constructor_standing_missing": ("constructor_position_before",), "driver_form_missing": ("driver_podium_last5",),
               "constructor_form_missing": ("constructor_podium_last5",)}
    placeholder = set(defaults_used) | {f for f, parts in derived.items() if any(p in defaults_used for p in parts)}

    def label(f):
        return READABLE.get(f, f) + (" [built from a default placeholder value]" if f in placeholder else "")
    pos, neg = top_contributions(contribs, 3)
    values = {}
    for f, v in result["row"].items():
        key = READABLE.get(f, f)
        tag = " (default placeholder, not known for this race)" if f in placeholder else ""
        values[key] = (None if v != v else round(v, 3)) if isinstance(v, float) else v
        if tag:
            values[key] = f"{values[key]}{tag}"
    ctx = {
        "Driver": driver_label,
        "Race": race_label,
        "Podium probability": round(result["probability"], 3),
        "Predicted class": result["prediction"],
        "Decision threshold": result["threshold"],
        "Feature values": values,
        "Strongest positive local contributions (SHAP, probability points)": {label(f): round(v * 100, 1) for f, v in pos},
        "Strongest negative local contributions (SHAP, probability points)": {label(f): round(v * 100, 1) for f, v in neg},
        "Model's average probability (SHAP base value)": round(shap_out["base_value"], 3),
        "LIME local conditions (weight toward podium)": [[c, round(w, 3)] for c, w in (lime_list or [])[:6]],
        "Global importance from Milestone 1 (mean |SHAP|, top 6)": [READABLE.get(f, f) for f in global_shap["feature"].head(6)],
        "Graph facts before the race (races strictly before this race date)": graph_facts or "none available",
    }
    if actual is not None:
        ctx["Actual finish (known after the race, not used by the model)"] = actual
    return ctx


def explain(model_id, context):
    messages = [
        {"role": "system", "content": PERSONA},
        {"role": "user", "content": "Context:\n" + json.dumps(context, ensure_ascii=False, indent=1, default=str) + "\n\n" + TASK},
    ]
    try:
        out = chat(model_id, messages, max_tokens=900)
        return {"ok": True, "text": out["text"], "model": model_id, "latency_s": out["latency_s"],
                "input_tokens": out["input_tokens"], "output_tokens": out["output_tokens"], "messages": messages}
    except LLMError as exc:
        return {"ok": False, "text": fallback(context), "error": "API connection error", "detail": str(exc),
                "model": model_id, "messages": messages}


def fallback(context):
    up = context["Strongest positive local contributions (SHAP, probability points)"]
    down = context["Strongest negative local contributions (SHAP, probability points)"]
    up_txt = ", ".join(f"{k} ({v:+.1f} pts)" for k, v in up.items()) or "none"
    down_txt = ", ".join(f"{k} ({v:+.1f} pts)" for k, v in down.items()) or "none"
    return (f"Podium probability {context['Podium probability']:.3f} → {context['Predicted class']} "
            f"(threshold {context['Decision threshold']}). The model relied most on: {up_txt} pushing up; {down_txt} pushing down. "
            "These are model contributions, not causes.")


FEATURE_MENTIONS = {
    "grid": [r"\bgrid\b(?! (change|penalt|drop))", r"\bstart(ing|ed|s)? (from|in|on|at) (p\d+|pole|the front|\d+(st|nd|rd|th))", r"pole[- ]position start", r"\bstarting position"],
    "qualifying_position": [r"\bqualif\w* (position|result|on pole|p\d+|\d+(st|nd|rd|th))", r"\b(\d+(st|nd|rd|th)|pole)[- ](place )?qualifying", r"\bqualified \d+"],
    "q1_gap_pct": [r"\bq1\b", r"gap to the fastest"],
    "q2_recorded": [r"\bq2\b"],
    "q3_recorded": [r"\bq3\b"],
    "driver_position_before": [r"(?<!constructors' )(?<!constructors )(?<!team )championship (position|standing|place)", r"\b\d+(st|nd|rd|th)[- ]place (standing )?in the (drivers'? )?championship", r"\bdrivers'? championship"],
    "constructor_position_before": [r"constructors'? championship", r"(team|constructor)'?s? (championship )?(position|standing)"],
    "driver_points_share": [r"(?<!constructor )(?<!team )(?<!constructor's )(?<!team's )\bpoints share", r"\bdriver points share"],
    "constructor_points_share": [r"(constructor|team)'?s? (\w+ )?points share", r"(constructor|team)'?s? share of"],
    "driver_podium_last5": [r"(?<!team's )(?<!constructor's )\bpodium (rate|record)"],
    "driver_avg_finish_last5": [r"\baverage finish"],
    "constructor_podium_last5": [r"(team|constructor)'?s? (recent )?podium"],
    "career_starts": [r"\bcareer starts\b"],
}

UP_WORDS = re.compile(r"\b(push(ed|es|ing)? (\w+ ){0,3}up|boost\w*|rais\w*|increas\w*|lift\w*|helped|positive|upward)\b")
DOWN_WORDS = re.compile(r"\b(push(ed|es|ing)? (\w+ ){0,3}down|pull\w*|reduc\w*|lower(ed|s|ing)?|decreas\w*|negative|downward|subtract\w*|weigh\w* (it )?down)\b")
SIGNED = re.compile(r"(?<![\w.])([+-])\s?\d+(\.\d+)?")
CLAUSE = re.compile(r"[.;:]\s+|\bwhile\b|\bwhereas\b|\bbut\b|\bconversely\b|\bon the other hand\b|\bmeanwhile\b|\bhowever\b")


def plain_text(text):
    text = re.sub(r"[‐-―−]", "-", text or "").replace("’", "'").replace("**", "")
    return text.lower()


def check_signs(text, contributions, min_points=0.5):
    conflicts = []
    for clause in CLAUSE.split(plain_text(text)):
        up, down = bool(UP_WORDS.search(clause)), bool(DOWN_WORDS.search(clause))
        word_dir = 1 if up and not down else (-1 if down and not up else 0)
        for feature, patterns in FEATURE_MENTIONS.items():
            value = contributions.get(feature)
            if value is None or abs(value) * 100 < min_points:
                continue
            match = next((m for p in patterns for m in [re.search(p, clause)] if m), None)
            if not match:
                continue
            nearby = SIGNED.search(clause, match.end(), match.end() + 60)
            said = (1 if nearby.group(1) == "+" else -1) if nearby else word_dir
            if said and (said > 0) != (value > 0):
                conflicts.append({"feature": feature, "label": READABLE.get(feature, feature),
                                  "said": "up" if said > 0 else "down", "shap_points": round(value * 100, 1)})
    seen, unique = set(), []
    for c in conflicts:
        if c["feature"] not in seen:
            seen.add(c["feature"])
            unique.append(c)
    return unique
