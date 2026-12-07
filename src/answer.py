import json

from src.llm_client import LLMError, chat

PERSONA = (
    "You are Pit Wall, a precise Formula 1 statistics analyst. You answer fans' questions using only the data "
    "retrieved from a Formula 1 knowledge graph (World Championship Grand Prix results, qualifying and pit stops, 1950-2024). "
    "You are conversational but exact, like a broadcast statistician reading from the timing sheets."
)

TASK = (
    "Task:\n"
    "1. Answer the question in 1-3 sentences using ONLY the Results above.\n"
    "2. Quote every number exactly as it appears in the Results (you may round decimals to 2 places).\n"
    "3. Do not add any count, name, year or fact that is not in the Results, even if you know it.\n"
    "4. If the Results do not contain what the question asks, say the knowledge graph data is insufficient for that part.\n"
    "5. End with one short sentence stating the scope of these specific figures: the season, period, race or circuit they cover (from the extracted entities) and what the Data scope line says they exclude. Do not describe the scope as 1950-2024 unless the figures really cover every season.\n"
    "6. Do not mention Cypher, templates, JSON or the word 'context'."
)

FEW_SHOT = [
    {
        "question": "How many wins did Vettel get in 2013?",
        "intent": "driver_performance",
        "entities": {"driver": "Sebastian Vettel", "season": 2013},
        "scope": "Points are Grand Prix points only (sprint races are not in the knowledge graph). Podiums = finishing positionOrder 1-3.",
        "rows": [{"Driver": "Sebastian Vettel", "Season": 2013, "Constructors": ["Red Bull"], "Starts": 19, "Points": 397.0, "Wins": 13, "Podiums": 16, "Avg_Finish": 2.63}],
        "answer": "Sebastian Vettel won 13 of his 19 starts for Red Bull in 2013, adding 16 podiums and 397 points along the way. These figures cover Grand Prix results only, with podiums counted as top-three finishes.",
    },
    {
        "question": "Who finished ahead more often, Button or Hamilton at McLaren?",
        "intent": "head_to_head",
        "entities": {"driver_a": "Jenson Button", "driver_b": "Lewis Hamilton", "constructor": "McLaren"},
        "scope": "Only races where both drivers drove for the same constructor; ahead = better positionOrder.",
        "rows": [{"Constructor": "McLaren", "Driver_A": "Jenson Button", "Driver_B": "Lewis Hamilton", "Shared_Races": 58, "From_Year": 2010, "To_Year": 2012, "Driver_A_Ahead": 26, "Driver_B_Ahead": 32}],
        "answer": "In their 58 races together at McLaren from 2010 to 2012, Lewis Hamilton finished ahead 32 times and Jenson Button 26 times. This only counts races where both drove for McLaren, comparing official finishing order.",
    },
    {
        "question": "How many podiums did Alonso get at Monaco and what was his fastest lap there?",
        "intent": "driver_performance",
        "entities": {"driver": "Fernando Alonso", "circuit": "Circuit de Monaco"},
        "scope": "Starts exclude entries with status Did not qualify, Did not prequalify or Withdrew.",
        "rows": [{"Driver": "Fernando Alonso", "Circuit": "Circuit de Monaco", "First_Year": 2001, "Last_Year": 2024, "Starts": 20, "Wins": 2, "Podiums": 5, "Best_Finish": 1, "Avg_Finish": 7.6}],
        "answer": "Fernando Alonso has 5 podiums at Monaco from 20 starts between 2001 and 2024, including 2 wins. The knowledge graph data is insufficient to tell you his fastest lap there. Figures count race starts only, excluding non-qualifications and withdrawals.",
    },
]


def context_block(question, intent, entities, scope, rows):
    return (
        f"Question: {question}\n"
        f"Detected intent: {intent}\n"
        f"Extracted entities: {json.dumps(entities, ensure_ascii=False)}\n"
        f"Data scope: {scope}\n"
        f"Results ({len(rows)} rows): {json.dumps(rows, ensure_ascii=False, default=str)}"
    )


def build_messages(question, intent, entities, scope, rows, style="few_shot"):
    messages = [{"role": "system", "content": PERSONA}]
    if style == "few_shot":
        for ex in FEW_SHOT:
            messages.append({"role": "user", "content": context_block(ex["question"], ex["intent"], ex["entities"], ex["scope"], ex["rows"]) + "\n\n" + TASK})
            messages.append({"role": "assistant", "content": ex["answer"]})
    messages.append({"role": "user", "content": context_block(question, intent, entities, scope, rows) + "\n\n" + TASK})
    return messages


def fallback_reading(rows, max_rows=10):
    if not rows:
        return "The knowledge graph has no data for that question."
    lines = []
    for row in rows[:max_rows]:
        parts = []
        for k, v in row.items():
            if isinstance(v, list):
                v = ", ".join(str(x) for x in v)
            parts.append(f"{k.replace('_', ' ')}: {v}")
        lines.append("; ".join(parts))
    head = "Here is what the knowledge graph returned:\n- "
    more = f"\n(+{len(rows) - max_rows} more rows)" if len(rows) > max_rows else ""
    return head + "\n- ".join(lines) + more


def generate(model_id, question, intent, entities, scope, rows, style="few_shot"):
    messages = build_messages(question, intent, entities, scope, rows, style)
    try:
        out = chat(model_id, messages, max_tokens=350)
        return {"ok": True, "text": out["text"], "model": model_id, "latency_s": out["latency_s"],
                "input_tokens": out["input_tokens"], "output_tokens": out["output_tokens"], "messages": messages}
    except LLMError as exc:
        return {"ok": False, "text": fallback_reading(rows), "error": "API connection error", "detail": str(exc),
                "model": model_id, "latency_s": None, "input_tokens": None, "output_tokens": None, "messages": messages}
