import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from eval.common import RESULTS
from src.entities import Gazetteer
from src.graph import Graph
from src.pipeline import Assistant
from src.templates import TEMPLATES


def main():
    graph = Graph()
    gaz = Gazetteer.from_graph(graph)
    lines = ["| Intent | Question type (template) | Entities needed | Hops | New vs M2 | Example phrasing | Template result (first row) |",
             "|---|---|---|---|---|---|---|"]
    for qid, t in TEMPLATES.items():
        bot = Assistant(graph, gaz, classifier="rule", log=False)
        turn = bot.handle(t["example"], [])
        while turn.get("kind") == "clarify":
            turn = bot.handle("1", [])
        rows = turn.get("rows") or []
        first = json.dumps(rows[0], ensure_ascii=False, default=str) if rows else turn.get("message", "")
        routed = "" if turn.get("question_id") == qid else f" (routed to {turn.get('question_id')})"
        needed = ", ".join(t["required"]) or "none (optional year range)"
        lines.append(f"| {t['intent']} | `{qid}`{routed} | {needed} | {t['hops']} | {'yes' if t['new'] else 'no'} | {t['example']} | {first[:220]} |")
    lines.append("| podium_prediction | prediction path | driver, race (GP + year) or manual features | – | yes | Predict Norris at the 2024 Miami Grand Prix | opens the prediction view |")
    lines.append("| out_of_scope | refusal | – | – | yes | What tyres did Verstappen use? | refusal message, no retrieval |")
    out = RESULTS / "intent_table.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    graph.close()


if __name__ == "__main__":
    main()
