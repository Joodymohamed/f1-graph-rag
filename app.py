import html
import math
import re

import pandas as pd
import streamlit as st

from src.config import ARTIFACTS, DEFAULT_PROMPT_STYLE, DEPLOYED_CLASSIFIER, MODELS
from src.entities import Gazetteer
from src.explain import build_context, check_signs, explain
from src.graph import Graph
from src.llm_client import has_key
from src.logger import log_turn
from src.pipeline import Assistant
from src.prediction import FIELDS, NA_FLAGS, READABLE, PodiumModel, season_note
from src.templates import NON_STARTS, PREDICTION_FACTS
from src.livery import DRIVER_TEAM, badge, helmet_svg, sidebar_pattern
from src.suggest import suggestions
from src.viz import draw, lime_bar, shap_bar, tables, what_if_line

st.set_page_config(page_title="Pit Wall — F1 Graph-RAG Assistant", page_icon=":material/sports_motorsports:", layout="wide")

st.markdown("""
<style>
.chip {display:inline-block; padding:3px 11px; margin:3px 6px 3px 0; border-radius:999px;
       background:rgba(225,6,0,0.10); border:1px solid rgba(225,6,0,0.35); font-size:0.85rem;}
.chip b {opacity:0.7; font-weight:600; margin-right:4px;}
.model-tag {display:inline-block; padding:2px 10px; border-radius:6px; background:rgba(128,128,128,0.15);
            font-size:0.8rem; font-weight:600; margin-bottom:6px;}
.prob-wrap {margin:6px 0 2px 0;}
.prob-bar {position:relative; height:22px; border-radius:11px; background:rgba(128,128,128,0.22); overflow:visible;}
.prob-fill {height:100%; border-radius:11px;}
.prob-thr {position:absolute; top:-6px; bottom:-6px; width:3px; border-radius:2px; background:currentColor;}
.prob-scale {position:relative; height:18px; font-size:0.75rem; margin-top:6px;}
.prob-scale span {position:absolute; transform:translateX(-50%); white-space:nowrap; opacity:0.75;}
.prob-top {position:relative; height:20px; font-size:0.8rem; font-weight:700;}
.prob-top span {position:absolute; transform:translateX(-50%); white-space:nowrap;}
.finish {display:inline-block; padding:4px 12px; border-radius:8px; font-weight:600;}
.block-container {padding-top:2.2rem;}
div[data-testid="stButton"] button, div[data-testid="stFormSubmitButton"] button {border-radius:10px; transition:all .15s ease;}
div[data-testid="stButton"] button[kind="secondary"] {border:1px solid rgba(225,6,0,0.45); background:rgba(225,6,0,0.06);}
div[data-testid="stButton"] button[kind="secondary"]:hover {border-color:#E10600; background:rgba(225,6,0,0.16); color:#fff;}
section[data-testid="stSidebar"] div[data-testid="stButton"] button[kind="secondary"] {border-color:rgba(255,255,255,0.18); background:transparent;}
section[data-testid="stSidebar"] div[data-testid="stButton"] button[kind="secondary"]:hover {border-color:#E10600; background:rgba(225,6,0,0.12);}
.hero {border-radius:14px; padding:18px 22px; margin-bottom:6px;}
.hero .label {font-size:0.8rem; text-transform:uppercase; letter-spacing:0.08em; opacity:0.7;}
.hero .big {font-size:2.6rem; font-weight:800; line-height:1.1;}
.hero .cls {display:inline-block; margin-top:6px; padding:3px 12px; border-radius:999px; font-weight:700; font-size:0.9rem;}
.factor {display:inline-block; padding:3px 10px; margin:3px 6px 3px 0; border-radius:8px; font-size:0.82rem;}
.factor.up {background:rgba(46,139,87,0.18); border:1px solid rgba(46,139,87,0.5);}
.factor.down {background:rgba(225,6,0,0.12); border:1px solid rgba(225,6,0,0.45);}
.answers {display:grid; grid-template-columns:repeat(var(--n), minmax(0, 1fr)); gap:16px; align-items:stretch; margin-bottom:10px;}
.answer-card {border:1px solid rgba(128,128,128,0.32); border-radius:12px; padding:16px 18px; display:flex; flex-direction:column;}
.answer-card .body {flex:1; line-height:1.6; margin:8px 0 12px 0;}
.answer-card .meta {font-size:0.8rem; opacity:0.65;}
.answer-card .err {display:inline-block; font-size:0.8rem; padding:2px 8px; border-radius:6px; background:rgba(225,6,0,0.15); color:#ff6b6b;}
.ground {display:inline-block; font-size:0.78rem; padding:2px 9px; border-radius:6px; margin-left:6px;}
.ground.ok {background:rgba(46,204,113,0.15); color:#2ecc71; border:1px solid rgba(46,204,113,0.4);}
.ground.warn {background:rgba(255,170,0,0.14); color:#f0a500; border:1px solid rgba(255,170,0,0.45);}
.liveries {display:flex; flex-wrap:wrap; gap:10px; margin:0 0 10px 0;}
.livery {display:flex; align-items:center; gap:10px; padding:6px 14px 6px 10px; border-radius:10px; background:rgba(128,128,128,0.10);}
.livery-name {font-weight:700; font-size:0.92rem; line-height:1.2;}
.livery-sub {font-size:0.78rem; opacity:0.7;}
section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] {padding-top:0.4rem; padding-bottom:0.6rem;}
section[data-testid="stSidebar"] [data-testid="stSidebarHeader"] {height:2.2rem; min-height:2.2rem; padding-top:0.4rem; padding-bottom:0;}
section[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {gap:0.5rem;}
section[data-testid="stSidebar"] hr {margin:0.35rem 0;}
section[data-testid="stSidebar"] h1, section[data-testid="stSidebar"] h3 {padding:0.2rem 0;}
section[data-testid="stSidebar"] > div:first-child {background-image:url("PATTERN"); background-size:260px 260px; background-repeat:repeat;}
.legend span {display:inline-block; padding:2px 10px; margin-right:6px; border-radius:6px; font-size:0.82rem;}
</style>
""".replace("PATTERN", sidebar_pattern()), unsafe_allow_html=True)

