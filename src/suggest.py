def other_year(year):
    return year - 1 if year >= 2024 else year + 1


def suggestions(turn, gaz, k=3):
    slots = turn.get("slots") or {}
    qid = turn.get("question_id")
    year = slots.get("year")
    out = []
    if slots.get("driver_a") and slots.get("driver_b"):
        a, b = gaz.driver_name(slots["driver_a"]), gaz.driver_name(slots["driver_b"])
        out += [f"Predict {a} at the next race", f"Predict {b} at the next race"]
    elif slots.get("driver"):
        name = gaz.driver_name(slots["driver"])
        last = gaz.drivers[slots["driver"]].get("last_year")
        if year:
            out.append(f"And in {other_year(year)}?")
            if qid != "driver_season_results":
                out.append(f"Show {name}'s race-by-race results in {year}")
        elif last:
            out.append(f"How many podiums did {name} get in {last}?")
        out.append(f"How does {name} perform at their home Grand Prix?")
        out.append(f"Predict {name} at the next race")
    elif slots.get("race"):
        race = gaz.race_label(slots["race"])
        race_year = next((r["year"] for r in gaz.races if r["raceId"] == slots["race"]), None)
        if qid != "race_result":
            out.append(f"Who won the {race}?")
        if qid != "race_fastest_pit_stops" and race_year and race_year >= 2011:
            out.append(f"What was the fastest pit stop at the {race}?")
        if race_year:
            out.append(f"List the race winners of {race_year}")
    elif slots.get("constructor"):
        team = gaz.constructor_label(slots["constructor"])
        y = year or slots.get("year_to")
        if y:
            if qid != "constructor_drivers":
                out.append(f"Which drivers raced for {team} in {y}?")
            out.append(f"How reliable was {team} in {other_year(y)}?")
    elif year:
        out.append(f"And in {other_year(year)}?")
        if qid != "season_race_winners":
            out.append(f"List the race winners of {year}")
    seen = set()
    return [q for q in out if not (q in seen or seen.add(q))][:k]
