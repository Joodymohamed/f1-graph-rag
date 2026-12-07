import re

from src.home_map import HOME_MAP

NON_STARTS = ["Did not qualify", "Did not prequalify", "Withdrew"]
RANGE = "($year_from IS NULL OR r.year >= $year_from) AND ($year_to IS NULL OR r.year <= $year_to)"
DRIVER = "d.forename + ' ' + d.surname"
IS_HOME = "ANY(m IN $home_map WHERE m.nationality = d.nationality AND ci.circuit_country IN m.countries)"

GP_ONLY = "Points are Grand Prix points only (sprint races are not in the knowledge graph) and are summed as awarded, without historical dropped-score rules."
STARTS_RULE = "Starts exclude entries with status Did not qualify, Did not prequalify or Withdrew."

TEMPLATES = {
    "driver_season_summary": {
        "intent": "driver_performance",
        "question": "A driver's points, wins, podiums and average finish in one season",
        "example": "How many podiums did Leclerc get in 2022?",
        "required": ["driver", "year"],
        "hops": 2,
        "new": False,
        "scope": f"{GP_ONLY} {STARTS_RULE} Podiums = finishing positionOrder 1-3.",
        "cypher": f"""
MATCH (d:Driver {{driverId: $driver_id}})<-[:BY_DRIVER]-(res:Result)-[:FOR_RACE]->(r:Race)-[:IN_SEASON]->(:Season {{year: $year}})
MATCH (res)-[:HAS_STATUS]->(st:Status)
MATCH (res)-[:FOR_CONSTRUCTOR]->(c:Constructor)
RETURN {DRIVER} AS Driver, r.year AS Season, collect(DISTINCT c.constructor_name) AS Constructors,
       count(DISTINCT CASE WHEN NOT st.status IN $non_starts THEN r END) AS Starts,
       sum(res.points) AS Points,
       count(DISTINCT CASE WHEN res.position = 1 THEN r END) AS Wins,
       count(DISTINCT CASE WHEN res.positionOrder <= 3 THEN r END) AS Podiums,
       round(avg(CASE WHEN NOT st.status IN $non_starts THEN res.positionOrder END), 2) AS Avg_Finish
LIMIT 1""",
    },
    "driver_career_summary": {
        "intent": "driver_performance",
        "question": "A driver's career totals (starts, wins, podiums, points), optionally within a year range",
        "example": "How many podiums has Fernando Alonso scored in his career?",
        "required": ["driver"],
        "hops": 1,
        "new": True,
        "scope": f"{GP_ONLY} {STARTS_RULE} Covers 1950-2024 unless a year range is given; when a range is given, First_Season and Last_Season are the first and last seasons inside that range, not the driver's whole career.",
        "cypher": f"""
MATCH (d:Driver {{driverId: $driver_id}})<-[:BY_DRIVER]-(res:Result)-[:FOR_RACE]->(r:Race)
WHERE {RANGE}
MATCH (res)-[:HAS_STATUS]->(st:Status)
RETURN {DRIVER} AS Driver, min(r.year) AS First_Season, max(r.year) AS Last_Season,
       count(DISTINCT CASE WHEN NOT st.status IN $non_starts THEN r END) AS Starts,
       count(DISTINCT CASE WHEN res.position = 1 THEN r END) AS Wins,
       count(DISTINCT CASE WHEN res.positionOrder <= 3 THEN r END) AS Podiums,
       sum(res.points) AS Points,
       count(DISTINCT CASE WHEN st.status = 'Finished' OR st.status STARTS WITH '+' THEN r END) AS Classified_Finishes
LIMIT 1""",
    },
    "driver_at_circuit": {
        "intent": "driver_performance",
        "question": "A driver's starts, wins, podiums and average finish at one circuit, optionally within a period",
        "example": "How many wins did Hamilton have at Silverstone before 2020?",
        "required": ["driver", "circuit"],
        "hops": 2,
        "new": False,
        "scope": f"{STARTS_RULE} Average finish uses positionOrder over starts only.",
        "cypher": f"""
MATCH (d:Driver {{driverId: $driver_id}})<-[:BY_DRIVER]-(res:Result)-[:FOR_RACE]->(r:Race)-[:AT_CIRCUIT]->(ci:Circuit {{circuitId: $circuit_id}})
WHERE {RANGE}
MATCH (res)-[:HAS_STATUS]->(st:Status)
WITH d, ci, r, res, st WHERE NOT st.status IN $non_starts
RETURN {DRIVER} AS Driver, ci.circuit_name AS Circuit, min(r.year) AS First_Year, max(r.year) AS Last_Year,
       count(DISTINCT r) AS Starts,
       count(DISTINCT CASE WHEN res.position = 1 THEN r END) AS Wins,
       count(DISTINCT CASE WHEN res.positionOrder <= 3 THEN r END) AS Podiums,
       min(res.positionOrder) AS Best_Finish,
       round(avg(res.positionOrder), 2) AS Avg_Finish
LIMIT 1""",
    },
    "driver_season_results": {
        "intent": "driver_performance",
        "question": "A driver's race-by-race results in one season",
        "example": "Show me Leclerc's results in every race of 2022",
        "required": ["driver", "year"],
        "hops": 2,
        "new": True,
        "graphical": True,
        "scope": "One row per race entry; Finish is the official position text (R = retired, D = disqualified, W = withdrew, N = not classified, F = failed to qualify).",
        "cypher": f"""
MATCH (d:Driver {{driverId: $driver_id}})<-[:BY_DRIVER]-(res:Result)-[:FOR_RACE]->(r:Race)-[:IN_SEASON]->(:Season {{year: $year}})
MATCH (res)-[:FOR_CONSTRUCTOR]->(c:Constructor)
MATCH (res)-[:HAS_STATUS]->(st:Status)
RETURN {DRIVER} AS Driver, r.round AS Round, r.name AS Race, c.constructor_name AS Constructor,
       res.grid AS Grid, res.positionText AS Finish, res.points AS Points, st.status AS Status
ORDER BY Round
LIMIT 30""",
        "subgraph": """
MATCH p1 = (d:Driver {driverId: $driver_id})<-[:BY_DRIVER]-(res:Result)-[:FOR_RACE]->(r:Race)-[:IN_SEASON]->(:Season {year: $year})
MATCH p2 = (res)-[:FOR_CONSTRUCTOR]->(:Constructor)
MATCH p3 = (res)-[:HAS_STATUS]->(:Status)
RETURN p1, p2, p3
LIMIT 30""",
    },
    "constructor_season_summary": {
        "intent": "constructor_performance",
        "question": "A constructor's points, wins and podium finishes in one season",
        "example": "How many points did Ferrari score in 2019?",
        "required": ["constructor", "year"],
        "hops": 2,
        "new": True,
        "scope": f"{GP_ONLY} Points are summed from race results (constructor standings tables are not in the graph). Podium_Finishes counts cars, so a 1-2 counts twice.",
        "cypher": """
MATCH (c:Constructor {constructorId: $constructor_id})<-[:FOR_CONSTRUCTOR]-(res:Result)-[:FOR_RACE]->(r:Race)-[:IN_SEASON]->(:Season {year: $year})
RETURN c.constructor_name AS Constructor, r.year AS Season, count(DISTINCT r) AS Races, count(res) AS Entries,
       sum(res.points) AS Points,
       count(DISTINCT CASE WHEN res.position = 1 THEN r END) AS Wins,
       count(CASE WHEN res.positionOrder <= 3 THEN 1 END) AS Podium_Finishes
LIMIT 1""",
    },
    "constructor_reliability": {
        "intent": "constructor_performance",
        "question": "Reliability (share of race starts with a classified finish) of a constructor, or a ranking of constructors, over a period",
        "example": "How reliable was Williams between 2014 and 2021?",
        "required": ["year_from", "year_to"],
        "hops": 2,
        "new": False,
        "scope": f"Reliability = classified finishes (status Finished or +N Laps) / race starts. {STARTS_RULE} Disqualified and Not classified count as not classified. Without a constructor, only teams with at least 40 starts are ranked.",
        "cypher": """
MATCH (res:Result)-[:FOR_RACE]->(r:Race)
WHERE r.year >= $year_from AND r.year <= $year_to
MATCH (res)-[:FOR_CONSTRUCTOR]->(c:Constructor)
WHERE $constructor_id IS NULL OR c.constructorId = $constructor_id
MATCH (res)-[:HAS_STATUS]->(st:Status)
WITH c, res, st WHERE NOT st.status IN $non_starts
WITH c, count(res) AS Starts, sum(CASE WHEN st.status = 'Finished' OR st.status STARTS WITH '+' THEN 1 ELSE 0 END) AS Classified
WHERE $constructor_id IS NOT NULL OR Starts >= 40
RETURN c.constructor_name AS Constructor, $year_from AS From_Year, $year_to AS To_Year, Starts, Classified,
       Starts - Classified AS Not_Classified, round(toFloat(Classified) / Starts, 4) AS Reliability
ORDER BY Reliability DESC, Constructor
LIMIT 15""",
    },
    "constructor_drivers": {
        "intent": "constructor_performance",
        "question": "Which drivers raced for a constructor in a season, with entries and points",
        "example": "Which drivers raced for McLaren in 2012?",
        "required": ["constructor", "year"],
        "hops": 2,
        "new": True,
        "graphical": True,
        "scope": "Entries are race entries for that constructor in that season.",
        "cypher": f"""
MATCH (c:Constructor {{constructorId: $constructor_id}})<-[:FOR_CONSTRUCTOR]-(res:Result)-[:FOR_RACE]->(r:Race)-[:IN_SEASON]->(:Season {{year: $year}})
MATCH (res)-[:BY_DRIVER]->(d:Driver)
RETURN c.constructor_name AS Constructor, r.year AS Season, {DRIVER} AS Driver, count(DISTINCT r) AS Entries,
       sum(res.points) AS Points, min(res.positionOrder) AS Best_Finish
ORDER BY Entries DESC, Points DESC
LIMIT 10""",
        "subgraph": """
MATCH p1 = (c:Constructor {constructorId: $constructor_id})<-[:FOR_CONSTRUCTOR]-(res:Result)-[:FOR_RACE]->(r:Race)-[:IN_SEASON]->(:Season {year: $year})
MATCH p2 = (res)-[:BY_DRIVER]->(:Driver)
RETURN p1, p2
LIMIT 40""",
    },
    "constructor_at_circuit": {
        "intent": "constructor_performance",
        "question": "A constructor's wins, podium finishes and best result at one circuit",
        "example": "How many times has Red Bull won at Monza?",
        "required": ["constructor", "circuit"],
        "hops": 2,
        "new": True,
        "scope": "Podium_Finishes counts cars. Winning_Years lists seasons with a win.",
        "cypher": f"""
MATCH (c:Constructor {{constructorId: $constructor_id}})<-[:FOR_CONSTRUCTOR]-(res:Result)-[:FOR_RACE]->(r:Race)-[:AT_CIRCUIT]->(ci:Circuit {{circuitId: $circuit_id}})
WHERE {RANGE}
WITH c, ci, r, res ORDER BY r.year
RETURN c.constructor_name AS Constructor, ci.circuit_name AS Circuit, count(DISTINCT r) AS Races,
       count(DISTINCT CASE WHEN res.position = 1 THEN r END) AS Wins,
       count(CASE WHEN res.positionOrder <= 3 THEN 1 END) AS Podium_Finishes,
       min(res.positionOrder) AS Best_Finish,
       collect(DISTINCT CASE WHEN res.position = 1 THEN r.year END) AS Winning_Years
LIMIT 1""",
    },
    "teammate_head_to_head": {
        "intent": "head_to_head",
        "question": "How often each of two drivers finished ahead when they were teammates",
        "example": "Who finished ahead more often, Norris or Ricciardo at McLaren?",
        "required": ["driver_a", "driver_b"],
        "hops": 3,
        "new": False,
        "scope": "Only races where both drivers drove for the same constructor; ahead = better positionOrder.",
        "cypher": """
MATCH (a:Driver {driverId: $driver_a})<-[:BY_DRIVER]-(ra:Result)-[:FOR_RACE]->(r:Race)<-[:FOR_RACE]-(rb:Result)-[:BY_DRIVER]->(b:Driver {driverId: $driver_b})
MATCH (ra)-[:FOR_CONSTRUCTOR]->(c:Constructor)<-[:FOR_CONSTRUCTOR]-(rb)
WHERE $constructor_id IS NULL OR c.constructorId = $constructor_id
RETURN c.constructor_name AS Constructor, a.forename + ' ' + a.surname AS Driver_A, b.forename + ' ' + b.surname AS Driver_B,
       count(DISTINCT r) AS Shared_Races, min(r.year) AS From_Year, max(r.year) AS To_Year,
       sum(CASE WHEN ra.positionOrder < rb.positionOrder THEN 1 ELSE 0 END) AS Driver_A_Ahead,
       sum(CASE WHEN rb.positionOrder < ra.positionOrder THEN 1 ELSE 0 END) AS Driver_B_Ahead
ORDER BY Shared_Races DESC
LIMIT 10""",
    },
    "qualifying_head_to_head": {
        "intent": "head_to_head",
        "question": "Qualifying head-to-head between two teammates",
        "example": "Who out-qualified whom between Vettel and Leclerc?",
        "required": ["driver_a", "driver_b"],
        "hops": 3,
        "new": True,
        "scope": "Qualifying data exists from 1994 and is complete from 2003. Only sessions where both drove for the same constructor.",
        "cypher": """
MATCH (a:Driver {driverId: $driver_a})<-[:BY_DRIVER]-(qa:Qualifying)-[:FOR_RACE]->(r:Race)<-[:FOR_RACE]-(qb:Qualifying)-[:BY_DRIVER]->(b:Driver {driverId: $driver_b})
MATCH (qa)-[:FOR_CONSTRUCTOR]->(c:Constructor)<-[:FOR_CONSTRUCTOR]-(qb)
WHERE $constructor_id IS NULL OR c.constructorId = $constructor_id
RETURN c.constructor_name AS Constructor, a.forename + ' ' + a.surname AS Driver_A, b.forename + ' ' + b.surname AS Driver_B,
       count(DISTINCT r) AS Shared_Sessions, min(r.year) AS From_Year, max(r.year) AS To_Year,
       sum(CASE WHEN qa.position < qb.position THEN 1 ELSE 0 END) AS Driver_A_Ahead,
       sum(CASE WHEN qb.position < qa.position THEN 1 ELSE 0 END) AS Driver_B_Ahead
ORDER BY Shared_Sessions DESC
LIMIT 10""",
    },
    "season_points_comparison": {
        "intent": "head_to_head",
        "question": "Points, wins and podiums of two drivers in one season",
        "example": "Compare Hamilton and Rosberg's points in 2016",
        "required": ["driver_a", "driver_b", "year"],
        "hops": 2,
        "new": True,
        "scope": GP_ONLY,
        "cypher": f"""
MATCH (d:Driver)<-[:BY_DRIVER]-(res:Result)-[:FOR_RACE]->(r:Race)-[:IN_SEASON]->(:Season {{year: $year}})
WHERE d.driverId IN [$driver_a, $driver_b]
RETURN {DRIVER} AS Driver, r.year AS Season, count(DISTINCT r) AS Entries, sum(res.points) AS Points,
       count(DISTINCT CASE WHEN res.position = 1 THEN r END) AS Wins,
       count(DISTINCT CASE WHEN res.positionOrder <= 3 THEN r END) AS Podiums
ORDER BY Points DESC
LIMIT 2""",
    },
    "career_comparison": {
        "intent": "head_to_head",
        "question": "Career totals of two drivers side by side",
        "example": "Who had the better career, Prost or Senna?",
        "required": ["driver_a", "driver_b"],
        "hops": 1,
        "new": True,
        "scope": f"{GP_ONLY} {STARTS_RULE}",
        "cypher": f"""
MATCH (d:Driver)<-[:BY_DRIVER]-(res:Result)-[:FOR_RACE]->(r:Race)
WHERE d.driverId IN [$driver_a, $driver_b] AND {RANGE}
MATCH (res)-[:HAS_STATUS]->(st:Status)
RETURN {DRIVER} AS Driver, min(r.year) AS First_Season, max(r.year) AS Last_Season,
       count(DISTINCT CASE WHEN NOT st.status IN $non_starts THEN r END) AS Starts,
       count(DISTINCT CASE WHEN res.position = 1 THEN r END) AS Wins,
       count(DISTINCT CASE WHEN res.positionOrder <= 3 THEN r END) AS Podiums,
       sum(res.points) AS Points
ORDER BY Wins DESC
LIMIT 2""",
    },
    "race_result": {
        "intent": "race_circuit_facts",
        "question": "Winner and podium of one race",
        "example": "Who won the 2019 German Grand Prix?",
        "required": ["race"],
        "hops": 2,
        "new": True,
        "graphical": True,
        "scope": "Top three by official classification (positionOrder).",
        "cypher": f"""
MATCH (res:Result)-[:FOR_RACE]->(r:Race {{raceId: $race_id}})-[:AT_CIRCUIT]->(ci:Circuit)
WHERE res.positionOrder <= 3
MATCH (res)-[:BY_DRIVER]->(d:Driver)
MATCH (res)-[:FOR_CONSTRUCTOR]->(c:Constructor)
RETURN r.year AS Season, r.name AS Race, ci.circuit_name AS Circuit, res.positionOrder AS Position, {DRIVER} AS Driver,
       c.constructor_name AS Constructor, res.grid AS Grid, res.time AS Race_Time
ORDER BY Position
LIMIT 5""",
        "subgraph": """
MATCH p1 = (res:Result)-[:FOR_RACE]->(r:Race {raceId: $race_id})-[:AT_CIRCUIT]->(:Circuit)
WHERE res.positionOrder <= 3
MATCH p2 = (res)-[:BY_DRIVER]->(:Driver)
MATCH p3 = (res)-[:FOR_CONSTRUCTOR]->(:Constructor)
RETURN p1, p2, p3
LIMIT 10""",
    },
    "circuit_races": {
        "intent": "race_circuit_facts",
        "question": "Which races were held at a circuit and in which years",
        "example": "How many Grands Prix have been held at Suzuka?",
        "required": ["circuit"],
        "hops": 1,
        "new": True,
        "scope": "Counts World Championship races in the graph (1950-2024).",
        "cypher": f"""
MATCH (r:Race)-[:AT_CIRCUIT]->(ci:Circuit {{circuitId: $circuit_id}})
WHERE {RANGE}
WITH ci, r ORDER BY r.year, r.round
WITH ci, collect(r.year) AS Years, collect(DISTINCT r.name) AS Race_Names
RETURN ci.circuit_name AS Circuit, size(Years) AS Races_Held, Years[0] AS First_Year, Years[-1] AS Last_Year, Race_Names, Years
LIMIT 1""",
    },
    "circuit_location": {
        "intent": "race_circuit_facts",
        "question": "Where a circuit is located",
        "example": "Where is the Interlagos circuit located?",
        "required": ["circuit"],
        "hops": 1,
        "new": True,
        "scope": "Location, country and coordinates as stored on the Circuit node.",
        "cypher": """
MATCH (ci:Circuit {circuitId: $circuit_id})
OPTIONAL MATCH (r:Race)-[:AT_CIRCUIT]->(ci)
RETURN ci.circuit_name AS Circuit, ci.circuit_loc AS Location, ci.circuit_country AS Country, ci.lat AS Latitude,
       ci.lng AS Longitude, ci.alt AS Altitude_m, count(r) AS Races_Held
LIMIT 1""",
    },
    "circuit_top_winners": {
        "intent": "race_circuit_facts",
        "question": "Drivers with the most wins at a circuit",
        "example": "Which driver has won the most races at Monaco?",
        "required": ["circuit"],
        "hops": 2,
        "new": True,
        "scope": "A win = position 1. Optional year range applies.",
        "cypher": f"""
MATCH (res:Result)-[:FOR_RACE]->(r:Race)-[:AT_CIRCUIT]->(ci:Circuit {{circuitId: $circuit_id}})
WHERE res.position = 1 AND {RANGE}
MATCH (res)-[:BY_DRIVER]->(d:Driver)
WITH ci, d, r ORDER BY r.year
RETURN ci.circuit_name AS Circuit, {DRIVER} AS Driver, count(DISTINCT r) AS Wins, collect(r.year) AS Winning_Years
ORDER BY Wins DESC, Driver
LIMIT 5""",
    },
    "driver_poles": {
        "intent": "qualifying_grid",
        "question": "A driver's pole positions in a season, period or career",
        "example": "How many pole positions did Senna get in 1988?",
        "required": ["driver"],
        "hops": 1,
        "new": True,
        "scope": "Pole = P1 in qualifying (Qualifying nodes), not grid P1, so grid penalties and sprint-set grids are ignored. Qualifying data is missing before 1994 and incomplete before 2003.",
        "cypher": f"""
MATCH (d:Driver {{driverId: $driver_id}})<-[:BY_DRIVER]-(q:Qualifying)-[:FOR_RACE]->(r:Race)
WHERE ($year IS NULL OR r.year = $year) AND {RANGE}
RETURN {DRIVER} AS Driver, min(r.year) AS From_Year, max(r.year) AS To_Year, count(q) AS Qualifying_Sessions,
       sum(CASE WHEN q.position = 1 THEN 1 ELSE 0 END) AS Poles
LIMIT 1""",
    },
    "season_pole_leaders": {
        "intent": "qualifying_grid",
        "question": "Drivers with the most pole positions in a season",
        "example": "Who took the most poles in 2023?",
        "required": ["year"],
        "hops": 2,
        "new": True,
        "scope": "Pole = P1 in qualifying. Qualifying data is missing before 1994 and incomplete before 2003.",
        "cypher": f"""
MATCH (q:Qualifying)-[:FOR_RACE]->(r:Race)-[:IN_SEASON]->(:Season {{year: $year}})
WHERE q.position = 1
MATCH (q)-[:BY_DRIVER]->(d:Driver)
MATCH (q)-[:FOR_CONSTRUCTOR]->(c:Constructor)
RETURN r.year AS Season, {DRIVER} AS Driver, collect(DISTINCT c.constructor_name) AS Constructors, count(DISTINCT r) AS Poles
ORDER BY Poles DESC, Driver
LIMIT 10""",
    },
    "race_grid_gains": {
        "intent": "qualifying_grid",
        "question": "Drivers who gained the most places from grid to finish in one race",
        "example": "Which driver gained the most places from the grid at Monza in 2021?",
        "required": ["race"],
        "hops": 1,
        "new": True,
        "scope": "Places gained = grid slot minus finishing position, classified finishers only; pit-lane starters (grid 0) are excluded.",
        "cypher": f"""
MATCH (res:Result)-[:FOR_RACE]->(r:Race {{raceId: $race_id}})
WHERE res.grid > 0 AND res.position IS NOT NULL
MATCH (res)-[:BY_DRIVER]->(d:Driver)
RETURN r.year AS Season, r.name AS Race, {DRIVER} AS Driver, res.grid AS Grid, res.position AS Finish,
       res.grid - res.position AS Places_Gained
ORDER BY Places_Gained DESC, Finish
LIMIT 5""",
    },
    "driver_q3_appearances": {
        "intent": "qualifying_grid",
        "question": "How many times a driver reached Q3",
        "example": "How many times did Albon reach Q3 in 2022?",
        "required": ["driver"],
        "hops": 1,
        "new": True,
        "scope": "Q3 exists from 2006 (knockout qualifying); a Q3 appearance = a recorded Q3 time.",
        "cypher": f"""
MATCH (d:Driver {{driverId: $driver_id}})<-[:BY_DRIVER]-(q:Qualifying)-[:FOR_RACE]->(r:Race)
WHERE r.year >= 2006 AND ($year IS NULL OR r.year = $year) AND {RANGE}
RETURN {DRIVER} AS Driver, min(r.year) AS From_Year, max(r.year) AS To_Year, count(q) AS Qualifying_Sessions,
       sum(CASE WHEN q.q3 IS NOT NULL THEN 1 ELSE 0 END) AS Q3_Appearances
LIMIT 1""",
    },
    "race_fastest_pit_stops": {
        "intent": "pit_stops",
        "question": "Fastest pit stops in one race",
        "example": "What was the fastest pit stop at the 2023 Qatar Grand Prix?",
        "required": ["race"],
        "hops": 3,
        "new": True,
        "graphical": True,
        "scope": "Pit stop duration is pit-lane time (entry to exit), not stationary time. Pit stop data starts in 2011.",
        "cypher": f"""
MATCH (p:PitStop)-[:FOR_RACE]->(r:Race {{raceId: $race_id}})
WHERE p.milliseconds IS NOT NULL
MATCH (p)-[:BY_DRIVER]->(d:Driver)
OPTIONAL MATCH (d)<-[:BY_DRIVER]-(res:Result)-[:FOR_RACE]->(r)
OPTIONAL MATCH (res)-[:FOR_CONSTRUCTOR]->(c:Constructor)
RETURN r.year AS Season, r.name AS Race, {DRIVER} AS Driver, c.constructor_name AS Constructor, p.lap AS Lap,
       p.stop AS Stop, p.duration AS Duration_s
ORDER BY p.milliseconds ASC
LIMIT 5""",
        "subgraph": """
MATCH p1 = (p:PitStop)-[:FOR_RACE]->(r:Race {raceId: $race_id})
WHERE p.milliseconds IS NOT NULL
MATCH p2 = (p)-[:BY_DRIVER]->(:Driver)
WITH p1, p2, p ORDER BY p.milliseconds ASC
RETURN p1, p2
LIMIT 5""",
    },
    "race_stop_counts": {
        "intent": "pit_stops",
        "question": "Number of pit stops per driver in one race",
        "example": "How many stops did drivers make on average at the 2019 Hungarian Grand Prix?",
        "required": ["race"],
        "hops": 2,
        "new": True,
        "scope": "Average is over drivers who made at least one stop. Pit stop data starts in 2011.",
        "cypher": f"""
MATCH (p:PitStop)-[:FOR_RACE]->(r:Race {{raceId: $race_id}})
MATCH (p)-[:BY_DRIVER]->(d:Driver)
WITH r, d, count(p) AS stops ORDER BY stops DESC, d.surname
WITH r, collect({DRIVER} + ' (' + toString(stops) + ')') AS per_driver, count(d) AS drivers, sum(stops) AS total,
     avg(stops) AS mean_stops, max(stops) AS max_stops
RETURN r.year AS Season, r.name AS Race, drivers AS Drivers_Who_Pitted, total AS Total_Stops,
       round(mean_stops, 2) AS Avg_Stops_Per_Driver, max_stops AS Max_Stops, per_driver[0..5] AS Most_Stops
LIMIT 1""",
    },
    "driver_season_pit_stops": {
        "intent": "pit_stops",
        "question": "A driver's pit stops over one season",
        "example": "How many pit stops did Sainz make in 2022?",
        "required": ["driver", "year"],
        "hops": 2,
        "new": True,
        "scope": "Pit-lane times; median is used because red-flag or penalty stops inflate the mean. Pit stop data starts in 2011.",
        "cypher": f"""
MATCH (d:Driver {{driverId: $driver_id}})<-[:BY_DRIVER]-(p:PitStop)-[:FOR_RACE]->(r:Race)-[:IN_SEASON]->(:Season {{year: $year}})
RETURN {DRIVER} AS Driver, r.year AS Season, count(DISTINCT r) AS Races_With_Stops, count(p) AS Total_Stops,
       round(toFloat(count(p)) / count(DISTINCT r), 2) AS Avg_Stops_Per_Race,
       round(min(p.milliseconds) / 1000.0, 3) AS Fastest_Stop_s,
       round(percentileCont(p.milliseconds, 0.5) / 1000.0, 3) AS Median_Stop_s
LIMIT 1""",
    },
    "constructor_season_pit_stops": {
        "intent": "pit_stops",
        "question": "A constructor's pit stop count and times over one season",
        "example": "What was Red Bull's average pit stop time in 2021?",
        "required": ["constructor", "year"],
        "hops": 4,
        "new": True,
        "scope": "Stops are linked to the constructor through the driver's result in the same race. Pit-lane times. Pit stop data starts in 2011.",
        "cypher": """
MATCH (c:Constructor {constructorId: $constructor_id})<-[:FOR_CONSTRUCTOR]-(res:Result)-[:FOR_RACE]->(r:Race)-[:IN_SEASON]->(:Season {year: $year})
MATCH (res)-[:BY_DRIVER]->(d:Driver)<-[:BY_DRIVER]-(p:PitStop)-[:FOR_RACE]->(r)
RETURN c.constructor_name AS Constructor, r.year AS Season, count(DISTINCT r) AS Races, count(p) AS Total_Stops,
       round(min(p.milliseconds) / 1000.0, 3) AS Fastest_Stop_s,
       round(percentileCont(p.milliseconds, 0.5) / 1000.0, 3) AS Median_Stop_s,
       round(avg(p.milliseconds) / 1000.0, 3) AS Mean_Stop_s
LIMIT 1""",
    },
    "season_points_leaders": {
        "intent": "season_history",
        "question": "Championship points leaders of a season",
        "example": "Who led the championship in 2008?",
        "required": ["year"],
        "hops": 2,
        "new": False,
        "scope": f"{GP_ONLY} Because dropped scores (before 1991) and sprints are not applied, the leader by summed points can differ from the official champion in some seasons.",
        "cypher": f"""
MATCH (res:Result)-[:FOR_RACE]->(r:Race)-[:IN_SEASON]->(s:Season {{year: $year}})
MATCH (res)-[:BY_DRIVER]->(d:Driver)
RETURN s.year AS Season, {DRIVER} AS Driver, sum(res.points) AS Points,
       count(DISTINCT CASE WHEN res.position = 1 THEN r END) AS Wins
ORDER BY Points DESC, Wins DESC
LIMIT 5""",
    },
    "season_counts": {
        "intent": "season_history",
        "question": "Number of races, drivers and constructors in a season",
        "example": "How many drivers took part in the 1995 season?",
        "required": ["year"],
        "hops": 2,
        "new": True,
        "scope": f"Drivers counts everyone with a race entry; Drivers_Who_Started applies the start rule. {STARTS_RULE}",
        "cypher": """
MATCH (r:Race)-[:IN_SEASON]->(s:Season {year: $year})
OPTIONAL MATCH (res:Result)-[:FOR_RACE]->(r)
OPTIONAL MATCH (res)-[:BY_DRIVER]->(d:Driver)
OPTIONAL MATCH (res)-[:FOR_CONSTRUCTOR]->(c:Constructor)
OPTIONAL MATCH (res)-[:HAS_STATUS]->(st:Status)
RETURN s.year AS Season, count(DISTINCT r) AS Races, count(DISTINCT d) AS Drivers,
       count(DISTINCT CASE WHEN NOT st.status IN $non_starts THEN d END) AS Drivers_Who_Started,
       count(DISTINCT c) AS Constructors
LIMIT 1""",
    },
    "team_changes": {
        "intent": "season_history",
        "question": "Drivers whose primary constructor changed between two seasons",
        "example": "Which drivers changed teams between 2020 and 2021?",
        "required": ["year_from", "year_to"],
        "hops": 2,
        "new": False,
        "scope": "Primary constructor = most entries in that season (ties: lower constructorId). Only drivers with entries in both seasons; renamed teams count as a change.",
        "cypher": f"""
MATCH (res:Result)-[:FOR_RACE]->(r:Race)
WHERE r.year IN [$year_from, $year_to]
MATCH (res)-[:BY_DRIVER]->(d:Driver)
MATCH (res)-[:FOR_CONSTRUCTOR]->(c:Constructor)
WITH d, r.year AS season, c, count(res) AS entries
ORDER BY entries DESC, c.constructorId ASC
WITH d, season, collect(c)[0] AS team
WITH d, collect({{season: season, team: team}}) AS teams
WHERE size(teams) = 2
WITH d, [t IN teams WHERE t.season = $year_from][0].team AS old_team, [t IN teams WHERE t.season = $year_to][0].team AS new_team
WHERE old_team.constructorId <> new_team.constructorId
RETURN {DRIVER} AS Driver, old_team.constructor_name AS From_Team, new_team.constructor_name AS To_Team,
       $year_from AS From_Season, $year_to AS To_Season
ORDER BY Driver
LIMIT 30""",
    },
    "season_race_winners": {
        "intent": "season_history",
        "question": "Every race winner of a season and how many races each won",
        "example": "Who won races during the 2012 season?",
        "required": ["year"],
        "hops": 2,
        "new": True,
        "graphical": True,
        "scope": "A win = position 1.",
        "cypher": f"""
MATCH (res:Result)-[:FOR_RACE]->(r:Race)-[:IN_SEASON]->(:Season {{year: $year}})
WHERE res.position = 1
MATCH (res)-[:BY_DRIVER]->(d:Driver)
MATCH (res)-[:FOR_CONSTRUCTOR]->(c:Constructor)
WITH r, d, c ORDER BY r.round
RETURN r.year AS Season, {DRIVER} AS Driver, collect(DISTINCT c.constructor_name) AS Constructors, count(DISTINCT r) AS Wins,
       collect(r.name) AS Races_Won
ORDER BY Wins DESC, Driver
LIMIT 25""",
        "subgraph": """
MATCH p1 = (d:Driver)<-[:BY_DRIVER]-(res:Result)-[:FOR_RACE]->(r:Race)-[:IN_SEASON]->(:Season {year: $year})
WHERE res.position = 1
MATCH p2 = (res)-[:FOR_CONSTRUCTOR]->(:Constructor)
RETURN p1, p2
LIMIT 30""",
    },
    "driver_home_record": {
        "intent": "home_advantage",
        "question": "A driver's record at home races versus away races",
        "example": "How does Hamilton perform at his home Grand Prix?",
        "required": ["driver"],
        "hops": 2,
        "new": True,
        "scope": f"Home = circuit country matches the driver's nationality (hyphenated nationalities count in either country). Indianapolis 500 excluded. {STARTS_RULE} Raw rates, not controlled for starting position.",
        "cypher": f"""
MATCH (d:Driver {{driverId: $driver_id}})<-[:BY_DRIVER]-(res:Result)-[:FOR_RACE]->(r:Race)-[:AT_CIRCUIT]->(ci:Circuit)
WHERE r.name <> 'Indianapolis 500' AND {RANGE}
MATCH (res)-[:HAS_STATUS]->(st:Status)
WITH d, r, res, ci, st WHERE NOT st.status IN $non_starts
WITH d, r, res, {IS_HOME} AS is_home
WITH d, is_home, count(DISTINCT r) AS starts, count(DISTINCT CASE WHEN res.positionOrder <= 3 THEN r END) AS podiums,
     count(DISTINCT CASE WHEN res.position = 1 THEN r END) AS wins, avg(res.positionOrder) AS avg_finish
RETURN {DRIVER} AS Driver, d.nationality AS Nationality, CASE WHEN is_home THEN 'Home' ELSE 'Away' END AS Venue,
       starts AS Starts, wins AS Wins, podiums AS Podiums, round(toFloat(podiums) / starts, 4) AS Podium_Rate,
       round(avg_finish, 2) AS Avg_Finish
ORDER BY Venue DESC
LIMIT 2""",
    },
    "home_win_leaders": {
        "intent": "home_advantage",
        "question": "Drivers with the most wins at their home race",
        "example": "Which drivers have the most wins at their home race?",
        "required": [],
        "hops": 2,
        "new": True,
        "scope": "Home = circuit country matches the driver's nationality. Indianapolis 500 excluded. Optional year range applies.",
        "cypher": f"""
MATCH (res:Result)-[:FOR_RACE]->(r:Race)-[:AT_CIRCUIT]->(ci:Circuit)
WHERE res.position = 1 AND r.name <> 'Indianapolis 500' AND {RANGE}
MATCH (res)-[:BY_DRIVER]->(d:Driver)
WITH d, r, ci WHERE {IS_HOME}
WITH d, r ORDER BY r.year
RETURN {DRIVER} AS Driver, d.nationality AS Nationality, count(DISTINCT r) AS Home_Wins,
       collect(toString(r.year) + ' ' + r.name)[0..10] AS Home_Win_Races
ORDER BY Home_Wins DESC, Driver
LIMIT 10""",
    },
    "race_home_drivers": {
        "intent": "home_advantage",
        "question": "Home drivers in one race and how they finished",
        "example": "Were there any home drivers at the 2021 Dutch Grand Prix?",
        "required": ["race"],
        "hops": 3,
        "new": True,
        "graphical": True,
        "empty_message": "The knowledge graph shows no home drivers (nationality matching the host country) in that race.",
        "scope": "Home = circuit country matches the driver's nationality.",
        "cypher": f"""
MATCH (res:Result)-[:FOR_RACE]->(r:Race {{raceId: $race_id}})-[:AT_CIRCUIT]->(ci:Circuit)
MATCH (res)-[:BY_DRIVER]->(d:Driver)
WITH r, ci, res, d WHERE {IS_HOME}
MATCH (res)-[:FOR_CONSTRUCTOR]->(c:Constructor)
RETURN r.year AS Season, r.name AS Race, ci.circuit_country AS Country, {DRIVER} AS Driver, d.nationality AS Nationality,
       c.constructor_name AS Constructor, res.grid AS Grid, res.positionText AS Finish
ORDER BY res.positionOrder
LIMIT 10""",
        "subgraph": f"""
MATCH p1 = (res:Result)-[:FOR_RACE]->(r:Race {{raceId: $race_id}})-[:AT_CIRCUIT]->(ci:Circuit)
MATCH p2 = (res)-[:BY_DRIVER]->(d:Driver)
WHERE {IS_HOME}
MATCH p3 = (res)-[:FOR_CONSTRUCTOR]->(:Constructor)
RETURN p1, p2, p3
LIMIT 10""",
    },
    "home_vs_away_rates": {
        "intent": "home_advantage",
        "question": "Overall podium and win rates at home versus away, optionally within a period",
        "example": "Do drivers podium more often at home than away since 2014?",
        "required": [],
        "hops": 2,
        "new": True,
        "scope": f"Raw rates over all starts, NOT controlled for starting position (Milestone 1 found no home effect after controlling for grid). Indianapolis 500 excluded. {STARTS_RULE}",
        "cypher": f"""
MATCH (res:Result)-[:FOR_RACE]->(r:Race)-[:AT_CIRCUIT]->(ci:Circuit)
WHERE r.name <> 'Indianapolis 500' AND {RANGE}
MATCH (res)-[:BY_DRIVER]->(d:Driver)
MATCH (res)-[:HAS_STATUS]->(st:Status)
WITH res, st, {IS_HOME} AS is_home WHERE NOT st.status IN $non_starts
WITH is_home, count(res) AS starts, sum(CASE WHEN res.positionOrder <= 3 THEN 1 ELSE 0 END) AS podiums,
     sum(CASE WHEN res.position = 1 THEN 1 ELSE 0 END) AS wins
RETURN CASE WHEN is_home THEN 'Home' ELSE 'Away' END AS Venue, $year_from AS From_Year, $year_to AS To_Year,
       starts AS Starts, podiums AS Podiums, wins AS Wins, round(toFloat(podiums) / starts, 4) AS Podium_Rate,
       round(toFloat(wins) / starts, 4) AS Win_Rate
ORDER BY Venue DESC
LIMIT 2""",
    },
}

