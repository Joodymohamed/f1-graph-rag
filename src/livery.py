import base64
import html

TEAM_COLOURS = {
    "red_bull": ("#1E3A8A", "#E10600", "#FFC906"),
    "ferrari": ("#DC0000", "#FFF200", "#FFFFFF"),
    "mercedes": ("#00A19C", "#C0C0C0", "#111111"),
    "mclaren": ("#FF8000", "#47C7FC", "#111111"),
    "williams": ("#005AFF", "#00A0DE", "#FFFFFF"),
    "alpine": ("#0090FF", "#FF87BC", "#FFFFFF"),
    "renault": ("#FFD800", "#111111", "#FFFFFF"),
    "aston_martin": ("#006F62", "#CEDC00", "#FFFFFF"),
    "alphatauri": ("#2B4562", "#FFFFFF", "#C8102E"),
    "toro_rosso": ("#1E3A8A", "#C8102E", "#C0C0C0"),
    "rb": ("#6692FF", "#FFFFFF", "#E10600"),
    "alfa": ("#900000", "#FFFFFF", "#111111"),
    "sauber": ("#006EFF", "#FFFFFF", "#111111"),
    "haas": ("#B6BABD", "#E10600", "#111111"),
    "racing_point": ("#F596C8", "#1E3A8A", "#FFFFFF"),
    "force_india": ("#F596C8", "#FF8000", "#FFFFFF"),
    "lotus_f1": ("#111111", "#C9A959", "#FFFFFF"),
    "team_lotus": ("#004225", "#FFD700", "#FFFFFF"),
    "lotus_racing": ("#004225", "#FFD700", "#FFFFFF"),
    "caterham": ("#005030", "#FFD700", "#FFFFFF"),
    "brawn": ("#F2F2F2", "#C6FF00", "#111111"),
    "toyota": ("#F2F2F2", "#E10600", "#111111"),
    "honda": ("#F2F2F2", "#E10600", "#111111"),
    "bmw_sauber": ("#F2F2F2", "#0066CC", "#111111"),
    "bar": ("#F2F2F2", "#E10600", "#111111"),
    "jordan": ("#F9D71C", "#111111", "#FFFFFF"),
    "benetton": ("#00A0DE", "#7CB342", "#FFFFFF"),
    "jaguar": ("#004225", "#FFFFFF", "#111111"),
    "stewart": ("#F2F2F2", "#C8102E", "#111111"),
    "minardi": ("#111111", "#FFFFFF", "#FFD700"),
    "arrows": ("#FF8000", "#111111", "#FFFFFF"),
    "prost": ("#00008B", "#FFFFFF", "#C8102E"),
    "ligier": ("#0055A4", "#FFFFFF", "#C8102E"),
    "tyrrell": ("#00008B", "#FFFFFF", "#111111"),
    "brabham": ("#F2F2F2", "#1E3A8A", "#C8102E"),
    "marussia": ("#E10600", "#111111", "#FFFFFF"),
    "manor": ("#E10600", "#111111", "#FFFFFF"),
    "virgin": ("#111111", "#E10600", "#FFFFFF"),
    "hrt": ("#C0C0C0", "#E10600", "#111111"),
    "super_aguri": ("#F2F2F2", "#E10600", "#111111"),
    "spyker": ("#FF8000", "#111111", "#FFFFFF"),
    "vanwall": ("#004225", "#FFFFFF", "#111111"),
    "cooper": ("#004225", "#FFFFFF", "#111111"),
    "brm": ("#004225", "#FF8000", "#FFFFFF"),
    "maserati": ("#C8102E", "#FFFFFF", "#111111"),
}
FALLBACK = ("#8A8A95", "#D0D0D8", "#111111")

DRIVER_TEAM = """
MATCH (d:Driver {driverId: $driver_id})<-[:BY_DRIVER]-(res:Result)-[:FOR_RACE]->(r:Race)
WHERE $year IS NULL OR r.year = $year
MATCH (res)-[:FOR_CONSTRUCTOR]->(c:Constructor)
WITH c, r.year AS year, count(*) AS n
ORDER BY year DESC, n DESC
RETURN c.constructorId AS constructorId, c.constructorRef AS ref, c.constructor_name AS name, year
LIMIT 1
"""


def colours(ref):
    return TEAM_COLOURS.get(ref or "", FALLBACK)


def helmet_svg(ref, size=46):
    shell, stripe, accent = colours(ref)
    return (f"<svg width='{size}' height='{int(size * 0.8)}' viewBox='0 0 100 80' xmlns='http://www.w3.org/2000/svg'>"
            f"<path d='M8 54 C8 24 34 6 60 6 C83 6 96 24 96 44 L96 60 C96 67 91 72 84 72 L20 72 C13 72 8 66 8 54Z' fill='{shell}' stroke='rgba(0,0,0,0.35)' stroke-width='1.5'/>"
            f"<path d='M10 50 C32 42 62 48 96 50 L96 58 C62 56 32 51 9 59Z' fill='{stripe}'/>"
            f"<path d='M22 22 C34 12 50 9 62 10' stroke='{accent}' stroke-width='4' fill='none' stroke-linecap='round'/>"
            f"<path d='M50 28 L94 28 C96 34 96 40 95 45 L54 45 C49 45 46 42 46 37 C46 32 47 28 50 28Z' fill='#14141c'/>"
            f"<path d='M56 31 L90 31' stroke='rgba(255,255,255,0.35)' stroke-width='2' stroke-linecap='round'/>"
            f"<rect x='60' y='66' width='30' height='6' rx='3' fill='rgba(0,0,0,0.35)'/>"
            "</svg>")


def badge(name, team_name, ref, year=None):
    sub = html.escape(team_name or "Team unknown") + (f" · {year}" if year else "")
    shell = colours(ref)[0]
    return (f"<div class='livery' style='border-left:4px solid {shell};'>{helmet_svg(ref)}"
            f"<div><div class='livery-name'>{html.escape(name)}</div><div class='livery-sub'>{sub}</div></div></div>")


PATTERN_TEAMS = [("red_bull", 18, 14, -12), ("ferrari", 140, 30, 10), ("alpine", 205, 100, -6), ("mercedes", 75, 90, -4),
                 ("mclaren", 180, 168, 14), ("aston_martin", 14, 170, 6), ("williams", 100, 210, -10), ("haas", 205, 215, 8)]


def sidebar_pattern(opacity=0.17):
    items = []
    for ref, x, y, angle in PATTERN_TEAMS:
        inner = helmet_svg(ref, 44).replace("<svg ", f"<svg x='0' y='0' ", 1)
        items.append(f"<g transform='translate({x} {y}) rotate({angle} 22 18)'>{inner}</g>")
    svg = (f"<svg xmlns='http://www.w3.org/2000/svg' width='260' height='260' viewBox='0 0 260 260'>"
           f"<g opacity='{opacity}'>{''.join(items)}</g></svg>")
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()
