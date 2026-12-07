import argparse
import csv
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix

from eval.common import RESULTS, stop_if_daily_limit
from src import llm_classifier, rule_classifier
from src.config import EVAL_DIR, INTENT_MODEL
from src.entities import Gazetteer, extract, summary
from src.graph import Graph
from src.intents import LABELS
from src.llm_client import LLMError

PRED_LABELS = LABELS + ["rephrase"]


def plot_cm(cm, labels, title, path):
    fig, ax = plt.subplots(figsize=(10, 8))
    im = ax.imshow(cm, cmap="Blues")
    ax.set_xticks(range(len(labels)))
    ax.set_yticks(range(len(labels)))
    ax.set_xticklabels(labels, rotation=60, ha="right", fontsize=8)
    ax.set_yticklabels(labels, fontsize=8)
    for i in range(cm.shape[0]):
        for j in range(cm.shape[1]):
            if cm[i, j]:
                ax.text(j, i, cm[i, j], ha="center", va="center", color="white" if cm[i, j] > cm.max() / 2 else "black", fontsize=8)
    ax.set_xlabel("Predicted")
    ax.set_ylabel("True")
    ax.set_title(title)
    fig.colorbar(im)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tag", default="run1")
    parser.add_argument("--skip-llm", action="store_true")
    parser.add_argument("--model", default=INTENT_MODEL)
    parser.add_argument("--file", default="intent_test_set.csv")
    args = parser.parse_args()
    rows = list(csv.DictReader(open(EVAL_DIR / args.file, encoding="utf-8")))
    graph = Graph()
    gaz = Gazetteer.from_graph(graph)
    records = []
    for r in rows:
        ex = extract(r["text"], gaz)
        rule = rule_classifier.classify(r["text"], summary(ex))["label"]
        llm, raw, latency = None, None, None
        if not args.skip_llm:
            try:
                out = llm_classifier.classify(r["text"], model_id=args.model)
                llm = out["label"] or "rephrase"
                raw, latency = out["raw"], out["latency_s"]
            except LLMError as exc:
                stop_if_daily_limit(str(exc))
                llm, raw = "rephrase", f"API error: {exc}"
            time.sleep(2.1)
        records.append({"id": r["id"], "text": r["text"], "true": r["label"], "rule": rule, "llm": llm, "llm_raw": raw, "llm_latency_s": latency})
    df = pd.DataFrame(records)
    df.to_csv(RESULTS / f"intent_predictions_{args.tag}.csv", index=False)
    summary_rows = []
    for method in ["rule"] + ([] if args.skip_llm else ["llm"]):
        acc = accuracy_score(df["true"], df[method])
        cm = confusion_matrix(df["true"], df[method], labels=PRED_LABELS)
        pd.DataFrame(cm, index=PRED_LABELS, columns=PRED_LABELS).to_csv(RESULTS / f"intent_confusion_{method}_{args.tag}.csv")
        plot_cm(cm, PRED_LABELS, f"{method} intent classifier — accuracy {acc:.3f}", RESULTS / f"intent_confusion_{method}_{args.tag}.png")
        report = classification_report(df["true"], df[method], labels=LABELS, zero_division=0)
        (RESULTS / f"intent_report_{method}_{args.tag}.txt").write_text(report)
        rephrase = int((df[method] == "rephrase").sum())
        summary_rows.append({"tag": args.tag, "file": args.file, "method": method, "accuracy": round(acc, 4), "n": len(df), "rephrase_requests": rephrase,
                             "mean_latency_s": round(df["llm_latency_s"].dropna().mean(), 3) if method == "llm" else 0.0})
        print(f"\n{method.upper()} accuracy: {acc:.4f}  (rephrase requests: {rephrase})")
        print(report)
        wrong = df[df[method] != df["true"]][["id", "text", "true", method]]
        if len(wrong):
            print("Misclassified:")
            print(wrong.to_string(index=False))
    out = RESULTS / "intent_summary.csv"
    prev = pd.read_csv(out) if out.exists() else pd.DataFrame()
    pd.concat([prev, pd.DataFrame(summary_rows)], ignore_index=True).to_csv(out, index=False)
    graph.close()


if __name__ == "__main__":
    main()
