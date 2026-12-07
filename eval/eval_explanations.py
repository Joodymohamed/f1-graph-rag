import argparse
import math
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

from eval.common import causal_language, RESULTS, load_json, stop_if_daily_limit
from src.config import ARTIFACTS, COMPARED_MODELS, MODELS
from src.entities import Gazetteer
from src.explain import build_context, explain
from src.graph import Graph
from src.prediction import FIELDS, PodiumModel, top_contributions
from src.templates import NON_STARTS, PREDICTION_FACTS

KEYWORDS = {
    "grid": [r"\bgrid\b", r"start(ing|ed)? (from|in|on)", r"\bstarts? \w+ (on|from)", r"pole[- ]position start", r"start(s|ing|ed)? (from |on )?pole"],
    "grid_zero_start": [r"pit[- ]lane"],
    "qualifying_position": [r"qualif"],
    "q1_gap_pct": [r"\bq1\b", r"gap to the fastest", r"qualifying pace"],
    "q2_recorded": [r"\bq2\b"],
    "q3_recorded": [r"\bq3\b"],
    "grid_penalty": [r"penalt", r"grid change", r"grid drop"],
    "qualifying_missing": [r"qualifying (result|data) (is )?missing", r"no qualifying"],
    "qual_time_missing": [r"q1 time (is )?missing", r"no q1 time"],
    "driver_position_before": [r"championship (position|standing|place)", r"(driver'?s?|his|her) (championship )?(standing|position)", r"\bp\d+ in the (drivers'? )?(championship|standings)", r"\d+(st|nd|rd|th)[- ]place (in|standing in) the (drivers'? )?championship", r"\d+(st|nd|rd|th) in the (drivers'? )?(championship|standings)"],
    "driver_points_share": [r"points share", r"share of the leader", r"of the leader'?s points", r"\bpoints\b"],
    "constructor_position_before": [r"(team|constructor)'?s? (championship )?(position|standing)"],
    "constructor_points_share": [r"(team|constructor|mclaren|ferrari|red bull|mercedes|aston martin|williams|alpine|haas|sauber|alphatauri|rb)(’|')?s? (share of (the )?)?points", r"(team|constructor) points share", r"(team|constructor)(’|')?s? \w+ points share", r"points share of the (leading team|constructors)"],
    "driver_standing_missing": [r"no (driver )?standings", r"first round"],
    "constructor_standing_missing": [r"no (constructor|team) standings", r"first round", r"first race of the season", r"standings (were|are|was) (not|un)", r"(team|constructor) standing (is |was )?missing"],
    "driver_podium_last5": [r"last (5|five) (starts|races)", r"recent (form|podiums?)", r"podium rate"],
    "driver_avg_finish_last5": [r"average finish", r"averag\w+ .*finish"],
    "constructor_podium_last5": [r"(team|constructor)'?s? (recent )?(form|podium)"],
    "career_starts": [r"career starts", r"experience", r"starts? (so far|before)"],
    "driver_form_missing": [r"no (form|history)", r"debut"],
    "constructor_form_missing": [r"(team|constructor).{0,20}(debut|no history)"],
}


def plain(text):
    return re.sub(r"[\u2010-\u2015\u2212]", "-", text).replace("\u2019", "'")


def mentioned(feature, text):
    text = plain(text)
    return any(re.search(p, text, re.I) for p in KEYWORDS.get(feature, []))


def summarise(df, tag):
    summary = df[df["ok"]].groupby("model").agg(
        cases=("id", "count"), explanation_fidelity=("fidelity", "mean"), causal_language_rate=("causal_language", "mean"),
        mean_latency_s=("latency_s", "mean"), mean_input_tokens=("input_tokens", "mean"), mean_output_tokens=("output_tokens", "mean"),
    ).round(3).reset_index()
    summary.insert(0, "tag", tag)
    print(summary.to_string(index=False))
    return summary


