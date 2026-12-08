import re

PATTERNS = {
    "podium_prediction": [
        (r"\bpredict", 6), (r"\bforecast", 6), (r"\bpodium chances?\b", 6), (r"\bchances?\b", 4),
        (r"\bprobabilit", 5), (r"\bodds\b", 4), (r"\blikely\b.*\bpodium", 5),
        (r"\bwill\b.*\b(podium|top 3|top three)\b", 6), (r"\bcould\b.*\bpodium\b", 5),
        (r"\b(can|would)\b.*\b(make|reach|get)\b.*\bpodium\b", 5),
    ],
    "home_advantage": [
        (r"\bhome\b", 5), (r"\bhome (race|grand prix|gp|crowd|soil|country|circuit|fans)\b", 3),
        (r"\bown country\b", 5), (r"\blocal (drivers?|heroes?|favourites?|favorites?)\b", 5), (r"\bin front of (their|his) (home )?(crowd|fans)\b", 5), (r"\bhome[- ]grown\b", 2), (r"\baway\b", 1), (r"\bcompatriot", 3),
    ],
    "pit_stops": [
        (r"\bpit\b", 5), (r"\bpit ?stops?\b", 2), (r"\bpitted\b", 5), (r"\bpit ?lane time\b", 3),
        (r"\bstops?\b", 2), (r"\bstrateg", 2), (r"\bfastest stop", 4), (r"\btyre change", 2),
    ],
    "qualifying_grid": [
        (r"\bpoles?\b", 4), (r"\bpole positions?\b", 2), (r"\bqualif", 3), (r"\bq3\b", 5), (r"\bq2\b", 4),
        (r"\bq1\b", 3), (r"\bgrid\b", 3), (r"\bplaces? (gained|made up)\b", 4), (r"\bgained\b", 3),
        (r"\bmade up\b.*\bplaces\b", 4), (r"\bstarting position", 3), (r"\bstarted (from|on)\b", 2),
        (r"\bfront row\b", 2), (r"\bclimb(ed|s)?\b", 3), (r"\bstarting (slot|spot|place)\b", 3), (r"\bmost positions\b", 3), (r"\bshootout\b", 3), (r"\bposition(s)? gained\b", 4), (r"\bovertak", 2),
    ],
    "head_to_head": [
        (r"\bvs\.?\b", 4), (r"\bversus\b", 4), (r"\bcompar", 4), (r"\bhead[- ]to[- ]head\b", 5),
        (r"\bteam-?mates?\b", 3), (r"\bahead (of|more)\b", 3), (r"\bbeat\b", 3), (r"\bout-?qualif", 5),
        (r"\bout-?scor", 4), (r"\bbetter (career|record|driver|season)\b", 4), (r"\bwho (was|is|had) (the )?better\b", 4),
        (r"\bfinished in front\b", 3), (r"\bside by side\b", 5), (r"\bwho (scored|got|had|won) more\b", 4), (r"\bmore often\b", 2), (r"\bagainst\b", 2), (r"\bbattle\b", 2),
    ],
    "season_history": [
        (r"\bchampions?\b", 3), (r"\bchampionship\b", 3), (r"\bstandings?\b", 3), (r"\bleader\b", 3),
        (r"\bled the\b", 3), (r"\btitle\b", 3), (r"\bhow many (drivers|teams|constructors|races|rounds)\b", 4),
        (r"\b(changed|switched|swapped|moved) teams?\b", 5), (r"\bteam changes?\b", 5), (r"\bmoved to (a )?(new|different) team", 5),
        (r"\b(race )?winners\b", 3), (r"\bwon races\b", 4), (r"\bdifferent winners\b", 5), (r"\bseasons?\b", 1),
        (r"\bwon (the )?(world |drivers'? |drivers )?(championship|title)\b", 5), (r"\bgrid size\b", 3),
        (r"\btook part\b", 2), (r"\bcalendar\b", 3), (r"\bentered\b.*\bseason\b", 3), (r"\bmost points in\b", 3),
    ],
    "race_circuit_facts": [
        (r"\bwho won the\b.*\b(grand prix|gp)\b", 5), (r"\bwinner of the\b", 4), (r"\bwon the\b.*\b(grand prix|gp)\b", 4),
        (r"\bpodium (of|at|in) the\b", 4), (r"\bwho (finished|came|was) (on the podium|second|third|2nd|3rd)\b", 4),
        (r"\btop (3|three) (at|in|of)\b", 3), (r"\bwhere is\b", 5), (r"\blocated\b", 5), (r"\blocation\b", 4),
        (r"\b(which|what) (country|city|town)\b", 4), (r"\bin which country\b", 4), (r"\bheld at\b", 4), (r"\b(held|hosted|staged|run) (at|in)\b", 3),
        (r"\bhosted\b", 3), (r"\bhow many (grands? prix|races|times)\b.*\b(held|hosted|run|staged)\b", 5),
        (r"\bmost (wins|victories|successful)\b.*\bat\b", 5), (r"\bwon the most\b.*\bat\b", 5),
        (r"\bkings? of\b", 4), (r"\bresult of the\b", 4), (r"\bfirst (race|grand prix) at\b", 4), (r"\blast (race|grand prix) at\b", 4),
        (r"\bcircuit\b", 1), (r"\btrack\b", 1), (r"\bwho won\b", 3), (r"\bwinner\b", 3), (r"\b(took|claimed|scored) (the )?victory\b", 4), (r"\bwho came (first|second|third)\b", 4),
    ],
    "constructor_performance": [
        (r"\bteam\b", 1), (r"\bconstructors?\b", 2), (r"\breliab", 5), (r"\bdnfs?\b", 3), (r"\bretire", 2),
        (r"\bfinish rate\b", 4), (r"\bwhich drivers (raced|drove|competed)\b", 5), (r"\b(drove|raced|driven) for\b", 3),
        (r"\bline-?up\b", 4), (r"\b(who were|who was) the drivers?\b", 5), (r"\bdrivers? (for|of) (the )?team\b", 4), (r"\bmechanical", 3), (r"\bbreakdowns?\b", 3), (r"\bclassified finish", 4),
    ],
    "driver_performance": [
        (r"\bpoints?\b", 1), (r"\bwins?\b", 1), (r"\bwon\b", 1), (r"\bvictor(y|ies)\b", 1), (r"\bpodiums?\b", 1),
        (r"\bcareer\b", 2), (r"\baverage finish", 2), (r"\bresults?\b", 1), (r"\bfinish(ed|es)?\b", 1),
        (r"\bstarts\b", 1), (r"\bhow (did|has|have|does)\b.*\b(do|did|done|perform|performed|go|gone|fare|fared)\b", 2),
        (r"\bhow \w+ (did|has done|performed|fared|got on)\b", 2), (r"\bfinish(ed)? in the top (3|three)\b", 3), (r"\btop[- ]three finish", 2), (r"\bperform", 1), (r"\brace by race\b", 3),
        (r"\bevery race\b", 2), (r"\bscored?\b", 1), (r"\btop[- ]?(3|three) finish", 2), (r"\brecord\b", 1),
    ],
}