PREDICTION_FACTS = {
    "pre_race_driver_at_circuit": f"""
MATCH (d:Driver {{driverId: $driver_id}})<-[:BY_DRIVER]-(res:Result)-[:FOR_RACE]->(r:Race)-[:AT_CIRCUIT]->(ci:Circuit {{circuitId: $circuit_id}})
WHERE r.date < date($race_date)
MATCH (res)-[:HAS_STATUS]->(st:Status)
WITH d, ci, r, res, st WHERE NOT st.status IN $non_starts
RETURN {DRIVER} AS Driver, ci.circuit_name AS Circuit, count(DISTINCT r) AS Previous_Starts,
       count(DISTINCT CASE WHEN res.position = 1 THEN r END) AS Previous_Wins,
       count(DISTINCT CASE WHEN res.positionOrder <= 3 THEN r END) AS Previous_Podiums,
       round(avg(res.positionOrder), 2) AS Previous_Avg_Finish
LIMIT 1""",
    "pre_race_constructor_reliability": """
MATCH (c:Constructor {constructorId: $constructor_id})<-[:FOR_CONSTRUCTOR]-(res:Result)-[:FOR_RACE]->(r:Race)
WHERE r.date < date($race_date) AND r.year >= $year - 1
MATCH (res)-[:HAS_STATUS]->(st:Status)
WITH c, res, st WHERE NOT st.status IN $non_starts
WITH c, count(res) AS starts, sum(CASE WHEN st.status = 'Finished' OR st.status STARTS WITH '+' THEN 1 ELSE 0 END) AS classified
RETURN c.constructor_name AS Constructor, starts AS Starts_Since_Previous_Season, classified AS Classified_Finishes,
       round(toFloat(classified) / starts, 4) AS Reliability
LIMIT 1""",
    "pre_race_driver_season": f"""
MATCH (d:Driver {{driverId: $driver_id}})<-[:BY_DRIVER]-(res:Result)-[:FOR_RACE]->(r:Race)
WHERE r.year = $year AND r.date < date($race_date)
RETURN {DRIVER} AS Driver, count(DISTINCT r) AS Races_So_Far_This_Season, sum(res.points) AS Points_So_Far,
       count(DISTINCT CASE WHEN res.positionOrder <= 3 THEN r END) AS Podiums_So_Far,
       count(DISTINCT CASE WHEN res.position = 1 THEN r END) AS Wins_So_Far
LIMIT 1""",
}


