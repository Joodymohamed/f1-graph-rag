import json
import math

import numpy as np
import pandas as pd

from src.config import ARTIFACTS, TRAIN_YEARS

FIELDS = {
    "grid": {"label": "Starting grid position", "unit": "slot", "type": "int", "help": "Official starting slot after penalties. 0 = pit-lane start."},
    "qualifying_position": {"label": "Qualifying position", "unit": "position", "type": "int", "help": "Final qualifying classification before penalties.", "na": "no_qualifying"},
    "q1_gap_pct": {"label": "Q1 gap to fastest", "unit": "%", "type": "float", "help": "Driver's best Q1 time vs the fastest Q1 time of the session, in percent. Values above the training 99th percentile are capped.", "na": "no_q1_time"},
    "q2_recorded": {"label": "Reached Q2", "unit": "", "type": "bool", "help": "Set a Q2 time."},
    "q3_recorded": {"label": "Reached Q3", "unit": "", "type": "bool", "help": "Set a Q3 time."},
    "driver_position_before": {"label": "Driver championship position before the race", "unit": "position", "type": "int", "help": "Standing after the previous round of the same season.", "na": "first_round"},
    "driver_points_share": {"label": "Driver points share before the race", "unit": "0-1", "type": "float", "help": "Driver's points divided by the championship leader's points before this race.", "na": "first_round"},
    "constructor_position_before": {"label": "Constructor championship position before the race", "unit": "position", "type": "int", "help": "Team standing after the previous round.", "na": "first_round"},
    "constructor_points_share": {"label": "Constructor points share before the race", "unit": "0-1", "type": "float", "help": "Team points divided by the leading team's points before this race.", "na": "first_round"},
    "driver_podium_last5": {"label": "Driver podium rate, last 5 starts", "unit": "0-1", "type": "float", "help": "Share of the driver's previous (up to) 5 starts that ended on the podium.", "na": "driver_debut"},
    "driver_avg_finish_last5": {"label": "Driver average finish, last 5 starts", "unit": "position", "type": "float", "help": "Average finishing position over the previous (up to) 5 starts.", "na": "driver_debut"},
    "constructor_podium_last5": {"label": "Constructor podium rate, last 5 races", "unit": "0-1", "type": "float", "help": "Average podium rate of the team's cars over its previous 5 races.", "na": "constructor_debut"},
    "career_starts": {"label": "Career starts before this race", "unit": "starts", "type": "int", "help": "Number of earlier Grand Prix starts."},
}

NA_FLAGS = {
    "no_qualifying": "No qualifying result recorded for this race",
    "no_q1_time": "No Q1 time recorded",
    "first_round": "First round of the season (no standings yet)",
    "driver_debut": "Driver's first start (no form history)",
    "constructor_debut": "Constructor's first race (no form history)",
}

READABLE = {
    "grid": "starting grid position", "grid_zero_start": "pit-lane start flag", "qualifying_position": "qualifying position",
    "q1_gap_pct": "Q1 gap to the fastest time (%)", "q2_recorded": "reached Q2", "q3_recorded": "reached Q3",
    "grid_penalty": "grid change vs qualifying (penalties)", "qualifying_missing": "qualifying result missing flag",
    "qual_time_missing": "Q1 time missing flag", "driver_position_before": "driver championship position before the race",
    "driver_points_share": "driver points share of the leader", "constructor_position_before": "constructor championship position before the race",
    "constructor_points_share": "constructor points share of the leader", "driver_standing_missing": "no driver standings yet flag",
    "constructor_standing_missing": "no constructor standings yet flag", "driver_podium_last5": "driver podium rate in last 5 starts",
    "driver_avg_finish_last5": "driver average finish in last 5 starts", "constructor_podium_last5": "constructor podium rate in last 5 races",
    "career_starts": "career starts", "driver_form_missing": "no driver form history flag", "constructor_form_missing": "no constructor form history flag",
}


def _nan(v):
    return v is None or (isinstance(v, float) and math.isnan(v))


