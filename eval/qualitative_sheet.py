import argparse
import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

from eval.common import causal_language, RESULTS, load_json, stop_if_daily_limit
from src.answer import generate
from src.config import ARTIFACTS, COMPARED_MODELS, MODELS
from src.entities import Gazetteer
from src.explain import build_context, explain
from src.graph import Graph
from src.pipeline import OOS_MESSAGE, Assistant
from src.prediction import FIELDS, PodiumModel
from src.templates import NON_STARTS, PREDICTION_FACTS, TEMPLATES

OOS_QUESTIONS = [
    "What tyres did Hamilton use at Silverstone in 2021?",
    "How much is Charles Leclerc paid?",
    "Will it rain at Spa next year?",
    "Who won the 2022 football World Cup?",
]

RUBRIC = "Fluency 1-5: 1 = broken or unreadable, 2 = awkward, 3 = understandable but stiff, 4 = natural with minor issues, 5 = natural and clear."


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tag", default="run1")
    parser.add_argument("--models", nargs="*", default=COMPARED_MODELS)
    parser.add_argument("--style", default="few_shot")
    args = parser.parse_args()
    graph = Graph()
    gaz = Gazetteer.from_graph(graph)
    items = []
    for qid, t in TEMPLATES.items():
        bot = Assistant(graph, gaz, classifier="rule", log=False)
        turn = bot.handle(t["example"], [])
        while turn.get("kind") == "clarify":
            turn = bot.handle("1", [])
        for m in args.models:
            if turn.get("kind") == "answer":
                out = generate(m, t["example"], turn["intent"], turn["entities"], TEMPLATES[turn["question_id"]]["scope"], turn["rows"], args.style)
                stop_if_daily_limit(out.get("detail"))
                text = out["text"] if out["ok"] else "API connection error | " + out["text"]
            else:
                text = turn.get("message", "")
            items.append({"intent": t["intent"], "question": t["example"], "model": m, "answer": text})
            time.sleep(0.8)
    for q in OOS_QUESTIONS:
        for m in args.models:
            items.append({"intent": "out_of_scope", "question": q, "model": m, "answer": OOS_MESSAGE})
    try:
        model = PodiumModel(ARTIFACTS)
        for case in load_json("explanation_cases.json")[:4]:
            driver_id = gaz.driver_by_ref[case["driver"]]
            race = gaz.find_races(names=[case["race"][0]], year=case["race"][1])[0]
            row = model.lookup_row(race["raceId"], driver_id)
            if row is None:
                continue
            values = {f: (None if (row.get(f) is None or (isinstance(row.get(f), float) and math.isnan(row.get(f)))) else row.get(f)) for f in FIELDS}
            result = model.predict(values)
            shap_out = model.shap_local(result["scaled"])
            lime_list = model.lime_local(result["imputed"])
            params = {"driver_id": driver_id, "circuit_id": race["circuitId"], "race_date": race["date"], "year": race["year"],
                      "constructor_id": int(row["constructorId"]), "non_starts": NON_STARTS}
            facts = {name: (graph.run(q, params) or [None])[0] for name, q in PREDICTION_FACTS.items()}
            ctx = build_context(gaz.driver_name(driver_id), gaz.race_label(race["raceId"]), result, shap_out, lime_list,
                                model.global_shap, facts, [], None)
            question = f"Predict {gaz.driver_name(driver_id)} at the {gaz.race_label(race['raceId'])}"
            for m in args.models:
                out = explain(m, ctx)
                stop_if_daily_limit(out.get("detail"))
                items.append({"intent": "podium_prediction", "question": question, "model": m,
                              "answer": out["text"] if out["ok"] else "API connection error | " + out["text"]})
                time.sleep(0.8)
    except FileNotFoundError:
        print("Model artifacts missing: prediction items skipped.")
    df = pd.DataFrame(items)
    df.insert(0, "item_id", [f"S{i + 1:03d}" for i in range(len(df))])
    df["fluency_rater1"] = ""
    df["fluency_rater2"] = ""
    df["causal_language_auto"] = df["answer"].apply(causal_language)
    df["causal_language_rater"] = ""
    path = RESULTS / f"qualitative_sheet_{args.tag}.csv"
    df.to_csv(path, index=False)
    print(RUBRIC)
    print("Causal-language flag: 1 if the answer presents a feature or fact as the cause of a result, else 0.\n")
    for _, r in df.iterrows():
        print(f"[{r['item_id']}] ({r['intent']} | {r['model']}) Q: {r['question']}\n    A: {r['answer']}\n")
    print(f"Saved {len(df)} items to {path}. Fill in fluency_rater1, fluency_rater2 and causal_language_rater by hand.")
    graph.close()


if __name__ == "__main__":
    main()