def rescore(tag):
    import ast
    path = RESULTS / f"explanations_{tag}.csv"
    df = pd.read_csv(path)
    for i, r in df.iterrows():
        top = ast.literal_eval(r["top3_features"])
        text = str(r["explanation"])
        named = [f for f in top if mentioned(f, text)]
        df.at[i, "named_top3"] = str(named)
        df.at[i, "fidelity"] = round(len(named) / 3, 3)
        df.at[i, "causal_language"] = causal_language(text)
    df.to_csv(path, index=False)
    print(df[["id", "model", "fidelity", "causal_language"]].to_string(index=False))
    summarise(df, tag + "_rescored")


def nan(v):
    return v is None or (isinstance(v, float) and math.isnan(v))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tag", default="run1")
    parser.add_argument("--models", nargs="*", default=COMPARED_MODELS)
    parser.add_argument("--rescore", action="store_true")
    args = parser.parse_args()
    if args.rescore:
        rescore(args.tag)
        return
    graph = Graph()
    gaz = Gazetteer.from_graph(graph)
    model = PodiumModel(ARTIFACTS)
    recs = []
    for case in load_json("explanation_cases.json"):
        driver_id = gaz.driver_by_ref[case["driver"]]
        race = gaz.find_races(names=[case["race"][0]], year=case["race"][1])[0]
        row = model.lookup_row(race["raceId"], driver_id)
        if row is None:
            print(case["id"], "no feature row in lookup; skipped")
            continue
        values = {f: (None if nan(row.get(f)) else row.get(f)) for f in FIELDS}
        result = model.predict(values)
        shap_out = model.shap_local(result["scaled"])
        lime_list = model.lime_local(result["imputed"])
        params = {"driver_id": driver_id, "circuit_id": race["circuitId"], "race_date": race["date"], "year": race["year"],
                  "constructor_id": int(row["constructorId"]), "non_starts": NON_STARTS}
        facts = {name: (graph.run(q, params) or [None])[0] for name, q in PREDICTION_FACTS.items()}
        actual = f"P{int(row['positionOrder'])} ({'podium' if int(row['podium']) == 1 else 'no podium'})"
        ctx = build_context(gaz.driver_name(driver_id), gaz.race_label(race["raceId"]), result, shap_out, lime_list,
                            model.global_shap, facts, [], actual)
        pos, neg = top_contributions(shap_out["contributions"], 3)
        top = sorted(shap_out["contributions"].items(), key=lambda kv: abs(kv[1]), reverse=True)[:3]
        for m in args.models:
            out = explain(m, ctx)
            stop_if_daily_limit(out.get("detail"))
            text = out["text"]
            named_top = [f for f, _ in top if mentioned(f, text)]
            named_any = [f for f in KEYWORDS if mentioned(f, text)]
            top6 = [f for f, _ in sorted(shap_out["contributions"].items(), key=lambda kv: abs(kv[1]), reverse=True)[:6]]
            outside = [f for f in named_any if f not in top6 and f not in ("driver_points_share",)]
            recs.append({
                "id": case["id"], "driver": gaz.driver_name(driver_id), "race": gaz.race_label(race["raceId"]), "model": m,
                "probability": round(result["probability"], 4), "predicted": result["prediction"], "actual": actual,
                "top3_features": [f for f, _ in top], "named_top3": named_top, "fidelity": round(len(named_top) / 3, 3),
                "features_outside_top6": outside, "causal_language": causal_language(text), "ok": out["ok"], "error": out.get("detail"),
                "latency_s": out.get("latency_s"), "input_tokens": out.get("input_tokens"), "output_tokens": out.get("output_tokens"),
                "explanation": text,
            })
            print(case["id"], m, result["prediction"], f"{result['probability']:.3f}", "fidelity", len(named_top) / 3)
            time.sleep(2.5)
    df = pd.DataFrame(recs)
    df.to_csv(RESULTS / f"explanations_{args.tag}.csv", index=False)
    summary = summarise(df, args.tag)
    out = RESULTS / "explanation_metrics.csv"
    prev = pd.read_csv(out) if out.exists() else pd.DataFrame()
    pd.concat([prev, summary], ignore_index=True).to_csv(out, index=False)
    predicted = set(df["predicted"])
    if not {"Podium", "Not podium"} <= predicted:
        print("WARNING: the cases do not include both a predicted podium and a predicted non-podium; edit explanation_cases.json.")
    graph.close()


if __name__ == "__main__":
    main()