EXAMPLES = [
    ("Driver performance", "How many podiums did Leclerc get in 2022?"),
    ("Constructor performance", "How reliable was Williams between 2014 and 2021?"),
    ("Head-to-head", "Who finished ahead more often, Norris or Ricciardo at McLaren?"),
    ("Race and circuit facts", "Who won the 2019 German Grand Prix?"),
    ("Qualifying and grid", "Which driver gained the most places from the grid at Monza in 2021?"),
    ("Pit stops", "What was the fastest pit stop at the 2023 Qatar Grand Prix?"),
    ("Season history", "Which drivers changed teams between 2020 and 2021?"),
    ("Home advantage", "How does Hamilton perform at his home Grand Prix?"),
    ("Podium prediction", "Predict Verstappen at the 2023 British Grand Prix"),
    ("Out of scope", "What tyres did Verstappen use at the 2021 Abu Dhabi Grand Prix?"),
]

FIELD_GROUPS = [
    ("Grid and qualifying", ["grid", "qualifying_position", "q1_gap_pct", "q2_recorded", "q3_recorded"]),
    ("Championship standings before the race", ["driver_position_before", "driver_points_share", "constructor_position_before", "constructor_points_share"]),
    ("Recent form", ["driver_podium_last5", "driver_avg_finish_last5", "constructor_podium_last5", "career_starts"]),
]


@st.cache_resource
def load_graph():
    graph = Graph()
    graph.run("RETURN 1")
    return graph


@st.cache_resource
def load_gazetteer(_graph):
    return Gazetteer.from_graph(_graph)


def neo4j_unavailable(exc):
    st.title(":material/sports_motorsports: Pit Wall")
    st.error("Can't reach the Neo4j knowledge graph, so the assistant can't start.", icon=":material/cloud_off:")
    st.markdown("Check that:\n"
                "1. Neo4j is running (Neo4j Desktop or `neo4j start`).\n"
                "2. `config.txt` in the project root has the right `URI`, `USERNAME` and `PASSWORD`.\n"
                "3. The graph has been built with `python build_graph.py`.\n\n"
                "Then reload this page.")
    with st.expander("Error details"):
        st.code(f"{type(exc).__name__}: {exc}")
    st.stop()


@st.cache_resource
def load_model():
    try:
        return PodiumModel(ARTIFACTS), None
    except Exception as exc:
        return None, str(exc)


try:
    graph = load_graph()
    gaz = load_gazetteer(graph)
except Exception as exc:
    neo4j_unavailable(exc)
model, model_error = load_model()

