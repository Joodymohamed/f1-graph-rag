import copy
import re
import time

from src import llm_classifier, rule_classifier
from src.answer import generate
from src.config import DEFAULT_PROMPT_STYLE, DEPLOYED_CLASSIFIER
from src.entities import extract, summary
from src.llm_client import LLMError
from src.logger import log_turn
from src.session import (SLOT_QUESTIONS, adapt_years, follow_up_mode, match_candidate, merge, missing_required,
                         named_slots, new_cache, resolve_entities, resolve_race)
from eval.common import faithfulness
from src.templates import TEMPLATES, build_params, choose_question, used_params

OOS_MESSAGE = (
    "I don't have the knowledge to answer that. I can only answer questions my Formula 1 knowledge graph covers: "
    "World Championship Grand Prix results, qualifying, pit stops, drivers, constructors, circuits and seasons from 1950 to 2024 "
    "(no sprints, tyres, weather, lap times, finances or non-F1 topics)."
)
REPHRASE_MESSAGE = (
    "I'm not sure which kind of question that is. Could you rephrase it? For example: "
    "\"How many podiums did Leclerc get in 2022?\" or \"Who won the 2019 German Grand Prix?\""
)


ELLIPTICAL = re.compile(r"^\W*(and|what about|how about|same for|also|now|then)\b|^\W*(in )?\d{4}\W*$", re.I)


def elliptical(message):
    return bool(ELLIPTICAL.search(message)) or len(re.findall(r"[a-z0-9]+", message.lower())) <= 3


