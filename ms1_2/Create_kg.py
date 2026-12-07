import csv
import os
import sys
import time
from datetime import date
from neo4j import GraphDatabase

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(BASE_DIR, "config.txt") 
BATCH_SIZE = 5000

def read_config(path=CONFIG_PATH):
    config = {}
    with open(path, "r", encoding="utf-8-sig") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            config[key.strip().upper()] = value.strip()
    for required in ("URI", "USERNAME", "PASSWORD"):
        if required not in config:
            raise KeyError(f"config.txt is missing the '{required}' key")
    return config


def _clean(value):
    if value is None:
        return None
    value = value.strip()
    if value == "" or value == "\\N":
        return None
    return value


def to_int(value):
    value = _clean(value)
    if value is None:
        return None
    try:
        return int(value)
    except ValueError:
        return int(float(value))


def to_float(value):
    value = _clean(value)
    return None if value is None else float(value)


def to_str(value):
    return _clean(value)


def to_date(value):
    value = _clean(value)
    return None if value is None else date.fromisoformat(value)


def props(**kwargs):
    result = {}
    for key, value in kwargs.items():
        if value is not None:
            result[key] = value
    return result


def read_csv(filename):
    path = os.path.join(BASE_DIR, filename)
    with open(path, "r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def build_drivers(rows):
    return [{
        "id": to_int(r["driverId"]),
        "props": props(
            driverId= to_int(r["driverId"]),
            driverRef= to_str(r["driverRef"]),
            number= to_int(r["number"]),
            code= to_str(r["code"]),
            forename= to_str(r["forename"]),
            surname= to_str(r["surname"]),
            dob= to_date(r["dob"]),
            nationality= to_str(r["nationality"]),
        ),
    } for r in rows]


def build_constructors(rows):
    return [{
        "id": to_int(r["constructorId"]),
        "props": props(
            constructorId= to_int(r["constructorId"]),
            constructorRef= to_str(r["constructorRef"]),
            constructor_name= to_str(r["name"]),
            constructor_nationality= to_str(r["nationality"]),
        ),
    } for r in rows]


def build_circuits(rows):
    return [{
        "id": to_int(r["circuitId"]),
        "props": props(
            circuitId= to_int(r["circuitId"]),
            circuitRef= to_str(r["circuitRef"]),
            circuit_name= to_str(r["name"]),
            circuit_loc= to_str(r["location"]),
            circuit_country= to_str(r["country"]),
            lat= to_float(r["lat"]),
            lng= to_float(r["lng"]),
            alt= to_int(r["alt"]),
        ),
    } for r in rows]


def build_seasons(rows):
    return [{
        "id": to_int(r["year"]),
        "props": props(year= to_int(r["year"])),
    } for r in rows]


def build_status(rows):
    return [{
        "id": to_int(r["statusId"]),
        "props": props(
            statusId= to_int(r["statusId"]),
            status= to_str(r["status"]),
        ),
    } for r in rows]


def build_races(rows):
    return [{
        "id": to_int(r["raceId"]),
        "circuitId": to_int(r["circuitId"]),
        "year": to_int(r["year"]),
        "props": props(
            raceId= to_int(r["raceId"]),
            year= to_int(r["year"]),
            round= to_int(r["round"]),
            name= to_str(r["name"]),
            date= to_date(r["date"]),
            time= to_str(r["time"]),
        ),
    } for r in rows]


def build_results(rows):
    return [{
        "id": to_int(r["resultId"]),
        "raceId": to_int(r["raceId"]),
        "driverId": to_int(r["driverId"]),
        "constructorId": to_int(r["constructorId"]),
        "statusId": to_int(r["statusId"]),
        "props": props(
            resultId= to_int(r["resultId"]),
            number= to_int(r["number"]),
            grid= to_int(r["grid"]),
            position= to_int(r["position"]),
            positionText= to_str(r["positionText"]),
            positionOrder= to_int(r["positionOrder"]),
            points= to_float(r["points"]),
            laps= to_int(r["laps"]),
            time= to_str(r["time"]),
            milliseconds= to_int(r["milliseconds"]),
            fastestLap= to_int(r["fastestLap"]),
            rank= to_int(r["rank"]),
            fastestLapTime= to_str(r["fastestLapTime"]),
            fastestLapSpeed= to_float(r["fastestLapSpeed"]),
        ),
    } for r in rows]


def build_qualifying(rows):
    return [{
        "id": to_int(r["qualifyId"]),
        "raceId": to_int(r["raceId"]),
        "driverId": to_int(r["driverId"]),
        "constructorId": to_int(r["constructorId"]),
        "props": props(
            qualifyId= to_int(r["qualifyId"]),
            number= to_int(r["number"]),
            position= to_int(r["position"]),
            q1= to_str(r["q1"]),
            q2= to_str(r["q2"]),
            q3= to_str(r["q3"]),
        ),
    } for r in rows]


def build_pit_stops(rows):
    out = []
    for r in rows:
        race_id = to_int(r["raceId"])
        driver_id = to_int(r["driverId"])
        stop = to_int(r["stop"])
        event_id = f"{race_id}:{driver_id}:{stop}"
        out.append({
            "id": event_id,
            "raceId": race_id,
            "driverId": driver_id,
            "props": props(
                eventId= event_id,
                stop= stop,
                lap= to_int(r["lap"]),
                time= to_str(r["time"]),
                duration= to_str(r["duration"]),
                milliseconds= to_int(r["milliseconds"]),
            ),
        })
    return out


CONSTRAINTS = [
    ("driver_id", "Driver", "driverId"),
    ("constructor_id", "Constructor", "constructorId"),
    ("circuit_id", "Circuit", "circuitId"),
    ("season_year", "Season", "year"),
    ("status_id", "Status", "statusId"),
    ("race_id", "Race", "raceId"),
    ("result_id", "Result", "resultId"),
    ("qualifying_id", "Qualifying", "qualifyId"),
    ("pitstop_id", "PitStop", "eventId"),
]


def create_constraints(session):
    for name, label, key in CONSTRAINTS:
        session.run(
            f"CREATE CONSTRAINT {name} IF NOT EXISTS "
            f"FOR (n:{label}) REQUIRE n.{key} IS UNIQUE"
        ).consume()
    session.run("CALL db.awaitIndexes(300)").consume()


def run_batched(session, query, rows):
    for i in range(0, len(rows), BATCH_SIZE):
        batch = rows[i:i + BATCH_SIZE]
        session.execute_write(lambda tx, b=batch: tx.run(query, rows=b).consume())


def merge_nodes(session, label, key, rows):
    query = (
        f"UNWIND $rows AS row "
        f"MERGE (n:{label} {{{key}: row.id}}) "
        f"SET n += row.props"
    )
    run_batched(session, query, rows)
    print(f"  {label}: {len(rows)} nodes merged")


def merge_rels(session, src_label, src_key, rel_type, dst_label, dst_key, fk_field, rows):
    linked = [{"id": r["id"], "fk": r[fk_field]} for r in rows if r.get(fk_field) is not None]
    query = (
        f"UNWIND $rows AS row "
        f"MATCH (a:{src_label} {{{src_key}: row.id}}) "
        f"MATCH (b:{dst_label} {{{dst_key}: row.fk}}) "
        f"MERGE (a)-[:{rel_type}]->(b)"
    )
    run_batched(session, query, linked)
    print(f"  (:{src_label})-[:{rel_type}]->(:{dst_label}): {len(linked)} merged")


def main():
    start = time.time()
    config = read_config()
    database = config.get("DATABASE") or None 

    print("Reading CSV files")
    drivers = build_drivers(read_csv("drivers.csv"))
    constructors = build_constructors(read_csv("constructors.csv"))
    circuits = build_circuits(read_csv("circuits.csv"))
    seasons = build_seasons(read_csv("seasons.csv"))
    statuses = build_status(read_csv("status.csv"))
    races = build_races(read_csv("races.csv"))
    results = build_results(read_csv("results.csv"))
    qualifying = build_qualifying(read_csv("qualifying.csv"))
    pit_stops = build_pit_stops(read_csv("pit_stops.csv"))

    driver = GraphDatabase.driver(config["URI"], auth=(config["USERNAME"], config["PASSWORD"]))

    try:
        driver.verify_connectivity()
        session_kwargs = {"database": database} if database else {}
        with driver.session(**session_kwargs) as session:
            print("Creating uniqueness constraints")
            create_constraints(session)

            print("Creating entity nodes")
            merge_nodes(session, "Driver", "driverId", drivers)
            merge_nodes(session, "Constructor", "constructorId", constructors)
            merge_nodes(session, "Circuit", "circuitId", circuits)
            merge_nodes(session, "Season", "year", seasons)
            merge_nodes(session, "Status", "statusId", statuses)
            merge_nodes(session, "Race", "raceId", races)

            print("Creating Race relationships")
            merge_rels(session, "Race", "raceId", "AT_CIRCUIT", "Circuit", "circuitId", "circuitId", races)
            merge_rels(session, "Race", "raceId", "IN_SEASON", "Season", "year", "year", races)

            print("Creating Result fact nodes")
            merge_nodes(session, "Result", "resultId", results)
            merge_rels(session, "Result", "resultId", "FOR_RACE", "Race", "raceId", "raceId", results)
            merge_rels(session, "Result", "resultId", "BY_DRIVER", "Driver", "driverId", "driverId", results)
            merge_rels(session, "Result", "resultId", "FOR_CONSTRUCTOR", "Constructor", "constructorId", "constructorId", results)
            merge_rels(session, "Result", "resultId", "HAS_STATUS", "Status", "statusId", "statusId", results)

            print("Creating Qualifying fact nodes")
            merge_nodes(session, "Qualifying", "qualifyId", qualifying)
            merge_rels(session, "Qualifying", "qualifyId", "FOR_RACE", "Race", "raceId", "raceId", qualifying)
            merge_rels(session, "Qualifying", "qualifyId", "BY_DRIVER", "Driver", "driverId", "driverId", qualifying)
            merge_rels(session, "Qualifying", "qualifyId", "FOR_CONSTRUCTOR", "Constructor", "constructorId", "constructorId", qualifying)

            print("Creating PitStop fact nodes")
            merge_nodes(session, "PitStop", "eventId", pit_stops)
            merge_rels(session, "PitStop", "eventId", "FOR_RACE", "Race", "raceId", "raceId", pit_stops)
            merge_rels(session, "PitStop", "eventId", "BY_DRIVER", "Driver", "driverId", "driverId", pit_stops)

            n_nodes = session.run("MATCH (n) RETURN count(n) AS c").single()["c"]
            n_rels = session.run("MATCH ()-[r]->() RETURN count(r) AS c").single()["c"]
            print(f"\nGraph now has {n_nodes} nodes and {n_rels} relationships " f"(expected 51113 and 163510)")
    finally:
        driver.close()

    print(f"Done in {time.time() - start:.1f} s")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise
