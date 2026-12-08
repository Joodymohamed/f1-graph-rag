import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import pandas as pd

COLORS = {
    "Driver": "#e10600", "Constructor": "#1f4e9c", "Race": "#f2a900", "Circuit": "#2e8b57", "Season": "#7a5195",
    "Status": "#888888", "Result": "#00a3e0", "Qualifying": "#ff7f0e", "PitStop": "#8c564b",
}


def node_name(node):
    p = node["properties"]
    label = node["label"]
    if label == "Driver":
        return f"{p.get('forename', '')} {p.get('surname', '')}".strip()
    if label == "Constructor":
        return p.get("constructor_name", "Constructor")
    if label == "Race":
        return f"{p.get('year', '')} {p.get('name', '')}".strip()
    if label == "Circuit":
        return p.get("circuit_name", "Circuit")
    if label == "Season":
        return str(p.get("year", "Season"))
    if label == "Status":
        return p.get("status", "Status")
    if label == "Result":
        return f"Result P{p.get('positionText', '?')}"
    if label == "Qualifying":
        return f"Qualifying P{p.get('position', '?')}"
    if label == "PitStop":
        return f"Stop {p.get('stop', '?')} (lap {p.get('lap', '?')})"
    return label


def tables(sub):
    names = {n["id"]: node_name(n) for n in sub["nodes"]}
    node_df = pd.DataFrame([{"label": n["label"], "name": names[n["id"]], "properties": n["properties"]} for n in sub["nodes"]])
    edge_df = pd.DataFrame([{"source": names.get(e["source"]), "source_label": e["source_label"], "relationship": e["type"],
                             "target": names.get(e["target"]), "target_label": e["target_label"]} for e in sub["edges"]])
    patterns = sorted({f"({e['source_label']})-[:{e['type']}]->({e['target_label']})" for e in sub["edges"]})
    instances = [f"({e['source_label']} '{names.get(e['source'])}')-[:{e['type']}]->({e['target_label']} '{names.get(e['target'])}')"
                 for e in sub["edges"][:25]]
    return node_df, edge_df, patterns, instances


def draw(sub):
    g = nx.DiGraph()
    names = {}
    for n in sub["nodes"]:
        names[n["id"]] = node_name(n)
        g.add_node(n["id"], label=n["label"])
    for e in sub["edges"]:
        g.add_edge(e["source"], e["target"], type=e["type"])
    fig, ax = plt.subplots(figsize=(10, 6.5))
    if g.number_of_nodes() == 0:
        ax.text(0.5, 0.5, "No subgraph returned", ha="center")
        ax.axis("off")
        return fig
    pos = nx.spring_layout(g, seed=7, k=1.1 / max(1, g.number_of_nodes() ** 0.5))
    colors = [COLORS.get(g.nodes[n]["label"], "#cccccc") for n in g.nodes]
    nx.draw_networkx_nodes(g, pos, node_color=colors, node_size=520, ax=ax, alpha=0.9)
    nx.draw_networkx_edges(g, pos, ax=ax, arrows=True, arrowsize=12, edge_color="#999999", width=1.0)
    nx.draw_networkx_labels(g, pos, {n: names[n][:22] for n in g.nodes}, font_size=7, ax=ax)
    if g.number_of_edges() <= 40:
        nx.draw_networkx_edge_labels(g, pos, {(u, v): d["type"] for u, v, d in g.edges(data=True)}, font_size=6, ax=ax)
    handles = [plt.Line2D([0], [0], marker="o", color="w", markerfacecolor=c, markersize=8, label=l)
               for l, c in COLORS.items() if l in {g.nodes[n]["label"] for n in g.nodes}]
    ax.legend(handles=handles, loc="upper left", fontsize=7, frameon=False)
    ax.axis("off")
    fig.tight_layout()
    return fig


TEXT = "#8C8C99"
GRID = (0.55, 0.55, 0.6, 0.25)
UP, DOWN = "#2ECC71", "#E10600"


def dark_axes(fig, ax, zero_line=True):
    fig.patch.set_alpha(0)
    ax.set_facecolor("none")
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID)
    ax.tick_params(colors=TEXT, labelsize=8)
    ax.xaxis.label.set_color(TEXT)
    ax.title.set_color(TEXT)
    ax.grid(axis="x", color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)
    if zero_line:
        ax.axvline(0, color=TEXT, linewidth=0.8, alpha=0.6)


def hbar(labels, values, xlabel, title):
    fig, ax = plt.subplots(figsize=(7, 4.6))
    bars = ax.barh(labels, values, color=[UP if v > 0 else DOWN for v in values], height=0.62)
    span = max(abs(v) for v in values) if values else 1
    fmt = "{:+.1f}" if span >= 1 else "{:+.3f}"
    for b, v in zip(bars, values):
        ax.text(v + (0.02 * span if v >= 0 else -0.02 * span), b.get_y() + b.get_height() / 2, fmt.format(v),
                va="center", ha="left" if v >= 0 else "right", color=TEXT, fontsize=7)
    ax.set_xlim(-span * 1.25, span * 1.25)
    ax.set_xlabel(xlabel, fontsize=8)
    ax.set_title(title, fontsize=10, loc="left", pad=10, color=TEXT)
    dark_axes(fig, ax)
    fig.tight_layout()
    return fig


def shap_bar(contribs, readable, k=10):
    items = sorted(contribs.items(), key=lambda kv: abs(kv[1]), reverse=True)[:k][::-1]
    return hbar([readable.get(f, f) for f, _ in items], [v * 100 for _, v in items],
                "Contribution to podium probability (percentage points)", "Local SHAP explanation for this driver and race")


def lime_bar(lime_list):
    items = list(lime_list)[::-1]
    return hbar([c for c, _ in items], [w for _, w in items], "LIME weight toward podium", "Local LIME explanation")


def what_if_line(xs, ps, threshold, current=None):
    fig, ax = plt.subplots(figsize=(7, 2.8))
    vals = [p * 100 for p in ps]
    ax.axhline(threshold * 100, color=TEXT, linestyle="--", linewidth=0.9, alpha=0.8)
    ax.text(xs[-1], threshold * 100 + 1.5, f"threshold {threshold:.2f}", color=TEXT, fontsize=7, va="bottom", ha="right")
    ax.fill_between(xs, vals, threshold * 100, where=[v >= threshold * 100 for v in vals], color=UP, alpha=0.18, interpolate=True)
    ax.plot(xs, vals, color=UP, linewidth=2, marker="o", markersize=3)
    if current and 1 <= current <= 20:
        cv = vals[int(current) - 1]
        ax.scatter([current], [cv], s=70, color=DOWN, zorder=5)
        ax.annotate(f"P{int(current)}: {cv:.1f}%", (current, cv), textcoords="offset points", xytext=(8, 8), color=TEXT, fontsize=8)
    ax.set_xticks(xs)
    ax.set_xlim(0.5, 20.5)
    ax.set_ylim(0, max(100, max(vals) + 5) if max(vals) > 60 else max(threshold * 100 + 15, max(vals) + 10))
    ax.set_xlabel("Starting grid position", fontsize=8)
    ax.set_ylabel("Podium probability (%)", fontsize=8, color=TEXT)
    dark_axes(fig, ax, zero_line=False)
    ax.grid(axis="y", color=GRID, linewidth=0.6)
    fig.tight_layout()
    return fig