OUT_OF_SCOPE = [
    r"\btyres?\b", r"\btires?\b", r"\bweather\b", r"\brain(ed|ing|y)?\b", r"\btemperature\b", r"\bsalar", r"\bearn",
    r"\bnet worth\b", r"\bpaid\b", r"\bsponsor", r"\bcontract\b", r"\btelemetry\b", r"\btop speed\b", r"\blap times?\b",
    r"\bfastest lap\b", r"\bsafety car\b", r"\bpenalt(y|ies) (were|was) given\b", r"\bgirlfriend\b", r"\bwife\b",
    r"\bnetflix\b", r"\bticket", r"\bengine supplier\b", r"\bfuel\b", r"\bdownforce\b", r"\bhorsepower\b",
    r"\bcapital of\b", r"\brecipe\b", r"\bfootball\b", r"\bsoccer\b", r"\bbasketball\b", r"\bnba\b", r"\bmotogp\b",
    r"\bnascar\b", r"\bindycar\b", r"\bformula e\b", r"\bhow old\b", r"\bborn\b", r"\bbirthday\b", r"\bheight\b",
    r"\bsprint (race|results?|points)\b", r"\blives?\b", r"\bliving\b", r"\bmarried\b", r"\bwhere (does|did) (he|she)\b",
    r"\bhobb(y|ies)\b", r"\bfavou?rite\b", r"\binstagram\b", r"\bnet ?worth\b", r"\b2025\b.*\b(champion|won|winner)\b", r"\bnext season\b", r"\bpodcast\b",
    r"\bhow much (does|did|do|is|was|will)\b.*\b(make|makes|made|earn|get paid|worth|cost|costs)\b", r"\bmoney\b", r"\bwages?\b", r"\bincome\b",
]

