from neo4j import GraphDatabase
from neo4j.time import Date, DateTime

from src.config import read_neo4j_config


def to_plain(value):
    if isinstance(value, (Date, DateTime)):
        return value.iso_format()
    if isinstance(value, list):
        return [to_plain(v) for v in value]
    if isinstance(value, dict):
        return {k: to_plain(v) for k, v in value.items()}
    if isinstance(value, float):
        return round(value, 4)
    return value


class Graph:
    def __init__(self, config=None):
        config = config or read_neo4j_config()
        self.driver = GraphDatabase.driver(config["URI"], auth=(config["USERNAME"], config["PASSWORD"]))
        self.database = config.get("DATABASE") or None

    def close(self):
        self.driver.close()

    def _session(self):
        return self.driver.session(database=self.database) if self.database else self.driver.session()

    def run(self, cypher, params=None):
        with self._session() as session:
            result = session.run(cypher, params or {})
            return [{k: to_plain(v) for k, v in record.items()} for record in result]

    def subgraph(self, cypher, params=None):
        with self._session() as session:
            graph = session.run(cypher, params or {}).graph()
            nodes = []
            for n in graph.nodes:
                label = next(iter(n.labels), "Node")
                nodes.append({"id": n.element_id, "label": label, "properties": to_plain(dict(n))})
            edges = []
            for r in graph.relationships:
                edges.append({
                    "source": r.start_node.element_id,
                    "target": r.end_node.element_id,
                    "type": r.type,
                    "source_label": next(iter(r.start_node.labels), "Node"),
                    "target_label": next(iter(r.end_node.labels), "Node"),
                })
            return {"nodes": nodes, "edges": edges}
