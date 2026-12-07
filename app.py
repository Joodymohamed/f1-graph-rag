import math

import pandas as pd
import streamlit as st

from src.config import ARTIFACTS, DEFAULT_PROMPT_STYLE, DEPLOYED_CLASSIFIER, MODELS
from src.entities import Gazetteer
from src.explain import build_context, explain
from src.graph import Graph
from src.llm_client import has_key
from src.logger import log_turn
from src.pipeline import Assistant
from src.prediction import FIELDS, NA_FLAGS, READABLE, PodiumModel, season_note
from src.templates import NON_STARTS, PREDICTION_FACTS
from src.viz import draw, lime_bar, shap_bar, tables

st.set_page_config(page_title="Pit Wall — F1 Graph-RAG Assistant", page_icon=":material/sports_motorsports:", layout="wide")


@st.cache_resource
def load_graph():
    return Graph()


@st.cache_resource
def load_gazetteer(_graph):
    return Gazetteer.from_graph(_graph)


@st.cache_resource
def load_model():
    try:
        return PodiumModel(ARTIFACTS), None
    except Exception as exc:
        return None, str(exc)


graph = load_graph()
gaz = load_gazetteer(graph)
model, model_error = load_model()

ss = st.session_state
ss.setdefault("assistant", Assistant(graph, gaz, classifier=DEPLOYED_CLASSIFIER, prompt_style=DEFAULT_PROMPT_STYLE))
ss.setdefault("history", [])
ss.setdefault("view_radio", "Chat")
if ss.pop("goto_prediction", False):
    ss["view_radio"] = "Prediction"
ss.setdefault("form_version", 0)
ss.setdefault("prefill", None)
ss.setdefault("pred_result", None)

model_ids = list(MODELS.keys())

with st.sidebar:
    st.title(":material/sports_motorsports: Pit Wall")
    st.caption("Graph-RAG Formula 1 assistant · Neo4j knowledge graph + podium model")
    view = st.radio("View", ["Chat", "Prediction"], key="view_radio")
    st.subheader("Models to compare")
    model_a = st.selectbox("Model A", model_ids, index=0)
    model_b = st.selectbox("Model B", model_ids, index=1)
    for m in {model_a, model_b}:
        if not has_key(m):
            st.warning(f"No API key for {m}: answers will fall back to the retrieved results.")
    ss.assistant.prompt_style = st.selectbox("Prompt style", ["few_shot", "zero_shot"], index=0 if DEFAULT_PROMPT_STYLE == "few_shot" else 1)
    ss.assistant.classifier = st.selectbox("Intent classifier", ["llm", "rule"], index=0 if DEPLOYED_CLASSIFIER == "llm" else 1)
    st.subheader("Entity cache")
    cache = ss.assistant.cache_view()
    shown = {k: v for k, v in cache.items() if v is not None}
    if shown:
        st.table(pd.DataFrame({"slot": list(shown.keys()), "value": [str(v) for v in shown.values()]}))
    else:
        st.caption("Empty — ask a question to fill it.")
    if ss.assistant.pending:
        st.info("Waiting for your answer to a clarifying question.")
    if st.button("Reset conversation"):
        ss.assistant = Assistant(graph, gaz, classifier=ss.assistant.classifier, prompt_style=ss.assistant.prompt_style)
        ss.history = []
        st.rerun()


