import re
import unicodedata

DRIVER_NICKNAMES = {
    "checo": "perez", "kimi": "raikkonen", "seb": "vettel", "nando": "alonso", "schumi": "michael_schumacher",
    "lewis": "hamilton", "max": "max_verstappen", "lando": "norris", "charles": "leclerc", "oscar": "piastri",
    "danny ric": "ricciardo", "kmag": "kevin_magnussen", "hulk": "hulkenberg",
}

CONSTRUCTOR_ALIASES = {
    "red bull": "red_bull", "redbull": "red_bull", "rbr": "red_bull", "red bull racing": "red_bull",
    "mercedes": "mercedes", "mercedes amg": "mercedes", "merc": "mercedes", "amg": "mercedes",
    "ferrari": "ferrari", "scuderia ferrari": "ferrari", "mclaren": "mclaren", "williams": "williams",
    "alpine": "alpine", "aston martin": "aston_martin", "aston": "aston_martin", "haas": "haas",
    "alfa romeo": "alfa", "alfa": "alfa", "alphatauri": "alphatauri", "alpha tauri": "alphatauri",
    "visa cash app rb": "rb", "racing bulls": "rb", "rb f1": "rb", "sauber": "sauber", "kick sauber": "sauber",
    "racing point": "racing_point", "force india": "force_india", "toro rosso": "toro_rosso", "tororosso": "toro_rosso",
    "renault": "renault", "lotus f1": "lotus_f1", "brawn": "brawn", "brawn gp": "brawn", "toyota": "toyota",
    "bmw sauber": "bmw_sauber", "honda": "honda", "jordan": "jordan", "jaguar": "jaguar", "bar": "bar",
    "minardi": "minardi", "benetton": "benetton", "tyrrell": "tyrrell", "ligier": "ligier", "brabham": "brabham",
    "caterham": "caterham", "marussia": "marussia", "manor": "manor", "virgin": "virgin", "hrt": "hrt",
    "super aguri": "super_aguri", "spyker": "spyker", "midland": "mf1", "arrows": "arrows",
}

CONSTRUCTOR_OVER_DRIVER = {"mclaren", "williams", "brabham", "ligier", "tyrrell", "ferrari", "lotus", "honda"}

CIRCUIT_ALIASES = {
    "spa": "spa", "spa francorchamps": "spa", "cota": "americas", "austin": "americas", "circuit of the americas": "americas",
    "barcelona": "catalunya", "catalunya": "catalunya", "montreal": "villeneuve", "gilles villeneuve": "villeneuve",
    "melbourne": "albert_park", "albert park": "albert_park", "yas marina": "yas_marina", "abu dhabi": "yas_marina",
    "marina bay": "marina_bay", "singapore": "marina_bay", "interlagos": "interlagos", "sao paulo": "interlagos",
    "mexico city": "rodriguez", "hermanos rodriguez": "rodriguez", "sakhir": "bahrain", "bahrain": "bahrain",
    "jeddah": "jeddah", "lusail": "losail", "losail": "losail", "qatar": "losail", "las vegas": "vegas", "vegas": "vegas",
    "miami": "miami", "baku": "baku", "imola": "imola", "red bull ring": "red_bull_ring", "spielberg": "red_bull_ring",
    "a1 ring": "red_bull_ring", "hungaroring": "hungaroring", "budapest": "hungaroring", "zandvoort": "zandvoort",
    "suzuka": "suzuka", "shanghai": "shanghai", "sepang": "sepang", "kuala lumpur": "sepang", "istanbul": "istanbul",
    "istanbul park": "istanbul", "sochi": "sochi", "hockenheim": "hockenheimring", "hockenheimring": "hockenheimring",
    "nurburgring": "nurburgring", "magny cours": "magny_cours", "paul ricard": "ricard", "le castellet": "ricard",
    "portimao": "portimao", "algarve": "portimao", "mugello": "mugello", "monza": "monza", "monaco": "monaco",
    "monte carlo": "monaco", "silverstone": "silverstone", "indianapolis": "indianapolis", "estoril": "estoril",
    "adelaide": "adelaide", "kyalami": "kyalami", "jerez": "jerez", "fuji": "fuji", "valencia": "valencia",
    "yeongam": "yeongam", "korea": "yeongam", "buddh": "buddh", "india": "buddh", "imola circuit": "imola",
}

