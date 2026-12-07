import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

from eval.common import RESULTS, stop_if_daily_limit, correctness, faithfulness, gold_rows, load_json, resolve_expected_slots, slots_match
from src.answer import generate
from src.config import DEPLOYED_CLASSIFIER, COMPARED_MODELS, MODELS
from src.entities import Gazetteer
from src.graph import Graph
from src.pipeline import Assistant
from src.templates import TEMPLATES


def run_item(graph, gaz, item, classifier):
    bot = Assistant(graph, gaz, classifier=classifier, log=False)
    turns = [bot.handle(t, []) for t in item["turns"]]
    return turns


def stage_of_failure(rec):
    if not rec["kind_ok"] and rec["expected_kind"] == "oos":
        return "intent"
    if not rec["intent_ok"]:
        return "intent"
    if not rec["slots_ok"]:
        return "entity"
    if not rec["question_ok"] or not rec["rows_ok"]:
        return "query"
    return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tag", default="run1")
    parser.add_argument("--classifier", default=DEPLOYED_CLASSIFIER)
    parser.add_argument("--models", nargs="*", default=COMPARED_MODELS)
    parser.add_argument("--styles", nargs="*", default=["zero_shot", "few_shot"])
    parser.add_argument("--sleep", type=float, default=1.0)
    args = parser.parse_args()
    graph = Graph()
    gaz = Gazetteer.from_graph(graph)
    items = load_json("qa_test_set.json")
    pipeline_recs, answer_recs = [], []
    for item in items:
        exp = item["expected"]
        turns = run_item(graph, gaz, item, args.classifier)
        for t in turns:
            stop_if_daily_limit((t.get("classifier") or {}).get("llm_error"))
        last = turns[-1]
        exp_slots = resolve_expected_slots(gaz, exp.get("slots", {})) if exp.get("slots") is not None else {}
        rec = {
            "id": item["id"], "category": item["category"], "turns": " || ".join(item["turns"]),
            "expected_kind": exp["kind"], "kind": last.get("kind"), "kind_ok": last.get("kind") == exp["kind"],
            "expected_intent": exp.get("intent"), "intent": last.get("intent"), "intent_ok": last.get("intent") == exp.get("intent"),
            "expected_question": exp.get("question_id"), "question_id": last.get("question_id"),
            "question_ok": exp.get("question_id") is None or last.get("question_id") == exp.get("question_id"),
            "slots_ok": slots_match(exp_slots, last.get("slots") or {}) if exp.get("slots") is not None else True,
            "first_kind_ok": (turns[0].get("kind") == exp["first_kind"]) if exp.get("first_kind") else None,
            "rows_ok": True,
        }
        gold = []
        if exp.get("question_id"):
            gold = gold_rows(graph, exp["question_id"], exp_slots)
            if exp["kind"] == "answer":
                rec["rows_ok"] = (last.get("rows") or []) == gold
            else:
                rec["rows_ok"] = not gold and not last.get("rows")
        rec["gold_rows"] = gold[:5]
        rec["failure_stage"] = stage_of_failure(rec)
        pipeline_recs.append(rec)
        print(item["id"], "kind", rec["kind"], "intent_ok", rec["intent_ok"], "q_ok", rec["question_ok"], "slots_ok", rec["slots_ok"], "rows_ok", rec["rows_ok"])
        if last.get("kind") != "answer":
            continue
        text = last.get("resumed_from") or last["user"]
        rows = last["rows"]
        scope = TEMPLATES[last["question_id"]]["scope"]
        for model in args.models:
            for style in args.styles:
                out = generate(model, text, last["intent"], last["entities"], scope, rows, style)
                stop_if_daily_limit(out.get("detail"))
                corr = correctness(out["text"], gold, exp.get("answer_keys"), exp.get("rows_used")) if out["ok"] else None
                faith = faithfulness(out["text"], rows, text, last["entities"], gaz, scope) if out["ok"] else {"faithful": None, "extra_numbers": [], "extra_names": []}
                stage = rec["failure_stage"]
                if stage is None and out["ok"]:
                    if faith["faithful"] is False:
                        stage = "hallucination"
                    elif corr is False:
                        stage = "model misread rows"
                answer_recs.append({
                    "id": item["id"], "category": item["category"], "model": model, "style": style, "question": text,
                    "answer": out["text"], "ok": out["ok"], "error": out.get("detail"), "correct": corr,
                    "faithful": faith["faithful"], "extra_numbers": faith["extra_numbers"], "extra_names": faith["extra_names"],
                    "latency_s": out["latency_s"], "input_tokens": out["input_tokens"], "output_tokens": out["output_tokens"],
                    "failure_stage": stage, "rows": rows,
                })
                time.sleep(args.sleep)
    pdf = pd.DataFrame(pipeline_recs)
    adf = pd.DataFrame(answer_recs)
    pdf.to_csv(RESULTS / f"qa_pipeline_{args.tag}.csv", index=False)
    adf.to_csv(RESULTS / f"qa_answers_{args.tag}.csv", index=False)
    oos = pdf[pdf["expected_kind"] == "oos"]
    in_domain = pdf[pdf["expected_kind"] != "oos"]
    pipe_summary = {
        "tag": args.tag, "items": len(pdf), "intent_acc": round(pdf["intent_ok"].mean(), 4),
        "template_acc": round(pdf["question_ok"].mean(), 4), "entity_acc": round(pdf["slots_ok"].mean(), 4),
        "retrieval_acc": round(pdf["rows_ok"].mean(), 4), "oos_refusal_rate": round(oos["kind_ok"].mean(), 4) if len(oos) else None,
        "false_refusals": int((in_domain["kind"] == "oos").sum()),
        "empty_handled": round(pdf[pdf["expected_kind"] == "no_data"]["kind_ok"].mean(), 4),
        "clarification_asked": round(pdf["first_kind_ok"].dropna().mean(), 4) if pdf["first_kind_ok"].notna().any() else None,
    }
    print("\nPipeline:", pipe_summary)
    out = RESULTS / "qa_pipeline_summary.csv"
    prev = pd.read_csv(out) if out.exists() else pd.DataFrame()
    pd.concat([prev, pd.DataFrame([pipe_summary])], ignore_index=True).to_csv(out, index=False)
    if len(adf):
        ok = adf[adf["ok"]]
        metrics = ok.groupby(["model", "style"]).agg(
            answers=("id", "count"),
            correctness=("correct", lambda s: round(s.dropna().astype(float).mean(), 4)),
            faithfulness=("faithful", lambda s: round(s.dropna().astype(float).mean(), 4)),
            mean_latency_s=("latency_s", lambda s: round(s.mean(), 3)),
            mean_input_tokens=("input_tokens", lambda s: round(s.mean(), 1)),
            mean_output_tokens=("output_tokens", lambda s: round(s.mean(), 1)),
        ).reset_index()
        failed = adf.groupby(["model", "style"])["ok"].apply(lambda s: int((~s).sum())).reset_index(name="api_failures")
        metrics = metrics.merge(failed, on=["model", "style"], how="right")
        metrics["oos_refusal_rate"] = pipe_summary["oos_refusal_rate"]
        metrics.insert(0, "tag", args.tag)
        print("\nLLM comparison:\n", metrics.to_string(index=False))
        out = RESULTS / "llm_metrics.csv"
        prev = pd.read_csv(out) if out.exists() else pd.DataFrame()
        pd.concat([prev, metrics], ignore_index=True).to_csv(out, index=False)
        errors = pd.concat([
            pdf[pdf["failure_stage"].notna()][["id", "category", "turns", "failure_stage", "expected_intent", "intent", "expected_question", "question_id"]].assign(model="(pipeline)"),
            adf[adf["failure_stage"].isin(["hallucination", "model misread rows"])][["id", "category", "model", "style", "question", "answer", "failure_stage", "extra_numbers", "extra_names"]],
        ], ignore_index=True)
        errors.to_csv(RESULTS / f"errors_{args.tag}.csv", index=False)
        print("\nFailures by stage:\n", errors["failure_stage"].value_counts().to_string())
    graph.close()


if __name__ == "__main__":
    main()