ENTITY_BONUS = {
    "driver_performance": lambda e: 2 if e.get("n_drivers") == 1 else 0,
    "constructor_performance": lambda e: 3 if e.get("has_constructor") and e.get("n_drivers", 0) == 0 else 0,
    "head_to_head": lambda e: 4 if e.get("n_drivers", 0) >= 2 else 0,
    "race_circuit_facts": lambda e: 3 if (e.get("has_race") or e.get("has_circuit")) and e.get("n_drivers", 0) == 0 else (1 if e.get("has_race") or e.get("has_circuit") else 0),
}


def classify(text, entities=None):
    entities = entities or {}
    t = text.lower()
    for pattern in OUT_OF_SCOPE:
        if re.search(pattern, t):
            return {"label": "out_of_scope", "score": 10, "scores": {}, "reason": f"out-of-scope pattern {pattern}"}
    scores = {}
    for label, patterns in PATTERNS.items():
        s = sum(w for p, w in patterns if re.search(p, t))
        if s > 0:
            s += ENTITY_BONUS.get(label, lambda e: 0)(entities)
        scores[label] = s
    if entities.get("n_drivers", 0) >= 2 and scores.get("head_to_head", 0) > 0 and scores.get("qualifying_grid", 0) > 0:
        if re.search(r"out-?qualif|qualif\w* (ahead|better)|ahead in qualifying|qualifying (battle|head)", t):
            scores["head_to_head"] += 5
    if entities.get("n_drivers", 0) >= 2 and re.search(r"\b(or|and|vs\.?|versus)\b", t) and max(scores.get(k, 0) for k in ("driver_performance", "season_history")) > 0:
        scores["head_to_head"] = scores.get("head_to_head", 0) + 5
    if entities.get("has_constructor") and entities.get("n_drivers", 0) == 0 and scores.get("driver_performance", 0) > 0:
        scores["constructor_performance"] = max(scores.get("constructor_performance", 0), 0) + scores["driver_performance"] + 3
        scores["driver_performance"] = 0
    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    best, best_score = ranked[0]
    if best_score <= 0:
        return {"label": "out_of_scope", "score": 0, "scores": scores, "reason": "no intent pattern matched"}
    return {"label": best, "score": best_score, "scores": scores, "reason": "highest pattern score"}


def has_intent_keyword(text):
    t = text.lower()
    return any(re.search(p, t) for patterns in PATTERNS.values() for p, _ in patterns)


def is_out_of_scope(text):
    t = text.lower()
    return any(re.search(p, t) for p in OUT_OF_SCOPE)


def is_prediction_request(text):
    t = text.lower()
    return bool(re.search(r"\b(predict|forecast)", t)) and not re.search(r"\b(champion|title|standings)", t) and not is_out_of_scope(t)