RACE_ALIASES = {
    "british": ["British"], "uk": ["British"], "britain": ["British"], "silverstone": ["British"],
    "italian": ["Italian"], "italy": ["Italian"], "german": ["German"], "germany": ["German"],
    "spanish": ["Spanish"], "spain": ["Spanish"], "brazilian": ["Brazilian", "São Paulo"], "brazil": ["Brazilian", "São Paulo"],
    "sao paulo": ["São Paulo"], "japanese": ["Japanese"], "japan": ["Japanese"], "chinese": ["Chinese"], "china": ["Chinese"],
    "us": ["United States"], "usa": ["United States"], "united states": ["United States"], "american": ["United States"],
    "austin": ["United States"], "mexican": ["Mexican", "Mexico City"], "mexico": ["Mexican", "Mexico City"],
    "mexico city": ["Mexico City"], "saudi": ["Saudi Arabian"], "saudi arabian": ["Saudi Arabian"], "abu dhabi": ["Abu Dhabi"],
    "monaco": ["Monaco"], "hungarian": ["Hungarian"], "hungary": ["Hungarian"], "belgian": ["Belgian"], "belgium": ["Belgian"],
    "austrian": ["Austrian"], "austria": ["Austrian"], "canadian": ["Canadian"], "canada": ["Canadian"], "french": ["French"],
    "france": ["French"], "dutch": ["Dutch"], "netherlands": ["Dutch"], "australian": ["Australian"], "australia": ["Australian"],
    "bahrain": ["Bahrain"], "singapore": ["Singapore"], "russian": ["Russian"], "russia": ["Russian"], "azerbaijan": ["Azerbaijan"],
    "baku": ["Azerbaijan"], "portuguese": ["Portuguese"], "portugal": ["Portuguese"], "turkish": ["Turkish"], "turkey": ["Turkish"],
    "emilia romagna": ["Emilia Romagna"], "imola": ["Emilia Romagna", "San Marino"], "san marino": ["San Marino"],
    "qatar": ["Qatar"], "miami": ["Miami"], "las vegas": ["Las Vegas"], "vegas": ["Las Vegas"], "malaysian": ["Malaysian"],
    "malaysia": ["Malaysian"], "korean": ["Korean"], "korea": ["Korean"], "indian": ["Indian"], "india": ["Indian"],
    "styrian": ["Styrian"], "tuscan": ["Tuscan"], "eifel": ["Eifel"], "sakhir": ["Sakhir"], "70th anniversary": ["70th Anniversary"],
    "european": ["European"], "europe": ["European"], "pacific": ["Pacific"], "luxembourg": ["Luxembourg"],
    "south african": ["South African"], "argentine": ["Argentine"], "swiss": ["Swiss"], "swedish": ["Swedish"],
    "detroit": ["Detroit"], "dallas": ["Dallas"], "caesars palace": ["Caesars Palace"], "pescara": ["Pescara"],
    "moroccan": ["Moroccan"],
}

DRIVER_STOPWORDS = {
    "love", "may", "will", "more", "most", "best", "young", "brown", "green", "black", "white", "bell", "ward", "price",
    "rain", "fry", "miles", "field", "grand", "prix", "race", "team", "lewis", "max", "hill", "rose", "gp", "pole",
    "wins", "winner", "points", "time", "start", "home", "away", "average", "season", "career", "march", "may",
    "driver", "drivers", "won", "know", "want", "first", "fast", "good", "long", "little", "small", "king", "law",
}

PRONOUN_DRIVER = re.compile(r"\b(he|him|his|she|her|hers)\b")
PRONOUN_TEAM = re.compile(r"\b(that team|the team|this team|that constructor|same team|that car)\b")

YEAR = r"(19[5-9]\d|20[0-2]\d)"


def normalize(text):
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = text.lower().replace("’", "'").replace("_", " ")
    text = re.sub(r"'s\b", "", text)
    text = re.sub(r"[^a-z0-9\s\-]", " ", text)
    text = text.replace("-", " ")
    return re.sub(r"\s+", " ", text).strip()


def find_word(phrase, text):
    return [m.span() for m in re.finditer(rf"(?<![a-z0-9]){re.escape(phrase)}(?![a-z0-9])", text)]


def overlaps(span, taken):
    return any(span[0] < b and a < span[1] for a, b in taken)


