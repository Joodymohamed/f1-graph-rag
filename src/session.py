import re

from src.entities import normalize

FOLLOW_UP_START = re.compile(r"^(and|what about|how about|and what about|same for|now|then|also|what if|ok and|okay and)\b")
SLOT_KEYS = ["driver", "driver_a", "driver_b", "constructor", "circuit", "race", "year", "year_from", "year_to"]

SLOT_QUESTIONS = {
    "driver": "Which driver do you mean?",
    "driver_a": "Which two drivers should I compare?",
    "driver_b": "Which second driver should I compare with?",
    "constructor": "Which constructor (team) do you mean?",
    "circuit": "Which circuit do you mean (name or city)?",
    "race": "Which race do you mean? Please give the Grand Prix name and the year.",
    "year": "Which season (year) do you mean?",
    "year_from": "Which period? Please give a start and end year.",
    "year_to": "Which period? Please give a start and end year.",
}


def new_cache():
    return {"intent": None, "question_id": None, "slots": {k: None for k in SLOT_KEYS}, "race_names": None}


def follow_up_mode(text, ex, has_keyword):
    t = normalize(text)
    tokens = t.split()
    named = bool(ex["drivers"] or ex["constructors"] or ex["circuits"] or ex["race_names"] or ex["years"]
                 or ex.get("year_from") or ex.get("year_to"))
    if FOLLOW_UP_START.search(t):
        return "full"
    if named and not has_keyword and len(tokens) <= 6:
        return "full"
    if not has_keyword and len(tokens) <= 3:
        return "full"
    if ex.get("pronoun_driver") and not ex["drivers"] and has_keyword:
        return "pronoun"
    if ex.get("pronoun_team") and not ex["constructors"] and has_keyword:
        return "pronoun"
    return None


def resolve_entities(ex):
    for kind in ("drivers", "constructors", "circuits"):
        for hit in ex[kind]:
            if len(hit["ids"]) > 1:
                return {"kind": kind[:-1], "mention": hit["mention"], "candidates": hit["ids"]}
    return None


def named_slots(ex):
    named = {}
    drivers = []
    for hit in ex["drivers"]:
        if hit["ids"][0] not in drivers:
            drivers.append(hit["ids"][0])
    if drivers:
        named["drivers"] = drivers
    if ex["constructors"]:
        named["constructor"] = ex["constructors"][0]["ids"][0]
    if ex["circuits"]:
        named["circuit"] = ex["circuits"][0]["ids"][0]
    if ex["race_names"]:
        named["race_names"] = ex["race_names"]
    if ex.get("year_from") is not None or ex.get("year_to") is not None:
        named["year_from"] = ex.get("year_from")
        named["year_to"] = ex.get("year_to")
        leftover = [y for y in ex["years"] if y not in (ex.get("year_from"), ex.get("year_to"))]
        if leftover:
            named["year"] = leftover[0]
    elif ex["years"]:
        if len(ex["years"]) >= 2:
            a, b = sorted(ex["years"][:2])
            named["year_pair"] = (a, b)
        named["year"] = ex["years"][0]
    return named


