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


def shap_bar(contribs, readable, k=10):
    items = sorted(contribs.items(), key=lambda kv: abs(kv[1]), reverse=True)[:k][::-1]
    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.barh([readable.get(f, f) for f, _ in items], [v * 100 for _, v in items],
            color=["#2e8b57" if v > 0 else "#e10600" for _, v in items])
    ax.axvline(0, color="black", linewidth=0.8)
    ax.set_xlabel("Contribution to podium probability (percentage points)")
    ax.set_title("Local SHAP explanation for this driver and race")
    ax.tick_params(axis="y", labelsize=8)
    fig.tight_layout()
    return fig


def lime_bar(lime_list):
    items = list(lime_list)[::-1]
    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.barh([c for c, _ in items], [w for _, w in items], color=["#2e8b57" if w > 0 else "#e10600" for _, w in items])
    ax.axvline(0, color="black", linewidth=0.8)
    ax.set_xlabel("LIME weight toward podium")
    ax.set_title("Local LIME explanation")
    ax.tick_params(axis="y", labelsize=8)
    fig.tight_layout()
    return fig