class Gazetteer:
    def __init__(self, drivers, constructors, circuits, races):
        self.drivers = {d["driverId"]: d for d in drivers}
        self.constructors = {c["constructorId"]: c for c in constructors}
        self.circuits = {c["circuitId"]: c for c in circuits}
        self.races = races
        self.driver_by_ref = {d["driverRef"]: d["driverId"] for d in drivers}
        self.constructor_by_ref = {c["constructorRef"]: c["constructorId"] for c in constructors}
        self.circuit_by_ref = {c["circuitRef"]: c["circuitId"] for c in circuits}
        self.full_names = {}
        self.surnames = {}
        for d in drivers:
            full = normalize(f"{d['forename']} {d['surname']}")
            self.full_names.setdefault(full, []).append(d["driverId"])
            sur = normalize(d["surname"])
            self.surnames.setdefault(sur, []).append(d["driverId"])
        self.constructor_names = {}
        for c in constructors:
            for key in {normalize(c["constructor_name"]), normalize(c["constructorRef"])}:
                self.constructor_names.setdefault(key, set()).add(c["constructorId"])
        for alias, ref in CONSTRUCTOR_ALIASES.items():
            if ref in self.constructor_by_ref:
                self.constructor_names[normalize(alias)] = {self.constructor_by_ref[ref]}
        self.circuit_names = {}
        for c in circuits:
            for key in {normalize(c["circuit_name"]), normalize(c["circuitRef"]), normalize(c.get("circuit_loc") or "")}:
                if key:
                    self.circuit_names.setdefault(key, set()).add(c["circuitId"])
        for alias, ref in CIRCUIT_ALIASES.items():
            if ref in self.circuit_by_ref:
                self.circuit_names[normalize(alias)] = {self.circuit_by_ref[ref]}
        self.race_names = sorted({r["name"] for r in races})
        self.race_keys = {}
        for name in self.race_names:
            key = normalize(name.replace(" Grand Prix", ""))
            self.race_keys.setdefault(key, set()).add(name)
        for alias, stems in RACE_ALIASES.items():
            names = {f"{s} Grand Prix" for s in stems} & set(self.race_names)
            if names:
                self.race_keys.setdefault(normalize(alias), set()).update(names)

    @classmethod
    def from_graph(cls, graph):
        drivers = graph.run(
            "MATCH (d:Driver) OPTIONAL MATCH (d)<-[:BY_DRIVER]-(r:Result)-[:FOR_RACE]->(race:Race) "
            "WITH d, count(r) AS entries, min(race.year) AS first_year, max(race.year) AS last_year "
            "RETURN d.driverId AS driverId, d.driverRef AS driverRef, d.forename AS forename, d.surname AS surname, "
            "d.code AS code, d.nationality AS nationality, toString(d.dob) AS dob, entries, first_year, last_year"
        )
        constructors = graph.run(
            "MATCH (c:Constructor) RETURN c.constructorId AS constructorId, c.constructorRef AS constructorRef, "
            "c.constructor_name AS constructor_name"
        )
        circuits = graph.run(
            "MATCH (c:Circuit) RETURN c.circuitId AS circuitId, c.circuitRef AS circuitRef, c.circuit_name AS circuit_name, "
            "c.circuit_loc AS circuit_loc, c.circuit_country AS circuit_country"
        )
        races = graph.run(
            "MATCH (r:Race)-[:AT_CIRCUIT]->(c:Circuit) RETURN r.raceId AS raceId, r.year AS year, r.round AS round, "
            "r.name AS name, toString(r.date) AS date, c.circuitId AS circuitId"
        )
        return cls(drivers, constructors, circuits, races)

    def driver_label(self, driver_id):
        d = self.drivers[driver_id]
        years = f" ({d['first_year']}–{d['last_year']}, {d['entries']} entries)" if d.get("first_year") else ""
        return f"{d['forename']} {d['surname']}{years}"

    def driver_name(self, driver_id):
        d = self.drivers[driver_id]
        return f"{d['forename']} {d['surname']}"

    def constructor_label(self, cid):
        return self.constructors[cid]["constructor_name"]

    def circuit_label(self, cid):
        c = self.circuits[cid]
        return f"{c['circuit_name']} ({c.get('circuit_loc')}, {c.get('circuit_country')})"

    def race_label(self, race_id):
        r = next(r for r in self.races if r["raceId"] == race_id)
        return f"{r['year']} {r['name']}"

    def find_races(self, names=None, year=None, circuit_id=None):
        out = []
        for r in self.races:
            if names and r["name"] not in names:
                continue
            if year and r["year"] != year:
                continue
            if circuit_id and r["circuitId"] != circuit_id:
                continue
            out.append(r)
        return sorted(out, key=lambda r: (r["year"], r["round"]))