ss = st.session_state
ss.setdefault("assistant", Assistant(graph, gaz, classifier=DEPLOYED_CLASSIFIER, prompt_style=DEFAULT_PROMPT_STYLE))
ss.setdefault("history", [])
ss.setdefault("view_radio", "Chat")
if ss.pop("goto_prediction", False):
    ss["view_radio"] = "Prediction"
if ss.pop("goto_chat", False):
    ss["view_radio"] = "Chat"
ss.setdefault("form_version", 0)
ss.setdefault("prefill", None)
ss.setdefault("pred_result", None)

model_ids = list(MODELS.keys())


def chips(items):
    parts = [f"<span class='chip'><b>{html.escape(str(k))}</b>{html.escape(str(v))}</span>" for k, v in items]
    st.markdown("".join(parts), unsafe_allow_html=True)


def nice(key):
    return key.replace("_", " ").capitalize()


with st.sidebar:
    st.markdown("### :material/sports_motorsports: Pit Wall")
    st.caption("Graph-RAG F1 assistant · Neo4j graph + podium model")
    view = st.radio("View", ["Chat", "Prediction"], key="view_radio", horizontal=True, label_visibility="collapsed")
    st.divider()
    st.markdown("**Models to compare**")
    ma, mb = st.columns(2)
    model_a = ma.selectbox("Model A", model_ids, index=0)
    model_b = mb.selectbox("Model B", model_ids, index=1)
    for m in {model_a, model_b}:
        if not has_key(m):
            st.warning(f"No API key for {m}: answers will fall back to the retrieved results.")
    with st.expander("Settings"):
        ss.assistant.prompt_style = st.selectbox("Prompt style", ["few_shot", "zero_shot"], index=0 if DEFAULT_PROMPT_STYLE == "few_shot" else 1)
        ss.assistant.classifier = st.selectbox("Intent classifier", ["llm", "rule"], index=0 if DEPLOYED_CLASSIFIER == "llm" else 1)
    st.divider()
    st.markdown("**Entity cache**")
    cache = ss.assistant.cache_view()
    shown = {nice(k): v for k, v in cache.items() if v is not None}
    if shown:
        st.dataframe(pd.DataFrame({"Slot": list(shown.keys()), "Value": [str(v) for v in shown.values()]}),
                     hide_index=True, use_container_width=True)
        st.caption("Follow-ups like “And in 2020?” reuse these.")
    else:
        st.caption("Empty — ask a question to fill it.")
    if ss.assistant.pending:
        st.info("Waiting for your answer to a clarifying question.", icon=":material/help:")
    st.divider()
    if st.button("New conversation", icon=":material/restart_alt:", use_container_width=True):
        ss.assistant = Assistant(graph, gaz, classifier=ss.assistant.classifier, prompt_style=ss.assistant.prompt_style)
        ss.history = []
        ss.prefill = None
        ss.pred_result = None
        ss.pop("form_key", None)
        ss.goto_chat = True
        st.rerun()


def render_trace(turn):
    with st.expander("Retrieval trace", icon=":material/account_tree:", expanded=False):
        rows = turn.get("rows") or []
        graphical = bool(turn.get("graphical") and turn.get("subgraph"))
        names = ["Intent and entities", "Cypher query", f"Results ({len(rows)} rows)"] + (["Subgraph"] if graphical else [])
        tabs = st.tabs(names)
        cls = turn.get("classifier", {})
        with tabs[0]:
            chips([("Intent", turn.get("intent")), ("Classifier", cls.get("source")), ("Follow-up", "yes" if turn.get("follow_up") else "no")])
            st.markdown(f"**Question type:** `{turn.get('question_id')}` — {turn.get('template_question', '')}")
            ents = turn.get("entities") or {}
            if ents:
                st.markdown("**Extracted entities**")
                chips([(nice(k), v) for k, v in ents.items() if v is not None])
        with tabs[1]:
            st.code(turn.get("cypher", ""), language="cypher")
            st.markdown("**Parameters**")
            st.json(turn.get("params", {}))
        with tabs[2]:
            if rows:
                st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
                if len(rows) == 1 and not turn.get("graphical"):
                    st.caption("Aggregate result (a count, total or average), so it is shown as values rather than a subgraph.")
            else:
                st.caption("No rows returned.")
        if graphical:
            with tabs[3]:
                sub = turn["subgraph"]
                node_df, edge_df, patterns, instances = tables(sub)
                st.pyplot(draw(sub))
                c1, c2 = st.columns(2)
                c1.markdown("**Nodes**")
                c1.dataframe(node_df, use_container_width=True, hide_index=True)
                c2.markdown("**Edges**")
                c2.dataframe(edge_df, use_container_width=True, hide_index=True)
                st.markdown("**Relationship statements**")
                st.markdown("\n".join(f"- `{p}`" for p in patterns))
                with st.expander("Instances"):
                    st.markdown("\n".join(f"- `{i}`" for i in instances))