class Assistant:
    def __init__(self, graph, gaz, classifier=DEPLOYED_CLASSIFIER, prompt_style=DEFAULT_PROMPT_STYLE, log=True):
        self.graph = graph
        self.gaz = gaz
        self.classifier = classifier
        self.prompt_style = prompt_style
        self.cache = new_cache()
        self.pending = None
        self.log = log

    def labels(self, slots, race_names=None):
        g = self.gaz
        out = {}
        if slots.get("driver_a") and slots.get("driver_b"):
            out["driver_a"] = g.driver_name(slots["driver_a"])
            out["driver_b"] = g.driver_name(slots["driver_b"])
        elif slots.get("driver"):
            out["driver"] = g.driver_name(slots["driver"])
        if slots.get("constructor"):
            out["constructor"] = g.constructor_label(slots["constructor"])
        if slots.get("circuit"):
            out["circuit"] = g.circuits[slots["circuit"]]["circuit_name"]
        if slots.get("race"):
            out["race"] = g.race_label(slots["race"])
        elif race_names:
            out["race_name"] = " / ".join(race_names)
        if slots.get("year") is not None:
            out["season"] = slots["year"]
        if slots.get("year_from") is not None:
            out["from_year"] = slots["year_from"]
        if slots.get("year_to") is not None:
            out["to_year"] = slots["year_to"]
        return out

    def cache_view(self):
        view = self.labels(self.cache["slots"], self.cache.get("race_names"))
        view["intent"] = self.cache.get("intent")
        view["question_type"] = self.cache.get("question_id")
        return view

    def classify(self, message, ex, follow):
        if follow and not rule_classifier.has_intent_keyword(message) and self.cache.get("intent") and elliptical(message):
            return {"label": self.cache["intent"], "source": "follow-up (cached intent)"}
        ent = summary(ex)
        if follow and ex.get("pronoun_driver") and not ex["drivers"] and self.cache["slots"].get("driver"):
            ent["n_drivers"] = 1
        if self.classifier == "llm":
            try:
                out = llm_classifier.classify(message, cached_intent=self.cache.get("intent") if follow else None)
                out["source"] = "llm"
                if out.get("label") is None:
                    rule = rule_classifier.classify(message, ent)
                    if rule.get("label") and rule["label"] != "out_of_scope" and rule.get("score", 0) > 0:
                        rule.update({"source": "rule (LLM unsure)", "llm_raw": out.get("raw")})
                        return rule
                if out.get("label") == "out_of_scope" and rule_classifier.is_prediction_request(message) and (ex.get("drivers") or ex.get("pronoun_driver")):
                    out.update({"label": "podium_prediction", "source": "llm overridden: explicit prediction request", "llm_label": "out_of_scope"})
                return out
            except LLMError as exc:
                out = rule_classifier.classify(message, ent)
                out["source"] = "rule (LLM unavailable)"
                out["llm_error"] = str(exc)
                return out
        out = rule_classifier.classify(message, ent)
        out["source"] = "rule"
        return out

    def clarify(self, turn, text, pending):
        self.pending = pending
        turn.update({"kind": "clarify", "message": text})
        return self.finish(turn)

    def ask_ambiguous(self, turn, amb, context):
        g = self.gaz
        label_fn = {"driver": g.driver_label, "constructor": g.constructor_label, "circuit": g.circuit_label, "race": g.race_label}[amb["kind"]]
        labels = [label_fn(c) for c in amb["candidates"][:10]]
        turn["options"] = labels
        options = "\n".join(f"{i + 1}. {label}" for i, label in enumerate(labels))
        mention = f" \"{amb['mention']}\"" if amb.get("mention") else ""
        text = f"\"{amb.get('mention', 'That')}\" matches more than one {amb['kind']}. Which one do you mean?\n{options}" if mention else \
            f"More than one {amb['kind']} matches. Which one do you mean?\n{options}"
        return self.clarify(turn, text, {"type": "ambiguous", "kind": amb["kind"], "mention": amb.get("mention"),
                                         "candidates": amb["candidates"][:10], **context})

    def handle(self, message, models):
        start = time.perf_counter()
        turn = {"user": message, "models": models, "cache_before": self.cache_view(), "start": start}
        if self.pending:
            resumed = self.resume(message, models, turn)
            if resumed is not None:
                return resumed
        ex = extract(message, self.gaz)
        has_kw = rule_classifier.has_intent_keyword(message)
        mode = follow_up_mode(message, ex, has_kw) if self.cache.get("intent") else None
        follow = mode is not None
        if rule_classifier.is_out_of_scope(message):
            cls = {"label": "out_of_scope", "source": "out-of-scope pattern"} if follow else self.classify(message, ex, False)
        else:
            cls = self.classify(message, ex, follow)
        turn.update({"classifier": cls, "follow_up": follow, "follow_up_mode": mode})
        intent = cls.get("label")
        if intent is None:
            turn.update({"kind": "rephrase", "message": REPHRASE_MESSAGE})
            return self.finish(turn)
        turn["intent"] = intent
        if intent == "out_of_scope":
            turn.update({"kind": "oos", "message": OOS_MESSAGE})
            return self.finish(turn)
        return self.process(message, ex, intent, follow, models, turn, mode)

    def resume(self, message, models, turn):
        p = self.pending
        self.pending = None
        ex = copy.deepcopy(p["ex"])
        if p["type"] == "ambiguous":
            g = self.gaz
            label_fn = {"driver": g.driver_label, "constructor": g.constructor_label, "circuit": g.circuit_label, "race": g.race_label}[p["kind"]]
            choice = match_candidate(message, p["candidates"], label_fn)
            if choice is None:
                if rule_classifier.has_intent_keyword(message):
                    return None
                return self.ask_ambiguous(turn, {"kind": p["kind"], "mention": p.get("mention"), "candidates": p["candidates"]},
                                          {k: p.get(k) for k in ("ex", "text", "intent", "follow", "mode")})
            if p["kind"] == "race":
                ex["forced_race"] = choice
            else:
                for hit in ex[p["kind"] + "s"]:
                    if hit["mention"] == p["mention"] and len(hit["ids"]) > 1:
                        hit["ids"] = [choice]
                        break
        else:
            reply = extract(message, self.gaz)
            slot = p["slot"]
            got = False
            if slot in ("driver", "driver_a", "driver_b") and reply["drivers"]:
                ex["drivers"] = ex["drivers"] + reply["drivers"]
                got = True
            elif slot == "constructor" and reply["constructors"]:
                ex["constructors"] = reply["constructors"]
                got = True
            elif slot == "circuit" and reply["circuits"]:
                ex["circuits"] = reply["circuits"]
                got = True
            elif slot == "race" and (reply["race_names"] or reply["circuits"]):
                ex["race_names"] = reply["race_names"] or ex["race_names"]
                ex["circuits"] = reply["circuits"] or ex["circuits"]
                if reply["years"]:
                    ex["years"] = reply["years"]
                got = True
            elif slot in ("year", "year_from", "year_to") and (reply["years"] or reply.get("year_from") or reply.get("year_to")):
                for k in ("years", "year_from", "year_to"):
                    ex[k] = reply[k] or ex.get(k)
                got = True
            if not got:
                if rule_classifier.has_intent_keyword(message):
                    return None
                return self.clarify(turn, SLOT_QUESTIONS[slot], p)
        turn.update({"resumed_from": p["text"], "intent": p["intent"], "follow_up": p["follow"],
                     "classifier": {"label": p["intent"], "source": "clarification reply"}})
        return self.process(p["text"], ex, p["intent"], p["follow"], models, turn, p.get("mode", "full"))

    def process(self, text, ex, intent, follow, models, turn, mode="full"):
        context = {"ex": ex, "text": text, "intent": intent, "follow": follow, "mode": mode}
        amb = resolve_entities(ex)
        if amb:
            return self.ask_ambiguous(turn, amb, context)
        named = named_slots(ex)
        slots, race_names = merge(self.cache["slots"], self.cache.get("race_names"), named, follow, intent, mode, ex)
        if ex.get("forced_race"):
            slots["race"] = ex["forced_race"]
        if intent == "podium_prediction":
            return self.prediction_turn(turn, ex, slots, race_names, context)
        qid = choose_question(intent, text, {**slots, "race_names": race_names})
        cached_qid = self.cache.get("question_id")
        if follow and mode == "full" and not rule_classifier.has_intent_keyword(text) and cached_qid and TEMPLATES[cached_qid]["intent"] == intent:
            needs_new = "circuit" in named and "circuit" not in TEMPLATES[cached_qid]["required"]
            qid = qid if needs_new else cached_qid
        template = TEMPLATES[qid]
        slots = adapt_years(qid, slots)
        if "race" in template["required"]:
            rr = resolve_race(self.gaz, slots, race_names)
            if rr["status"] == "missing":
                return self.clarify(turn, SLOT_QUESTIONS[rr["slot"]], {"type": "missing", "slot": rr["slot"], **context})
            if rr["status"] == "ambiguous":
                return self.ask_ambiguous(turn, {"kind": "race", "candidates": rr["candidates"]}, context)
            if rr["status"] == "no_race":
                turn.update({"kind": "no_data", "question_id": qid, "message": rr["message"], "slots": slots,
                             "entities": self.labels(slots, race_names)})
                self.update_cache(intent, qid, slots, race_names)
                return self.finish(turn)
        missing = missing_required(qid, template["required"], slots)
        if missing:
            return self.clarify(turn, SLOT_QUESTIONS[missing], {"type": "missing", "slot": missing, **context})
        params = used_params(template["cypher"], build_params(slots))
        rows = self.graph.run(template["cypher"], params)
        entities = self.labels(slots, race_names)
        turn.update({"question_id": qid, "template_question": template["question"], "cypher": template["cypher"].strip(),
                     "params": {k: v for k, v in params.items() if k not in ("home_map",)}, "rows": rows, "slots": slots,
                     "entities": entities, "graphical": bool(template.get("graphical"))})
        self.update_cache(intent, qid, slots, race_names)
        if not rows:
            turn.update({"kind": "no_data", "message": template.get("empty_message", "The knowledge graph has no data for that question.")})
            return self.finish(turn)
        if template.get("graphical") and template.get("subgraph"):
            sub_params = used_params(template["subgraph"], build_params(slots))
            try:
                turn["subgraph"] = self.graph.subgraph(template["subgraph"], sub_params)
            except Exception as exc:
                turn["subgraph_error"] = str(exc)
        answers = {}
        for m in models:
            answers[m] = generate(m, text, intent, entities, template["scope"], rows, self.prompt_style)
            if answers[m].get("ok"):
                answers[m]["grounding"] = faithfulness(answers[m]["text"], rows, text, entities, self.gaz, template["scope"])
        turn.update({"kind": "answer", "answers": answers, "prompt_style": self.prompt_style})
        return self.finish(turn)

    def prediction_turn(self, turn, ex, slots, race_names, context):
        if not slots.get("driver"):
            return self.clarify(turn, "Which driver should I predict?", {"type": "missing", "slot": "driver", **context})
        race_id = slots.get("race")
        if not race_id and (race_names or slots.get("circuit")) and slots.get("year") is not None:
            rr = resolve_race(self.gaz, slots, race_names)
            if rr["status"] == "ambiguous":
                return self.ask_ambiguous(turn, {"kind": "race", "candidates": rr["candidates"]}, context)
            race_id = slots.get("race")
        prefill = {"driver_id": slots["driver"], "race_id": race_id, "year": slots.get("year")}
        for k in ("grid", "qualifying_position", "driver_position_before", "constructor_position_before", "career_starts", "q3_recorded", "q2_recorded"):
            if ex.get(k) is not None:
                prefill[k] = ex[k]
        turn.update({"kind": "prediction", "prefill": prefill, "entities": self.labels(slots, race_names), "slots": slots,
                     "message": "Opening the prediction view with the details I extracted. Grey fields use default values; edit anything, then press Predict."})
        self.update_cache("podium_prediction", None, slots, race_names)
        return self.finish(turn)

    def update_cache(self, intent, qid, slots, race_names):
        self.cache = {"intent": intent, "question_id": qid, "slots": dict(slots), "race_names": race_names}

    def finish(self, turn):
        start = turn.pop("start", None)
        turn["total_latency_s"] = round(time.perf_counter() - start, 3) if start else None
        turn["cache_after"] = self.cache_view()
        if self.log:
            record = {k: v for k, v in turn.items() if k not in ("subgraph",)}
            if "answers" in record:
                record["answers"] = {m: {k: v for k, v in a.items()} for m, a in record["answers"].items()}
            log_turn(record)
        return turn