def render_trace(turn):
    with st.expander("Retrieval trace", expanded=False):
        cls = turn.get("classifier", {})
        c1, c2 = st.columns(2)
        c1.markdown(f"**Detected intent:** `{turn.get('intent')}`  \n**Classifier:** {cls.get('source')}  \n**Follow-up:** {turn.get('follow_up')}")
        c2.markdown(f"**Question type (template):** `{turn.get('question_id')}`  \n{turn.get('template_question', '')}")
        st.markdown("**Extracted entities**")
        st.json(turn.get("entities", {}))
        st.markdown("**Cypher query**")
        st.code(turn.get("cypher", ""), language="cypher")
        st.markdown("**Parameters**")
        st.json(turn.get("params", {}))
        st.markdown("**Raw results**")
        rows = turn.get("rows") or []
        if rows:
            st.dataframe(pd.DataFrame(rows), use_container_width=True)
        else:
            st.caption("No rows returned.")
        if turn.get("graphical") and turn.get("subgraph"):
            sub = turn["subgraph"]
            node_df, edge_df, patterns, instances = tables(sub)
            st.markdown("**Subgraph**")
            st.pyplot(draw(sub))
            t1, t2, t3 = st.tabs(["Nodes", "Edges", "Relationship statements"])
            t1.dataframe(node_df, use_container_width=True)
            t2.dataframe(edge_df, use_container_width=True)
            t3.markdown("**Patterns**\n" + "\n".join(f"- `{p}`" for p in patterns))
            t3.markdown("**Instances**\n" + "\n".join(f"- `{i}`" for i in instances))
        elif rows and len(rows) == 1 and not turn.get("graphical"):
            st.caption("Aggregate result (a count, total or average), so it is shown as values rather than a subgraph.")


def render_turn(turn, idx):
    with st.chat_message("user"):
        st.markdown(turn["user"])
    with st.chat_message("assistant"):
        kind = turn.get("kind")
        if kind == "answer":
            cols = st.columns(len(turn["answers"]))
            for col, (m, ans) in zip(cols, turn["answers"].items()):
                with col:
                    st.markdown(f"**{m}** · `{MODELS[m]['model']}`")
                    if not ans["ok"]:
                        st.error("API connection error")
                    st.markdown(ans["text"])
                    if ans.get("latency_s") is not None:
                        st.caption(f"{ans['latency_s']} s · {ans.get('input_tokens')} in / {ans.get('output_tokens')} out tokens")
            render_trace(turn)
        elif kind == "no_data":
            st.markdown(turn["message"])
            if turn.get("cypher"):
                render_trace(turn)
        elif kind == "prediction":
            st.markdown(turn["message"])
            st.json(turn.get("entities", {}))
            if st.button("Open prediction view", key=f"open_pred_{idx}"):
                ss.prefill = turn["prefill"]
                ss.pred_result = None
                ss.goto_prediction = True
                st.rerun()
        else:
            st.markdown(turn.get("message", ""))


def chat_view():
    st.header("Ask about Formula 1")
    st.caption("Grounded in the Neo4j knowledge graph (Grand Prix results, qualifying, pit stops, 1950-2024). Follow-ups like “And in 2020?” reuse the entity cache.")
    for i, turn in enumerate(ss.history):
        render_turn(turn, i)
    message = st.chat_input("e.g. How many wins did Hamilton have at Silverstone before 2020?")
    if message:
        turn = ss.assistant.handle(message, [model_a, model_b] if model_a != model_b else [model_a])
        ss.history.append(turn)
        if turn.get("kind") == "prediction":
            ss.prefill = turn["prefill"]
            ss.goto_prediction = True
            ss.pred_result = None
        st.rerun()


def nan(v):
    return v is None or (isinstance(v, float) and math.isnan(v))


def build_prefill(prefill):
    values, sources, na = {}, {}, {k: False for k in NA_FLAGS}
    defaults = model.defaults()
    row = model.lookup_row(prefill.get("race_id"), prefill.get("driver_id")) if prefill.get("race_id") else None
    for f in FIELDS:
        if prefill.get(f) is not None:
            values[f], sources[f] = prefill[f], "message"
        else:
            values[f], sources[f] = defaults[f], "default"
    if sources["qualifying_position"] == "default" and sources["grid"] == "message" and values["grid"] > 0:
        values["qualifying_position"] = values["grid"]
    if sources["grid"] == "default" and sources["qualifying_position"] == "message":
        values["grid"] = values["qualifying_position"]
    if sources["q2_recorded"] == "default" and sources["q3_recorded"] == "default" and "message" in (sources["grid"], sources["qualifying_position"]):
        q = values["qualifying_position"]
        values["q3_recorded"] = 1 if q <= 10 else 0
        values["q2_recorded"] = 1 if q <= 15 else 0
    return values, sources, na, row


