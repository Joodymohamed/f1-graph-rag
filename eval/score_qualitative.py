import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

from eval.common import RESULTS


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tag", default="final")
    args = parser.parse_args()
    df = pd.read_csv(RESULTS / f"qualitative_sheet_{args.tag}.csv")
    for c in ("fluency_rater1", "fluency_rater2", "causal_language_rater"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["fluency_mean"] = df[["fluency_rater1", "fluency_rater2"]].mean(axis=1)
    agreement = (df["fluency_rater1"] - df["fluency_rater2"]).abs().le(1).mean()
    by_model = df.groupby("model").agg(items=("item_id", "count"), fluency_r1=("fluency_rater1", "mean"),
                                       fluency_r2=("fluency_rater2", "mean"), fluency_mean=("fluency_mean", "mean"),
                                       causal_rate=("causal_language_rater", "mean")).round(3)
    by_intent = df.groupby(["intent", "model"])["fluency_mean"].mean().unstack().round(2)
    print(by_model.to_string())
    print(f"\nRater agreement (|difference| <= 1): {agreement:.2%}\n")
    print(by_intent.to_string())
    by_model.to_csv(RESULTS / f"qualitative_summary_{args.tag}.csv")


if __name__ == "__main__":
    main()