def render_turn(turn, idx):
    with st.chat_message("user"):
        st.markdown(turn["user"])
    with st.chat_message("assistant"):
        kind = turn.get("kind")
        if kind in ("answer", "no_data", "prediction"):
            liveries(turn)
        if kind == "answer":
            cards = []
            for m, ans in turn["answers"].items():
                meta = f"{ans['latency_s']} s · {ans.get('input_tokens')} in / {ans.get('output_tokens')} out tokens" if ans.get("latency_s") is not None else ""
                cards.append(f"<div class='answer-card'><div><span class='model-tag'>{html.escape(m)} · {html.escape(MODELS[m]['model'])}</span>{grounding_tag(ans)}</div>"
                             + ("" if ans["ok"] else "<div><span class='err'>API connection error</span></div>")
                             + f"<div class='body'>{md_html(ans['text'])}</div><div class='meta'>{meta}</div></div>")
            st.markdown(f"<div class='answers' style='--n:{len(cards)};'>{''.join(cards)}</div>", unsafe_allow_html=True)
            render_trace(turn)
            follow_ups(turn, idx)
        elif kind == "no_data":
            st.info(turn["message"], icon=":material/database:")
            if turn.get("cypher"):
                render_trace(turn)
        elif kind == "prediction":
            st.markdown(turn["message"])
            ents = turn.get("entities") or {}
            if ents:
                chips([(nice(k), v) for k, v in ents.items() if v is not None])
            prediction_trace(turn)
            if st.button("Open prediction view", key=f"open_pred_{idx}", icon=":material/insights:"):
                ss.prefill = turn["prefill"]
                ss.pred_result = None
                ss.goto_prediction = True
                st.rerun()
        elif kind == "clarify" and turn.get("options") and idx == len(ss.history) - 1 and ss.assistant.pending:
            st.markdown(turn.get("message", "").split("\n")[0])
            cols = st.columns(min(len(turn["options"]), 3))
            for i, label in enumerate(turn["options"]):
                if cols[i % len(cols)].button(label, key=f"opt_{idx}_{i}", use_container_width=True):
                    ss.queued_choice = (str(i + 1), label)
                    st.rerun()
            st.caption("Click an option, or type the name.")
        elif kind == "oos":
            st.warning(turn.get("message", ""), icon=":material/block:")
        else:
            st.markdown(turn.get("message", ""))


def grounding_tag(ans):
    g = ans.get("grounding")
    if not g:
        return ""
    if g["faithful"]:
        return ""
    missing = [f"{n:g}" for n in g["extra_numbers"]] + list(g["extra_names"])
    tip = html.escape("Not found in the graph results: " + ", ".join(missing))
    return f"<span class='ground warn' title='{tip}'>⚠ {len(missing)} figure{'s' if len(missing) != 1 else ''} not in the results</span>"


def follow_ups(turn, idx):
    if idx != len(ss.history) - 1:
        return
    options = suggestions(turn, gaz)
    if not options:
        return
    st.caption("Try next")
    cols = st.columns(len(options))
    for i, (col, q) in enumerate(zip(cols, options)):
        if col.button(q, key=f"sug_{idx}_{i}", use_container_width=True, icon=":material/subdirectory_arrow_right:"):
            ss.queued = q
            st.rerun()


def balance_bold(text):
    text = text or ""
    return text.replace("**", "") if text.count("**") % 2 else text


def md_html(text):
    out = html.escape(balance_bold(text))
    out = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", out)
    out = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<i>\1</i>", out)
    out = re.sub(r"`([^`]+)`", r"<code>\1</code>", out)
    return out.replace("\n\n", "<br><br>").replace("\n", "<br>")


@st.cache_data(show_spinner=False)
def team_for(driver_id, year):
    try:
        rows = graph.run(DRIVER_TEAM, {"driver_id": driver_id, "year": year})
        if not rows and year is not None:
            rows = graph.run(DRIVER_TEAM, {"driver_id": driver_id, "year": None})
    except Exception:
        rows = []
    return rows[0] if rows else None


def turn_year(slots):
    if slots.get("race"):
        race = next((r for r in gaz.races if r["raceId"] == slots["race"]), None)
        if race:
            return race["year"]
    return slots.get("year") or slots.get("year_to") or slots.get("year_from")