def graph_facts(driver_id, race_id, constructor_id):
    race = next((r for r in gaz.races if r["raceId"] == race_id), None)
    if not race:
        return None
    params = {"driver_id": driver_id, "circuit_id": race["circuitId"], "race_date": race["date"], "year": race["year"],
              "constructor_id": constructor_id, "non_starts": NON_STARTS}
    facts = {}
    for name, cypher in PREDICTION_FACTS.items():
        if name == "pre_race_constructor_reliability" and constructor_id is None:
            continue
        try:
            rows = graph.run(cypher, params)
        except Exception:
            rows = []
        if rows:
            facts[name] = rows[0]
    return facts


def prediction_view():
    st.header("Podium prediction explainer")
    if model is None:
        st.error(f"Model artifacts not found in {ARTIFACTS}. Run the export cell from the Milestone 1 notebook first. ({model_error})")
        return
    st.caption(f"Saved Milestone 1 model: {model.meta['model_name']} (hidden layers {model.meta['hidden_layers']}), "
               f"trained on {model.meta['train_years'][0]}-{model.meta['train_years'][1]}, threshold {model.threshold:.2f}. Nothing is refitted here.")
    prefill = ss.prefill or {}
    drivers = sorted(gaz.drivers.values(), key=lambda d: (-(d.get("last_year") or 0), d["surname"]))
    driver_ids = [d["driverId"] for d in drivers]
    d_index = driver_ids.index(prefill["driver_id"]) if prefill.get("driver_id") in driver_ids else 0
    c1, c2 = st.columns(2)
    driver_id = c1.selectbox("Driver", driver_ids, index=d_index, format_func=gaz.driver_label)
    races = sorted(gaz.races, key=lambda r: (-r["year"], -r["round"]))
    race_opts = [None] + [r["raceId"] for r in races]
    r_index = race_opts.index(prefill.get("race_id")) if prefill.get("race_id") in race_opts else 0
    race_id = c2.selectbox("Race (optional — leave empty for a hypothetical race)", race_opts, index=r_index,
                           format_func=lambda r: "— hypothetical / not in dataset —" if r is None else gaz.race_label(r))
    key = (driver_id, race_id, tuple(sorted((k, v) for k, v in prefill.items() if k in FIELDS)))
    if ss.get("form_key") != key:
        values, sources, na, row = build_prefill({**prefill, "driver_id": driver_id, "race_id": race_id})
        ss.form_values, ss.form_sources, ss.form_na, ss.form_row = values, sources, na, row
        ss.form_key = key
        ss.pred_result = None
        ss.form_version += 1
        ss.form_initial = {f: ("" if values[f] is None else (bool(values[f]) if FIELDS[f]["type"] == "bool" else str(values[f]))) for f in FIELDS}
    ver = ss.form_version
    year = next((r["year"] for r in gaz.races if r["raceId"] == race_id), prefill.get("year"))
    note = season_note(year)
    if note:
        st.warning(note)
    st.markdown("Fields taken from your message are shown normally. Fields in :gray[grey] use default values (training medians); when only the grid or only the qualifying position is given, the other one defaults to the same position (no penalty assumed) and Q2/Q3 follow from it. Change any value before pressing Predict.")
    with st.form("features"):
        cols = st.columns(3)
        values = {}
        for i, (f, spec) in enumerate(FIELDS.items()):
            src = ss.form_sources.get(f)
            label = f"{spec['label']}" + (f" ({spec['unit']})" if spec["unit"] else "")
            label = f":gray[{label} · default]" if src == "default" else (f"{label} · from {src}" if src else label)
            col = cols[i % 3]
            if spec["type"] == "bool":
                values[f] = col.checkbox(label, value=bool(ss.form_initial[f]), key=f"in_{f}_{ver}", help=spec["help"])
            else:
                lo, hi = model.bounds(f)
                values[f] = col.text_input(label, value=ss.form_initial[f], key=f"in_{f}_{ver}", help=f"{spec['help']} Valid range: {lo:g}-{hi:g}.",
                                           placeholder=f"{lo:g} – {hi:g}")
        st.markdown("**Not applicable (leave the related fields empty)**")
        na_cols = st.columns(len(NA_FLAGS))
        na = {flag: na_cols[i].checkbox(text, value=bool(ss.form_na.get(flag)), key=f"na_{flag}_{ver}") for i, (flag, text) in enumerate(NA_FLAGS.items())}
        explain_model = st.selectbox("Explanation model", model_ids, index=0)
        submitted = st.form_submit_button("Predict", type="primary")
    if submitted:
        clean, errors = model.validate(values, na)
        if errors:
            for e in errors:
                st.error(e)
            st.info("No probability is returned until every value is valid.")
            ss.pred_result = None
        else:
            result = model.predict(clean)
            shap_out = model.shap_local(result["scaled"])
            try:
                lime_list = model.lime_local(result["imputed"])
            except Exception:
                lime_list = []
            row = ss.form_row
            constructor_id = int(row["constructorId"]) if row is not None and not nan(row.get("constructorId")) else None
            facts = graph_facts(driver_id, race_id, constructor_id) if race_id else None
            actual = None
            if row is not None and not nan(row.get("positionOrder")):
                actual = f"P{int(row['positionOrder'])} ({'podium' if int(row['podium']) == 1 else 'no podium'})"
            defaults_used = [f for f, s in ss.form_sources.items() if s == "default" and str(values.get(f)) == str(ss.form_initial.get(f))]
            ctx = build_context(gaz.driver_name(driver_id), gaz.race_label(race_id) if race_id else "hypothetical race",
                                result, shap_out, lime_list, model.global_shap, facts, defaults_used, actual)
            exp = explain(explain_model, ctx)
            ss.pred_result = {"result": result, "shap": shap_out, "lime": lime_list, "facts": facts, "actual": actual,
                              "explanation": exp, "context": ctx}
            log_turn({"kind": "prediction", "driver_id": driver_id, "race_id": race_id, "inputs": clean,
                      "probability": result["probability"], "predicted_class": result["predicted_class"],
                      "shap": shap_out, "lime": lime_list, "graph_facts": facts, "prompt": exp.get("messages"),
                      "answer": exp["text"], "model": explain_model, "latency_s": exp.get("latency_s"),
                      "input_tokens": exp.get("input_tokens"), "output_tokens": exp.get("output_tokens")})
    out = ss.pred_result
    if out:
        r = out["result"]
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Podium probability", f"{r['probability']:.1%}")
        m2.metric("Predicted class", r["prediction"])
        m3.metric("Threshold (Milestone 1)", f"{r['threshold']:.2f}")
        m4.metric("Actual finish", out["actual"] or "unknown")
        left, right = st.columns(2)
        with left:
            tab1, tab2 = st.tabs(["SHAP (local)", "LIME (local)"])
            tab1.pyplot(shap_bar(out["shap"]["contributions"], READABLE))
            tab1.caption(f"Base value (average model output): {out['shap']['base_value']:.3f}")
            if out["lime"]:
                tab2.pyplot(lime_bar(out["lime"]))
            else:
                tab2.caption("LIME not available.")
        with right:
            st.subheader("Explanation")
            exp = out["explanation"]
            st.caption(f"Model: {exp['model']}")
            if not exp["ok"]:
                st.error("API connection error")
            st.markdown(exp["text"])
            st.caption("Contributions show what the model relies on for this prediction; they are not causes of a podium.")
            if out["facts"]:
                with st.expander("Pre-race graph facts used (races strictly before this race)"):
                    st.json(out["facts"])


if view == "Chat":
    chat_view()
else:
    prediction_view()
