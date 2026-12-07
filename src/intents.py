INTENTS = {
    "driver_performance": {
        "description": "Statistics of ONE driver: season points, wins or podiums, career totals, record at a circuit, or race-by-race results in a season.",
        "examples": [
            "How many points did Verstappen score in 2021?",
            "What are Fernando Alonso's career podiums?",
            "How many wins did Hamilton have at Silverstone before 2020?",
            "Show me Leclerc's results in every race of 2022",
        ],
    },
    "constructor_performance": {
        "description": "Statistics of ONE team/constructor: season points or wins, reliability over a period, which drivers raced for it, its record at a circuit.",
        "examples": [
            "How many points did Ferrari score in 2019?",
            "How reliable was Williams between 2014 and 2021?",
            "Which drivers raced for McLaren in 2012?",
            "How many times has Red Bull won at Monza?",
        ],
    },
    "head_to_head": {
        "description": "Comparison between TWO drivers: teammate finishing head-to-head, qualifying head-to-head, season points comparison, career comparison.",
        "examples": [
            "Who finished ahead more often, Norris or Ricciardo at McLaren?",
            "Who out-qualified whom between Vettel and Leclerc?",
            "Compare Hamilton and Rosberg's points in 2016",
            "Who had the better career, Prost or Senna?",
        ],
    },
    "race_circuit_facts": {
        "description": "Facts about one race or one circuit: race winner and podium, which races were held at a circuit, where a circuit is, most successful driver at a circuit.",
        "examples": [
            "Who won the 2019 German Grand Prix?",
            "How many Grands Prix have been held at Suzuka?",
            "Where is the Interlagos circuit located?",
            "Which driver has won the most races at Monaco?",
        ],
    },
    "qualifying_grid": {
        "description": "Qualifying and starting grid: pole positions of a driver, pole leaders of a season, places gained from grid to finish in a race, Q3 appearances.",
        "examples": [
            "How many pole positions did Senna get in 1988?",
            "Who took the most poles in 2023?",
            "Which driver gained the most places from the grid at Monza in 2021?",
            "How many times did Albon reach Q3 in 2022?",
        ],
    },
    "pit_stops": {
        "description": "Pit stops and strategy: fastest stops in a race, average number of stops in a race, a driver's or a team's pit stops over a season.",
        "examples": [
            "What was the fastest pit stop at the 2023 Qatar Grand Prix?",
            "How many stops did drivers make on average at the 2019 Hungarian Grand Prix?",
            "How many pit stops did Sainz make in 2022?",
            "What was Red Bull's average pit stop time in 2021?",
        ],
    },
    "season_history": {
        "description": "Whole-season or multi-season facts: championship points leader or standings, number of drivers/teams/races in a season, drivers who changed teams between seasons, race winners of a season.",
        "examples": [
            "Who led the championship in 2008?",
            "How many drivers took part in the 1995 season?",
            "Which drivers changed teams between 2020 and 2021?",
            "Who won races during the 2012 season?",
        ],
    },
    "home_advantage": {
        "description": "Home-race performance (driver racing in the country of his nationality): a driver's home record, most home wins, home drivers in a race, home vs away podium rates.",
        "examples": [
            "How does Hamilton perform at his home Grand Prix?",
            "Which drivers have the most wins at their home race?",
            "Were there any home drivers at the 2021 Dutch Grand Prix?",
            "Do drivers podium more often at home than away since 2014?",
        ],
    },
    "podium_prediction": {
        "description": "A request to PREDICT whether a driver will finish on the podium in a race, or the podium chances/probability of a driver.",
        "examples": [
            "Predict Norris at the 2024 Miami Grand Prix",
            "Will Leclerc get a podium at Monaco 2024 starting from pole?",
            "What are Russell's podium chances in the 2023 British Grand Prix?",
        ],
    },
    "out_of_scope": {
        "description": "Anything the Formula 1 knowledge graph cannot answer: weather, tyres, salaries, lap-by-lap telemetry, opinions, future news, or non-Formula-1 topics.",
        "examples": [
            "What tyres did Verstappen use in Abu Dhabi 2021?",
            "How much does Hamilton earn?",
            "What's the capital of France?",
        ],
    },
}

RETRIEVAL_INTENTS = [k for k in INTENTS if k not in ("podium_prediction", "out_of_scope")]
LABELS = list(INTENTS.keys())
