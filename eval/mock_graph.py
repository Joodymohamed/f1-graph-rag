from src.entities import Gazetteer

DRIVERS = [
    (1, "hamilton", "Lewis", "Hamilton", "HAM", "British", 356, 2007, 2024),
    (500, "duncan_hamilton", "Duncan", "Hamilton", None, "British", 5, 1951, 1958),
    (830, "max_verstappen", "Max", "Verstappen", "VER", "Dutch", 209, 2015, 2024),
    (78, "verstappen", "Jos", "Verstappen", None, "Dutch", 107, 1994, 2003),
    (844, "leclerc", "Charles", "Leclerc", "LEC", "Monegasque", 149, 2018, 2024),
    (846, "norris", "Lando", "Norris", "NOR", "British", 128, 2019, 2024),
    (817, "ricciardo", "Daniel", "Ricciardo", "RIC", "Australian", 257, 2011, 2024),
    (30, "michael_schumacher", "Michael", "Schumacher", "MSC", "German", 308, 1991, 2012),
    (854, "mick_schumacher", "Mick", "Schumacher", "MSC", "German", 44, 2021, 2022),
    (22, "ralf_schumacher", "Ralf", "Schumacher", None, "German", 182, 1997, 2007),
    (20, "vettel", "Sebastian", "Vettel", "VET", "German", 300, 2007, 2022),
    (102, "senna", "Ayrton", "Senna", None, "Brazilian", 162, 1984, 1994),
    (117, "prost", "Alain", "Prost", None, "French", 202, 1980, 1993),
    (3, "rosberg", "Nico", "Rosberg", "ROS", "German", 206, 2006, 2016),
    (832, "sainz", "Carlos", "Sainz", "SAI", "Spanish", 206, 2015, 2024),
    (4, "alonso", "Fernando", "Alonso", "ALO", "Spanish", 404, 2001, 2024),
    (848, "albon", "Alexander", "Albon", "ALB", "Thai", 105, 2019, 2024),
    (847, "russell", "George", "Russell", "RUS", "British", 125, 2019, 2024),
    (815, "perez", "Sergio", "Pérez", "PER", "Mexican", 281, 2011, 2024),
    (8, "raikkonen", "Kimi", "Räikkönen", "RAI", "Finnish", 352, 2001, 2021),
    (400, "bruce_mclaren", "Bruce", "McLaren", None, "New Zealander", 104, 1959, 1970),
    (822, "bottas", "Valtteri", "Bottas", "BOT", "Finnish", 246, 2013, 2024),
    (857, "piastri", "Oscar", "Piastri", "PIA", "Australian", 45, 2023, 2024),
    (18, "button", "Jenson", "Button", "BUT", "British", 309, 2000, 2017),
]

CONSTRUCTORS = [
    (9, "red_bull", "Red Bull"), (131, "mercedes", "Mercedes"), (6, "ferrari", "Ferrari"), (1, "mclaren", "McLaren"),
    (3, "williams", "Williams"), (214, "alpine", "Alpine F1 Team"), (117, "aston_martin", "Aston Martin"),
    (5, "toro_rosso", "Toro Rosso"), (213, "alphatauri", "AlphaTauri"), (210, "haas", "Haas F1 Team"),
]

CIRCUITS = [
    (9, "silverstone", "Silverstone Circuit", "Silverstone", "UK"), (14, "monza", "Autodromo Nazionale di Monza", "Monza", "Italy"),
    (6, "monaco", "Circuit de Monaco", "Monte-Carlo", "Monaco"), (22, "suzuka", "Suzuka Circuit", "Suzuka", "Japan"),
    (18, "interlagos", "Autódromo José Carlos Pace", "São Paulo", "Brazil"), (78, "losail", "Losail International Circuit", "Al Daayen", "Qatar"),
    (39, "zandvoort", "Circuit Park Zandvoort", "Zandvoort", "Netherlands"), (11, "hungaroring", "Hungaroring", "Budapest", "Hungary"),
    (10, "hockenheimring", "Hockenheimring", "Hockenheim", "Germany"), (79, "miami", "Miami International Autodrome", "Miami", "USA"),
    (70, "red_bull_ring", "Red Bull Ring", "Spielberg", "Austria"), (13, "spa", "Circuit de Spa-Francorchamps", "Spa", "Belgium"),
]

RACES = [
    (1010, 2019, 10, "British Grand Prix", "2019-07-14", 9), (1035, 2020, 4, "British Grand Prix", "2020-08-02", 9),
    (1036, 2020, 5, "70th Anniversary Grand Prix", "2020-08-09", 9), (1011, 2019, 11, "German Grand Prix", "2019-07-28", 10),
    (1065, 2021, 14, "Italian Grand Prix", "2021-09-12", 14), (1115, 2023, 18, "Qatar Grand Prix", "2023-10-08", 78),
    (1012, 2019, 12, "Hungarian Grand Prix", "2019-08-04", 11), (1064, 2021, 13, "Dutch Grand Prix", "2021-09-05", 39),
    (1125, 2024, 6, "Miami Grand Prix", "2024-05-05", 79), (1124, 2024, 8, "Monaco Grand Prix", "2024-05-26", 6),
    (1100, 2022, 7, "Monaco Grand Prix", "2022-05-29", 6), (1050, 2021, 9, "Austrian Grand Prix", "2021-07-04", 70),
    (1049, 2021, 8, "Styrian Grand Prix", "2021-06-27", 70), (1112, 2023, 10, "British Grand Prix", "2023-07-09", 9),
]


def mock_gazetteer():
    drivers = [dict(driverId=i, driverRef=r, forename=f, surname=s, code=c, nationality=n, entries=e, first_year=a, last_year=b)
               for i, r, f, s, c, n, e, a, b in DRIVERS]
    constructors = [dict(constructorId=i, constructorRef=r, constructor_name=n) for i, r, n in CONSTRUCTORS]
    circuits = [dict(circuitId=i, circuitRef=r, circuit_name=n, circuit_loc=l, circuit_country=c) for i, r, n, l, c in CIRCUITS]
    races = [dict(raceId=i, year=y, round=rd, name=n, date=d, circuitId=c) for i, y, rd, n, d, c in RACES]
    return Gazetteer(drivers, constructors, circuits, races)


class FakeGraph:
    def __init__(self, rows=None):
        self.calls = []
        self.rows = rows if rows is not None else [{"Value": 1}]

    def run(self, cypher, params=None):
        self.calls.append((cypher, params))
        return list(self.rows)

    def subgraph(self, cypher, params=None):
        return {"nodes": [], "edges": []}