def extract_years(text):
    out = {"years": [], "year_from": None, "year_to": None}
    m = re.search(rf"\bbetween {YEAR} and {YEAR}\b", text) or re.search(rf"\bfrom {YEAR} (?:to|until|till|through|and) {YEAR}\b", text) \
        or re.search(rf"\b{YEAR} ?(?:to|until|through) ?{YEAR}\b", text) or re.search(rf"\b{YEAR} {YEAR}\b", text)
    if m:
        a, b = sorted([int(m.group(1)), int(m.group(2))])
        out["year_from"], out["year_to"] = a, b
        out["years"] = [a, b]
        rest = text[:m.start()] + text[m.end():]
    else:
        rest = text
        m = re.search(rf"\bbefore {YEAR}\b", text)
        if m:
            out["year_to"] = int(m.group(1)) - 1
            rest = text[:m.start()] + text[m.end():]
        m = re.search(rf"\b(?:until|up to|through) {YEAR}\b", text)
        if m:
            out["year_to"] = int(m.group(1))
            rest = rest.replace(m.group(0), " ")
        m = re.search(rf"\bafter {YEAR}\b", text)
        if m:
            out["year_from"] = int(m.group(1)) + 1
            rest = rest.replace(m.group(0), " ")
        m = re.search(rf"\b(?:since|from) {YEAR}\b", text)
        if m:
            out["year_from"] = int(m.group(1))
            rest = rest.replace(m.group(0), " ")
    for y in re.findall(rf"\b{YEAR}\b", rest):
        out["years"].append(int(y))
    if out["year_from"] is not None and out["year_to"] is not None and out["years"] == [out["year_from"], out["year_to"]]:
        out["years_are_range"] = True
    return out


def extract_numbers(text):
    out = {}
    if re.search(r"\b(from|on|starting (from|on)|starts? (from|on)) pole\b", text):
        out["grid"] = 1
    m = re.search(r"\b(?:starting|starts|start|started|from|grid|lining up)\s+(?:from\s+|on\s+|in\s+|at\s+)?(?:p|position\s+|grid\s+|grid position\s+)?(\d{1,2})(?:st|nd|rd|th)?\b", text)
    if m and 0 <= int(m.group(1)) <= 30:
        out["grid"] = int(m.group(1))
    if re.search(r"\b(pit lane start|from the pit lane|starting from the pits)\b", text):
        out["grid"] = 0
    m = re.search(r"\bqualif\w*\s+(?:in\s+)?(?:p|position\s+)?(\d{1,2})(?:st|nd|rd|th)?\b", text)
    if m and 1 <= int(m.group(1)) <= 30:
        out["qualifying_position"] = int(m.group(1))
    if re.search(r"\b(took|on|qualified on|got) pole\b", text) and "qualifying_position" not in out:
        out["qualifying_position"] = 1
    m = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)? (?:in|of) the (?:drivers )?(?:championship|standings)\b", text) \
        or re.search(r"\b(?:p|position )(\d{1,2}) in the (?:drivers )?(?:championship|standings)\b", text) \
        or re.search(r"\b(?:leading|leads|leader of) the (?:drivers )?(?:championship|standings)\b()", text)
    if m:
        out["driver_position_before"] = int(m.group(1)) if m.group(1) else 1
    m = re.search(r"\b(?:team|constructor|car) (?:is |are )?(\d{1,2})(?:st|nd|rd|th)? in the constructors\b", text) \
        or re.search(r"\b(\d{1,2})(?:st|nd|rd|th)? in the constructors\b", text)
    if m:
        out["constructor_position_before"] = int(m.group(1))
    m = re.search(r"\b(\d{1,3}) (?:career |previous |grand prix |race |f1 |formula 1 )?(?:starts|races)\b", text)
    if m:
        out["career_starts"] = int(m.group(1))
    if re.search(r"\b(reached|made it to|got into|into) q3\b", text):
        out["q3_recorded"] = 1
        out["q2_recorded"] = 1
    elif re.search(r"\b(reached|made it to|got into|into) q2\b|\bout in q2\b|\beliminated in q2\b", text):
        out["q2_recorded"] = 1
    return out