class PodiumModel:
    def __init__(self, artifacts=ARTIFACTS):
        meta = json.loads((artifacts / "preprocessing.json").read_text())
        self.features = meta["features"]
        self.medians = np.array(meta["imputer_medians"], dtype=float)
        self.mean = np.array(meta["scaler_mean"], dtype=float)
        self.scale = np.array(meta["scaler_scale"], dtype=float)
        self.cap = meta["q1_gap_cap"]
        self.threshold = meta["threshold"]
        self.meta = meta
        weights = np.load(artifacts / "nn1_weights.npz")
        self.weights = [weights[f"arr_{i}"] for i in range(len(weights.files))]
        self.ranges = json.loads((artifacts / "feature_ranges.json").read_text())
        self.background = pd.read_csv(artifacts / "shap_background_scaled.csv")[self.features].values
        self.lime_train = pd.read_csv(artifacts / "lime_training_imputed.csv")[self.features].values
        self.global_shap = pd.read_csv(artifacts / "shap_global_importance.csv")
        lookup_path = artifacts / "feature_lookup.csv"
        self.lookup = pd.read_csv(lookup_path) if lookup_path.exists() else None
        self._shap = None
        self._lime = None

    def forward_scaled(self, x):
        h = np.asarray(x, dtype=np.float64)
        layers = len(self.weights) // 2
        for i in range(layers):
            h = h @ self.weights[2 * i] + self.weights[2 * i + 1]
            h = np.maximum(h, 0) if i < layers - 1 else 1.0 / (1.0 + np.exp(-h))
        return h.ravel()

    def complete_row(self, values):
        row = {f: values.get(f, np.nan) for f in self.features}
        row = {k: (np.nan if _nan(v) else float(v)) for k, v in row.items()}
        row["grid_zero_start"] = float(row["grid"] == 0) if not _nan(row["grid"]) else np.nan
        row["qualifying_missing"] = float(_nan(row["qualifying_position"]))
        row["qual_time_missing"] = float(_nan(row["q1_gap_pct"]))
        row["driver_standing_missing"] = float(_nan(row["driver_position_before"]))
        row["constructor_standing_missing"] = float(_nan(row["constructor_position_before"]))
        row["driver_form_missing"] = float(_nan(row["driver_podium_last5"]))
        row["constructor_form_missing"] = float(_nan(row["constructor_podium_last5"]))
        if not _nan(row["grid"]) and not _nan(row["qualifying_position"]) and row["grid"] > 0:
            row["grid_penalty"] = row["grid"] - row["qualifying_position"]
        else:
            row["grid_penalty"] = np.nan
        for flag in ("q2_recorded", "q3_recorded"):
            row[flag] = 0.0 if _nan(row[flag]) else row[flag]
        if not _nan(row["q1_gap_pct"]):
            row["q1_gap_pct"] = min(row["q1_gap_pct"], self.cap)
        return row

    def transform(self, row):
        raw = np.array([row[f] for f in self.features], dtype=float)
        imputed = np.where(np.isnan(raw), self.medians, raw)
        scaled = (imputed - self.mean) / self.scale
        return imputed, scaled

    def predict(self, values):
        row = self.complete_row(values)
        imputed, scaled = self.transform(row)
        prob = float(self.forward_scaled(scaled.reshape(1, -1))[0])
        return {
            "row": row,
            "imputed": imputed,
            "scaled": scaled,
            "probability": prob,
            "predicted_class": int(prob >= self.threshold),
            "prediction": "Podium" if prob >= self.threshold else "Not podium",
            "threshold": self.threshold,
        }

    def shap_local(self, scaled):
        import shap
        if self._shap is None:
            masker = shap.maskers.Independent(pd.DataFrame(self.background, columns=self.features))
            self._shap = shap.Explainer(lambda x: self.forward_scaled(x), masker, algorithm="permutation")
        exp = self._shap(pd.DataFrame(scaled.reshape(1, -1), columns=self.features), max_evals=2 * len(self.features) + 1)
        values = exp.values[0]
        base = float(np.ravel(exp.base_values)[0])
        return {"base_value": base, "contributions": dict(zip(self.features, [float(v) for v in values]))}

    def lime_local(self, imputed, num_features=10):
        from lime.lime_tabular import LimeTabularExplainer
        if self._lime is None:
            self._lime = LimeTabularExplainer(self.lime_train, feature_names=self.features, class_names=["Not Podium", "Podium"],
                                              mode="classification", discretize_continuous=True, random_state=42)

        def proba(x):
            p = self.forward_scaled((np.asarray(x, dtype=float) - self.mean) / self.scale)
            return np.column_stack([1 - p, p])

        exp = self._lime.explain_instance(imputed, proba, labels=[1], num_features=num_features)
        return exp.as_list(label=1)

    def lookup_row(self, race_id, driver_id):
        if self.lookup is None:
            return None
        hit = self.lookup[(self.lookup["raceId"] == race_id) & (self.lookup["driverId"] == driver_id)]
        if hit.empty:
            return None
        return hit.iloc[0].to_dict()

    def defaults(self):
        out = {}
        for f in FIELDS:
            i = self.features.index(f)
            v = float(self.medians[i])
            out[f] = int(round(v)) if FIELDS[f]["type"] in ("int", "bool") else round(v, 3)
        return out

    def bounds(self, field):
        r = self.ranges[field]
        lo, hi = r["min"], r["max"]
        if field == "q1_gap_pct":
            hi = max(hi, r.get("raw_max", hi))
        if field in ("driver_points_share", "constructor_points_share", "driver_podium_last5", "constructor_podium_last5"):
            lo, hi = 0.0, 1.0
        return lo, hi

    def validate(self, values, na):
        errors = []
        clean = {}
        for field, spec in FIELDS.items():
            flag = spec.get("na")
            v = values.get(field)
            if flag and na.get(flag):
                clean[field] = np.nan
                continue
            if spec["type"] == "bool":
                clean[field] = 1.0 if v else 0.0
                continue
            if _nan(v) or v == "":
                errors.append(f"{spec['label']} is missing. Enter a value or tick the matching 'not applicable' box.")
                continue
            try:
                num = float(v)
            except (TypeError, ValueError):
                errors.append(f"{spec['label']} must be a number.")
                continue
            if spec["type"] == "int" and not float(num).is_integer():
                errors.append(f"{spec['label']} must be a whole number.")
                continue
            lo, hi = self.bounds(field)
            if num < lo or num > hi:
                errors.append(f"{spec['label']} must be between {lo:g} and {hi:g} (range seen in the 2003-2024 modelling data); got {num:g}.")
                continue
            clean[field] = num
        if na.get("no_qualifying"):
            clean["q1_gap_pct"] = np.nan
            clean["q2_recorded"] = 0.0
            clean["q3_recorded"] = 0.0
        if not _nan(clean.get("q3_recorded")) and clean.get("q3_recorded") == 1.0 and clean.get("q2_recorded") == 0.0:
            errors.append("Reaching Q3 requires reaching Q2.")
        return clean, errors


def season_note(year):
    if year is None:
        return None
    if year < 2003:
        return f"{year} is before the model's 2003-2024 data period (qualifying data is incomplete before 2003), so treat this prediction with extra caution."
    if TRAIN_YEARS[0] <= year <= TRAIN_YEARS[1]:
        return f"The model was trained on {TRAIN_YEARS[0]}-{TRAIN_YEARS[1]} races, so it has already seen the result of this {year} race; this is not an out-of-sample prediction."
    if year > 2024:
        return f"{year} is after the dataset ends (2024); features must be entered manually."
    return None


def top_contributions(contribs, k=3):
    items = sorted(contribs.items(), key=lambda kv: kv[1], reverse=True)
    pos = [(f, v) for f, v in items if v > 0][:k]
    neg = [(f, v) for f, v in sorted(contribs.items(), key=lambda kv: kv[1]) if v < 0][:k]
    return pos, neg