def liveries(turn):
    slots = turn.get("slots") or {}
    prefill = turn.get("prefill") or {}
    keys = ("driver_a", "driver_b") if slots.get("driver_a") or slots.get("driver_b") else ("driver",)
    drivers = list(dict.fromkeys(slots.get(k) for k in keys if slots.get(k))) or ([prefill["driver_id"]] if prefill.get("driver_id") else [])
    year = turn_year({**slots, "race": slots.get("race") or prefill.get("race_id"), "year": slots.get("year") or prefill.get("year")})
    cid = slots.get("constructor")
    parts = []
    for d in drivers[:2]:
        if d not in gaz.drivers:
            continue
        if cid in gaz.constructors:
            c = gaz.constructors[cid]
            parts.append(badge(gaz.driver_name(d), c["constructor_name"], c["constructorRef"], year))
        else:
            t = team_for(d, year)
            parts.append(badge(gaz.driver_name(d), t["name"] if t else None, t["ref"] if t else None, t["year"] if t else year))
    if not parts and cid in gaz.constructors:
        c = gaz.constructors[cid]
        parts.append(badge(c["constructor_name"], "Constructor", c["constructorRef"], year))
    if parts:
        st.markdown(f"<div class='liveries'>{''.join(parts)}</div>", unsafe_allow_html=True)


def prediction_trace(turn):
    prefill = turn.get("prefill") or {}
    cls = turn.get("classifier", {})
    with st.expander("Extraction trace", icon=":material/account_tree:", expanded=False):
        chips([("Intent", turn.get("intent")), ("Classifier", cls.get("source"))])
        race = gaz.race_label(prefill["race_id"]) if prefill.get("race_id") else None
        rows = [{"Field": "Driver", "Value": gaz.driver_name(prefill["driver_id"]) if prefill.get("driver_id") else "—"},
                {"Field": "Race", "Value": race or ("hypothetical race" + (f", {prefill['year']}" if prefill.get("year") else ""))}]
        found = [(FIELDS[f]["label"], prefill[f]) for f in FIELDS if prefill.get(f) is not None]
        rows += [{"Field": label, "Value": value} for label, value in found]
        st.dataframe(pd.DataFrame(rows).astype(str), hide_index=True, use_container_width=True)
        if found:
            st.caption("These feature values were read from your message. Every other feature starts at its default in the prediction view.")
        else:
            st.caption("No feature values were found in your message, so every feature starts at its default in the prediction view.")


def examples_panel():
    st.markdown("##### Try a question")
    cols = st.columns(2)
    for i, (label, q) in enumerate(EXAMPLES):
        if cols[i % 2].button(f"**{label}** · {q}", key=f"ex_{i}", use_container_width=True):
            ss.queued = q
            st.rerun()


def chat_view():
    st.header("Ask about Formula 1")
    st.caption("Grounded in the Neo4j knowledge graph: Grand Prix results, qualifying and pit stops, 1950–2024.")
    if not ss.history:
        examples_panel()
    for i, turn in enumerate(ss.history):
        render_turn(turn, i)
    choice = ss.pop("queued_choice", None)
    message = st.chat_input("e.g. How many wins did Hamilton have at Silverstone before 2020?") or ss.pop("queued", None) or (choice[0] if choice else None)
    if message:
        with st.spinner("Retrieving from the graph and asking the models…"):
            turn = ss.assistant.handle(message, [model_a, model_b] if model_a != model_b else [model_a])
        if choice and message == choice[0]:
            turn["user"] = choice[1]
        ss.history.append(turn)
        if turn.get("kind") == "prediction":
            ss.prefill = turn["prefill"]
            ss.goto_prediction = True
            ss.pred_result = None
        st.rerun()


def nan(v):
    return v is None or (isinstance(v, float) and math.isnan(v))


RACE_NA = {"no_qualifying": ["qualifying_missing"], "no_q1_time": ["qual_time_missing"],
           "first_round": ["driver_standing_missing", "constructor_standing_missing"],
           "driver_debut": ["driver_form_missing"], "constructor_debut": ["constructor_form_missing"]}


def tidy(f, v):
    if nan(v):
        return None
    if FIELDS[f]["type"] in ("int", "bool"):
        return int(round(float(v)))
    return round(float(v), 3)