def has(pattern, text):
    return re.search(pattern, text) is not None


def choose_question(intent, text, slots):
    t = text.lower()
    driver = bool(slots.get("driver") or slots.get("driver_a"))
    race_like = bool(slots.get("race") or slots.get("race_names") or (slots.get("circuit") and slots.get("year") is not None))
    two = bool(slots.get("driver_a") and slots.get("driver_b"))
    year = slots.get("year") is not None
    period = slots.get("year_from") is not None or slots.get("year_to") is not None
    if intent == "driver_performance":
        if slots.get("circuit"):
            return "driver_at_circuit"
        if has(r"every race|each race|race by race|round by round|race results|results in|all (his|her|the) races|list", t) and year:
            return "driver_season_results"
        if has(r"career|all[- ]time|ever\b|in total|overall|so far", t) or not year:
            return "driver_career_summary"
        return "driver_season_summary"
    if intent == "constructor_performance":
        if has(r"reliab|dnf|retire|finish rate|classified|mechanical|breakdown|broke down", t):
            return "constructor_reliability"
        if has(r"which drivers|who (drove|raced)|drove for|raced for|line-?up|driver pairing|drivers did", t):
            return "constructor_drivers"
        if slots.get("circuit"):
            return "constructor_at_circuit"
        return "constructor_season_summary"
    if intent == "head_to_head":
        if has(r"qualif|pole", t):
            return "qualifying_head_to_head"
        if year and not has(r"team-?mate|ahead|in front|beat", t):
            return "season_points_comparison"
        if has(r"career|overall|all[- ]time|better driver|better career|more (wins|podiums|titles)|who won more", t):
            return "career_comparison"
        return "teammate_head_to_head"
    if intent == "race_circuit_facts":
        if has(r"where\b|located|location|which (country|city)|coordinates|altitude", t):
            return "circuit_location"
        if has(r"\bmost\b|kings? of|most successful|record holder", t):
            return "circuit_top_winners"
        if has(r"who won|winner|won the|podium|top (3|three)|who (finished|came)|result", t):
            return "race_result"
        if has(r"how many (races|grands? prix|times|gps)|held|hosted|staged|first (race|grand prix|year)|last (race|grand prix|year)|which years", t):
            return "circuit_races"
        if race_like:
            return "race_result"
        return "circuit_races" if slots.get("circuit") else "race_result"
    if intent == "qualifying_grid":
        if has(r"gain|places|made up|overtak|grid to|from the grid|positions? gained|climb", t):
            return "race_grid_gains"
        if has(r"\bq3\b|top[- ]ten shootout|final qualifying", t):
            return "driver_q3_appearances"
        if not driver:
            return "season_pole_leaders"
        return "driver_poles"
    if intent == "pit_stops":
        if slots.get("constructor") and not driver:
            return "constructor_season_pit_stops"
        if driver and not slots.get("race") and not slots.get("race_names"):
            return "driver_season_pit_stops"
        if has(r"fastest|quickest|shortest|best stop", t):
            return "race_fastest_pit_stops"
        if has(r"average|how many|number of|most stops|stops per", t):
            return "race_stop_counts"
        return "race_fastest_pit_stops"
    if intent == "season_history":
        if has(r"changed|switched|swapped|moved|team changes", t):
            return "team_changes"
        if has(r"how many (drivers|teams|constructors|races|rounds)|took part|grid size|calendar|entered", t):
            return "season_counts"
        if has(r"winners|won races|different winners|who won (in|during)|race wins", t):
            return "season_race_winners"
        return "season_points_leaders"
    if intent == "home_advantage":
        if race_like:
            return "race_home_drivers"
        if driver:
            return "driver_home_record"
        if has(r"\bmost\b|who has|which drivers|leaders?|top", t) and not has(r"more often|rate|than away|compared", t):
            return "home_win_leaders"
        return "home_vs_away_rates"
    return None


def build_params(slots):
    return {
        "driver_id": slots.get("driver"),
        "driver_a": slots.get("driver_a"),
        "driver_b": slots.get("driver_b"),
        "constructor_id": slots.get("constructor"),
        "circuit_id": slots.get("circuit"),
        "race_id": slots.get("race"),
        "year": slots.get("year"),
        "year_from": slots.get("year_from"),
        "year_to": slots.get("year_to"),
        "non_starts": NON_STARTS,
        "home_map": HOME_MAP,
    }


def used_params(cypher, params):
    names = set(re.findall(r"\$([a-zA-Z_]+)", cypher))
    return {k: v for k, v in params.items() if k in names}