def merge(cache_slots, cache_race_names, named, follow_up, intent, mode="full", ex=None):
    slots = {k: None for k in SLOT_KEYS}
    race_names = None
    if follow_up and mode == "full":
        slots.update(cache_slots)
        race_names = cache_race_names
    elif follow_up and mode == "pronoun" and ex is not None:
        if ex.get("pronoun_driver") and not ex["drivers"]:
            for k in ("driver", "driver_a"):
                slots[k] = cache_slots.get("driver") or cache_slots.get("driver_a")
        if ex.get("pronoun_team") and not ex["constructors"]:
            slots["constructor"] = cache_slots.get("constructor")
    drivers = named.get("drivers")
    if drivers:
        if intent == "head_to_head" and follow_up and len(drivers) == 1 and slots.get("driver_a"):
            slots["driver_b"] = drivers[0]
        else:
            slots["driver"] = drivers[0]
            slots["driver_a"] = drivers[0]
            slots["driver_b"] = drivers[1] if len(drivers) > 1 else (slots.get("driver_b") if follow_up and intent == "head_to_head" else None)
    if "constructor" in named:
        slots["constructor"] = named["constructor"]
    if "circuit" in named:
        slots["circuit"] = named["circuit"]
        slots["race"] = None
        if "race_names" not in named:
            race_names = None
    if "race_names" in named:
        race_names = named["race_names"]
        slots["race"] = None
    if "year_from" in named or "year_to" in named:
        slots["year_from"] = named.get("year_from")
        slots["year_to"] = named.get("year_to")
        slots["year"] = named.get("year")
        slots["race"] = None
    elif "year" in named:
        slots["year"] = named["year"]
        slots["year_from"] = None
        slots["year_to"] = None
        slots["race"] = None
    if "year_pair" in named and intent == "season_history":
        slots["year_from"], slots["year_to"] = named["year_pair"]
    if slots.get("driver") and not slots.get("driver_a"):
        slots["driver_a"] = slots["driver"]
    if slots.get("driver_a") and not slots.get("driver"):
        slots["driver"] = slots["driver_a"]
    return slots, race_names


def adapt_years(question_id, slots):
    from src.templates import TEMPLATES
    cypher = TEMPLATES[question_id]["cypher"]
    uses_range = "$year_from" in cypher and "$year" not in cypher.replace("$year_from", "").replace("$year_to", "")
    if uses_range and question_id not in ("team_changes", "constructor_reliability"):
        if slots.get("year") is not None and slots.get("year_from") is None and slots.get("year_to") is None:
            slots["year_from"] = slots["year_to"] = slots["year"]
        return slots
    if question_id == "team_changes":
        if slots.get("year") and slots.get("year_from") is None:
            slots["year_from"], slots["year_to"] = slots["year"] - 1, slots["year"]
    elif question_id == "constructor_reliability":
        if slots.get("year") and slots.get("year_from") is None and slots.get("year_to") is None:
            slots["year_from"] = slots["year_to"] = slots["year"]
        elif slots.get("year_from") is not None and slots.get("year_to") is None:
            slots["year_to"] = 2024
        elif slots.get("year_to") is not None and slots.get("year_from") is None:
            slots["year_from"] = 1950
    return slots


def resolve_race(gaz, slots, race_names):
    if slots.get("race"):
        return {"status": "ok"}
    year = slots.get("year")
    if not race_names and not slots.get("circuit"):
        return {"status": "missing", "slot": "race"}
    if year is None:
        return {"status": "missing", "slot": "year"}
    races = gaz.find_races(names=race_names, year=year, circuit_id=None if race_names else slots.get("circuit"))
    if len(races) == 1:
        slots["race"] = races[0]["raceId"]
        return {"status": "ok"}
    if not races:
        what = " or ".join(race_names) if race_names else gaz.circuits[slots["circuit"]]["circuit_name"]
        return {"status": "no_race", "message": f"The knowledge graph has no {what} race in {year}."}
    return {"status": "ambiguous", "candidates": [r["raceId"] for r in races]}


def missing_required(question_id, required, slots):
    for slot in required:
        if slot == "race":
            continue
        if slots.get(slot) is None:
            return slot
    return None


def match_candidate(reply, candidates, label_fn):
    t = normalize(reply)
    m = re.fullmatch(r"(?:option |number |#)?(\d{1,2})", t)
    if m and 1 <= int(m.group(1)) <= len(candidates):
        return candidates[int(m.group(1)) - 1]
    scored = []
    for c in candidates:
        label = normalize(label_fn(c))
        words = [w for w in t.split() if len(w) > 2]
        hits = sum(1 for w in words if re.search(rf"\b{re.escape(w)}\b", label))
        scored.append((hits, c))
    scored.sort(key=lambda x: x[0], reverse=True)
    if scored and scored[0][0] > 0 and (len(scored) == 1 or scored[0][0] > scored[1][0]):
        return scored[0][1]
    return None