def build_prefill(prefill, use_race=False):
    values, sources, na = {}, {}, {k: False for k in NA_FLAGS}
    defaults = model.defaults()
    row = model.lookup_row(prefill.get("race_id"), prefill.get("driver_id")) if prefill.get("race_id") else None
    if row is not None and use_race:
        for flag, cols in RACE_NA.items():
            na[flag] = any(not nan(row.get(c)) and int(row.get(c)) == 1 for c in cols)
    for f in FIELDS:
        if prefill.get(f) is not None:
            values[f], sources[f] = prefill[f], "message"
        elif use_race and row is not None and f in row and (not nan(row.get(f)) or na.get(FIELDS[f].get("na"), False)):
            values[f], sources[f] = tidy(f, row.get(f)), "race"
        else:
            values[f], sources[f] = defaults[f], "default"
    if sources["qualifying_position"] == "default" and sources["grid"] == "message" and values["grid"] > 0:
        values["qualifying_position"], sources["qualifying_position"] = values["grid"], "derived"
    if sources["grid"] == "default" and sources["qualifying_position"] == "message":
        values["grid"], sources["grid"] = values["qualifying_position"], "derived"
    if sources["q2_recorded"] == "default" and sources["q3_recorded"] == "default" and "message" in (sources["grid"], sources["qualifying_position"]):
        q = values["qualifying_position"]
        values["q3_recorded"], sources["q3_recorded"] = (1 if q <= 10 else 0), "derived"
        values["q2_recorded"], sources["q2_recorded"] = (1 if q <= 15 else 0), "derived"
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


def field_widget(col, f, ver):
    spec = FIELDS[f]
    src = ss.form_sources.get(f)
    label = f"{spec['label']}" + (f" ({spec['unit']})" if spec["unit"] else "")
    if src == "message":
        label = f":green[**{label}**]"
    elif src == "race":
        label = f":violet[{label}]"
    elif src == "derived":
        label = f":blue[{label}]"
    elif src == "default":
        label = f":gray[{label} · default]"
    if spec["type"] == "bool":
        return col.checkbox(label, value=bool(ss.form_initial[f]), key=f"in_{f}_{ver}", help=spec["help"])
    lo, hi = model.bounds(f)
    return col.text_input(label, value=ss.form_initial[f], key=f"in_{f}_{ver}", help=f"{spec['help']} Valid range: {lo:g}-{hi:g}.",
                          placeholder=f"{lo:g} – {hi:g}")


def probability_bar(prob, threshold, podium):
    colour = "#1f9d55" if podium else "#9aa0a6"
    p = min(max(prob * 100, 0), 100)
    t = threshold * 100
    p_label = min(max(p, 4), 96)
    st.markdown(f"""
<div class='prob-wrap'>
  <div class='prob-top'><span style='left:{p_label:.1f}%; color:{colour};'>{prob:.1%}</span></div>
  <div class='prob-bar'>
    <div class='prob-fill' style='width:{p:.1f}%; background:{colour};'></div>
    <div class='prob-thr' style='left:calc({t:.1f}% - 1px);' title='Threshold {threshold:.2f}'></div>
  </div>
  <div class='prob-scale'>
    <span style='left:2%;'>0%</span>
    <span style='left:{t:.1f}%;'>threshold {threshold:.2f}</span>
    <span style='left:97%;'>100%</span>
  </div>
</div>""", unsafe_allow_html=True)


def finish_badge(actual):
    if not actual:
        st.markdown("<span class='finish' style='background:rgba(128,128,128,0.18);'>Actual finish unknown</span>", unsafe_allow_html=True)
        return
    good = "no podium" not in actual
    bg = "rgba(31,157,85,0.18)" if good else "rgba(225,6,0,0.14)"
    st.markdown(f"<span class='finish' style='background:{bg};'>Actual finish: {html.escape(actual)}</span>", unsafe_allow_html=True)