def extract(raw_text, gaz):
    text = normalize(raw_text)
    taken = []
    result = {
        "drivers": [], "constructors": [], "circuits": [], "race_names": [], "race_mention": None,
        "pronoun_driver": bool(PRONOUN_DRIVER.search(text)), "pronoun_team": bool(PRONOUN_TEAM.search(text)),
    }
    gp = re.search(r"([a-z0-9][a-z0-9 ]*?)\s+(grand prix|grands prix|gp)\b", text)
    if gp:
        prefix = gp.group(1)
        best = None
        for key in sorted(gaz.race_keys, key=len, reverse=True):
            if re.search(rf"(?<![a-z0-9]){re.escape(key)}$", prefix):
                best = key
                break
        if best:
            result["race_names"] = sorted(gaz.race_keys[best])
            result["race_mention"] = best
            start = gp.start(1) + len(prefix) - len(best)
            taken.append((start, gp.end()))
    for full, ids in sorted(gaz.full_names.items(), key=lambda kv: len(kv[0]), reverse=True):
        for span in find_word(full, text):
            if not overlaps(span, taken):
                taken.append(span)
                result["drivers"].append({"mention": full, "ids": list(ids), "span": span})
    for name, ids in sorted(gaz.circuit_names.items(), key=lambda kv: len(kv[0]), reverse=True):
        if " " not in name:
            continue
        for span in find_word(name, text):
            if not overlaps(span, taken):
                taken.append(span)
                result["circuits"].append({"mention": name, "ids": sorted(ids), "span": span})
    for nick, ref in DRIVER_NICKNAMES.items():
        if ref not in gaz.driver_by_ref:
            continue
        for span in find_word(nick, text):
            if not overlaps(span, taken):
                taken.append(span)
                result["drivers"].append({"mention": nick, "ids": [gaz.driver_by_ref[ref]], "span": span})
    constructor_hits = []
    for name, ids in sorted(gaz.constructor_names.items(), key=lambda kv: len(kv[0]), reverse=True):
        if len(name) < 3 and name not in ("rb",):
            continue
        for span in find_word(name, text):
            if not overlaps(span, taken):
                constructor_hits.append((name, ids, span))
    for name, ids, span in constructor_hits:
        is_surname = name in gaz.surnames
        if is_surname and name not in CONSTRUCTOR_OVER_DRIVER and name not in CONSTRUCTOR_ALIASES:
            continue
        if not overlaps(span, taken):
            taken.append(span)
            result["constructors"].append({"mention": name, "ids": sorted(ids), "span": span})
    for sur, ids in sorted(gaz.surnames.items(), key=lambda kv: len(kv[0]), reverse=True):
        if sur in DRIVER_STOPWORDS or len(sur) < 3:
            continue
        for span in find_word(sur, text):
            if not overlaps(span, taken):
                taken.append(span)
                result["drivers"].append({"mention": sur, "ids": list(ids), "span": span})
    for token in re.findall(r"\b[A-Z]{3}\b", raw_text):
        ids = [d for d, v in gaz.drivers.items() if v.get("code") == token]
        if ids and not any(set(ids) & set(h["ids"]) for h in result["drivers"]):
            result["drivers"].append({"mention": token, "ids": ids, "span": (10_000, 10_000)})
    for name, ids in sorted(gaz.circuit_names.items(), key=lambda kv: len(kv[0]), reverse=True):
        if len(name) < 3 or " " in name:
            continue
        for span in find_word(name, text):
            if not overlaps(span, taken):
                taken.append(span)
                result["circuits"].append({"mention": name, "ids": sorted(ids), "span": span})
    result["drivers"].sort(key=lambda h: h["span"][0])
    result["constructors"].sort(key=lambda h: h["span"][0])
    result["circuits"].sort(key=lambda h: h["span"][0])
    result.update(extract_years(text))
    result.update(extract_numbers(text))
    return result


def summary(ex):
    return {
        "n_drivers": len(ex["drivers"]) + (1 if ex.get("pronoun_driver") and not ex["drivers"] else 0),
        "has_constructor": bool(ex["constructors"]) or ex.get("pronoun_team", False) and not ex["drivers"],
        "has_circuit": bool(ex["circuits"]),
        "has_race": bool(ex["race_names"]),
    }