def what_if(out, r):
    clean = out.get("clean")
    if not clean:
        return
    current = clean.get("grid")
    xs, ps = list(range(1, 21)), []
    for g in xs:
        v = dict(clean)
        v["grid"] = g
        if not nan(v.get("qualifying_position")):
            v["qualifying_position"] = g
        v["q3_recorded"], v["q2_recorded"] = int(g <= 10), int(g <= 15)
        ps.append(model.predict(v)["probability"])
    over = [g for g, p in zip(xs, ps) if p >= r["threshold"]]
    with st.container(border=True):
        st.markdown("**What if he started somewhere else?**")
        left, right = st.columns([2, 1], gap="large", vertical_alignment="center")
        left.pyplot(what_if_line(xs, ps, r["threshold"], current if not nan(current) and current else None))
        if over:
            right.metric("Predicted podium from", f"P{max(over)} or higher" if len(over) < len(xs) else "any grid slot")
        else:
            right.metric("Predicted podium from", "no grid slot")
        right.caption("Each point re-runs the model with the grid and qualifying position set to that slot (and Q2/Q3 to match), "
                      "keeping every other input as entered. It shows how the model's prediction depends on the starting "
                      "position, not what would cause a podium.")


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
    use_race = race_id is not None and ss.get("race_fill") == (driver_id, race_id)
    key = (driver_id, race_id, use_race, tuple(sorted((k, v) for k, v in prefill.items() if k in FIELDS)))
    if ss.get("form_key") != key:
        values, sources, na, row = build_prefill({**prefill, "driver_id": driver_id, "race_id": race_id}, use_race)
        ss.form_values, ss.form_sources, ss.form_na, ss.form_row = values, sources, na, row
        ss.form_key = key
        ss.pred_result = None
        ss.form_version += 1
        ss.form_initial = {f: ("" if values[f] is None else (bool(values[f]) if FIELDS[f]["type"] == "bool" else str(values[f]))) for f in FIELDS}
    ver = ss.form_version
    year = next((r["year"] for r in gaz.races if r["raceId"] == race_id), prefill.get("year"))
    note = season_note(year)
    if note:
        st.warning(note, icon=":material/warning:")
    st.markdown("<div class='legend'>"
                "<span style='background:rgba(33,195,84,0.16); color:#3dd56d;'>From your message</span>"
                "<span style='background:rgba(128,90,213,0.20); color:#b49cf5;'>Real pre-race data for this race</span>"
                "<span style='background:rgba(28,131,225,0.18); color:#6cb4ff;'>Derived from your message</span>"
                "<span style='background:rgba(128,128,128,0.18); color:#aaa;'>Default (training median)</span>"
                "</div>", unsafe_allow_html=True)
    if ss.form_row is not None:
        a, b = st.columns([3, 1], vertical_alignment="center")
        if use_race:
            a.caption("The fields not given in your message hold this driver's real pre-race values for this race "
                      "(computed only from earlier races). Values from your message still win.")
            if b.button("Back to defaults", icon=":material/undo:", use_container_width=True):
                ss.race_fill = None
                st.rerun()
        else:
            a.caption("Only the values in your message are filled in; the rest start at the training medians. "
                      "This race is in the dataset, so the other fields can be filled with the driver's real pre-race values.")
            if b.button("Use real pre-race data", icon=":material/database:", use_container_width=True):
                ss.race_fill = (driver_id, race_id)
                st.rerun()
    else:
        st.caption("Only the values in your message are filled in; the rest start at the training medians. Change any value before pressing Predict.")
    grouped = [f for _, fs in FIELD_GROUPS for f in fs]
    groups = FIELD_GROUPS + ([("Other", [f for f in FIELDS if f not in grouped])] if any(f not in grouped for f in FIELDS) else [])
    with st.form("features"):
        values = {}
        for title, fs in groups:
            fs = [f for f in fs if f in FIELDS]
            if not fs:
                continue
            st.markdown(f"**{title}**")
            for start in range(0, len(fs), 3):
                cols = st.columns(3, vertical_alignment="bottom")
                for col, f in zip(cols, fs[start:start + 3]):
                    values[f] = field_widget(col, f, ver)
        with st.expander("Not applicable (leave the related fields empty)"):
            na_cols = st.columns(3)
            na = {flag: na_cols[i % 3].checkbox(text.split(" (")[0], value=bool(ss.form_na.get(flag)), key=f"na_{flag}_{ver}", help=text)
                  for i, (flag, text) in enumerate(NA_FLAGS.items())}
        left, right = st.columns([2, 1])
        explain_model = left.selectbox("Explanation model", model_ids, index=0)
        right.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
        submitted = right.form_submit_button("Predict", type="primary", use_container_width=True, icon=":material/flag:")
    if submitted:
        clean, errors = model.validate(values, na)
        if errors:
            for e in errors:
                st.error(e)
            st.info("No probability is returned until every value is valid.")
            ss.pred_result = None
        else:
            with st.spinner("Running the model, SHAP and LIME, and writing the explanation…"):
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
                conflicts = check_signs(exp["text"], shap_out["contributions"]) if exp.get("ok") else []
            ss.pred_result = {"clean": clean, "result": result, "shap": shap_out, "lime": lime_list, "facts": facts, "actual": actual,
                              "explanation": exp, "context": ctx, "conflicts": conflicts}
            log_turn({"kind": "prediction", "driver_id": driver_id, "race_id": race_id, "inputs": clean,
                      "probability": result["probability"], "predicted_class": result["predicted_class"],
                      "shap": shap_out, "lime": lime_list, "graph_facts": facts, "prompt": exp.get("messages"),
                      "answer": exp["text"], "model": explain_model, "latency_s": exp.get("latency_s"),
                      "input_tokens": exp.get("input_tokens"), "output_tokens": exp.get("output_tokens"), "sign_conflicts": conflicts})
    out = ss.pred_result
    if out:
        r = out["result"]
        podium = r["probability"] >= r["threshold"]
        with st.container(border=True):
            m1, m3 = st.columns([1, 2], gap="large")
            accent = "#1f9d55" if podium else "#E10600"
            row = ss.form_row
            if row is not None and not nan(row.get("constructorId")) and int(row["constructorId"]) in gaz.constructors:
                c = gaz.constructors[int(row["constructorId"])]
                team_ref, team_name = c["constructorRef"], c["constructor_name"]
            else:
                t = team_for(driver_id, year)
                team_ref, team_name = (t["ref"], t["name"]) if t else (None, None)
            m1.markdown(f"<div class='livery' style='margin-bottom:8px;'>{helmet_svg(team_ref, 52)}<div><div class='livery-name'>"
                        f"{html.escape(gaz.driver_name(driver_id))}</div><div class='livery-sub'>{html.escape(team_name or 'Team unknown')}"
                        f"{' · ' + str(year) if year else ''}</div></div></div>", unsafe_allow_html=True)
            m1.markdown(f"<div class='hero' style='background:linear-gradient(135deg, {accent}33, transparent);'>"
                        f"<div class='label'>Podium probability</div><div class='big' style='color:{accent};'>{r['probability']:.1%}</div>"
                        f"<span class='cls' style='background:{accent}33; color:{accent};'>{html.escape(r['prediction'])}</span></div>",
                        unsafe_allow_html=True)
            with m3:
                st.markdown("<div style='height:14px'></div>", unsafe_allow_html=True)
                probability_bar(r["probability"], r["threshold"], podium)
                finish_badge(out["actual"])
                top = sorted(out["shap"]["contributions"].items(), key=lambda kv: abs(kv[1]), reverse=True)[:4]
                st.markdown("<div style='margin-top:10px'>" + "".join(
                    f"<span class='factor {'up' if v > 0 else 'down'}'>{'▲' if v > 0 else '▼'} {html.escape(READABLE.get(f, f))} {v * 100:+.1f}</span>"
                    for f, v in top) + "</div>", unsafe_allow_html=True)
        left, right = st.columns(2, gap="large")
        with left:
            tab1, tab2 = st.tabs(["SHAP (local)", "LIME (local)"])
            tab1.pyplot(shap_bar(out["shap"]["contributions"], READABLE))
            tab1.caption(f"Base value (average model output): {out['shap']['base_value']:.3f}")
            if out["lime"]:
                tab2.pyplot(lime_bar(out["lime"]))
            else:
                tab2.caption("LIME not available.")
        with right:
            with st.container(border=True):
                st.subheader("Explanation")
                exp = out["explanation"]
                st.markdown(f"<span class='model-tag'>{html.escape(exp['model'])}</span>", unsafe_allow_html=True)
                if not exp["ok"]:
                    st.error("API connection error")
                st.markdown(balance_bold(exp["text"]))
                for c in out.get("conflicts") or []:
                    direction = "raised" if c["said"] == "up" else "lowered"
                    st.warning(f"Check: the explanation says the {c['label']} {direction} the probability, "
                               f"but its SHAP contribution is {c['shap_points']:+.1f} points.", icon=":material/rule:")
                if exp.get("latency_s") is not None:
                    st.caption(f"{exp['latency_s']} s · {exp.get('input_tokens')} in / {exp.get('output_tokens')} out tokens")
                st.caption("Contributions show what the model relies on for this prediction; they are not causes of a podium.")
        what_if(out, r)
        with right:
            if out["facts"]:
                with st.expander("Pre-race graph facts used (races strictly before this race)"):
                    st.json(out["facts"])


if view == "Chat":
    chat_view()
else:
    prediction_view()
