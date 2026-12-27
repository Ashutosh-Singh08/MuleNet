"""Build the complaint / identifier graph and find linked groups.

Nodes are complaint IDs (strings) and identifiers as (kind, value) tuples.
Names are never used for linking.
"""
from collections import defaultdict
from dataclasses import dataclass
from itertools import combinations

import networkx as nx

from .extract import amount_lost, extract

# An identifier seen in at least this many complaints is checked for corroboration.
COMMON_MIN = 6
# It is held back if, without it, fewer than this share stay connected to each other.
CORROBORATION_MIN = 0.5


@dataclass
class Result:
    graph: nx.Graph      # complaints and the identifiers used for linking
    groups: list         # sets of complaint IDs, two or more, largest first
    entities: dict       # complaint ID -> list of Entity
    held: dict           # identifier -> complaint IDs; common but uncorroborated


def _corroboration(node, index):
    """Share of this identifier's complaints still connected to another without it."""
    rest = nx.Graph((i, other) for other, ids in index.items() if other != node for i in ids)
    ids = index[node]
    backed = 0
    for part in nx.connected_components(rest):
        overlap = len(part & ids)
        if overlap > 1:
            backed += overlap
    return backed / len(ids)


def analyse(complaints, use_roles=True, hold_common=True, ignore=(), approve=(),
            method="components"):
    """Link complaints.

    use_roles   skip the victim's own numbers and official helplines
    hold_common hold back widely shared identifiers that nothing else supports
    ignore      identifiers a reviewer marked as genuine
    approve     held identifiers a reviewer wants linked anyway
    method      "components" (any shared identifier) or "louvain" (communities)
    """
    ignore, approve = set(ignore), set(approve)
    entities, index = {}, defaultdict(set)
    for c in complaints:
        if c["id"] in entities:
            raise ValueError(f"duplicate complaint id: {c['id']}")
        entities[c["id"]] = extract(c["text"])
        for e in entities[c["id"]]:
            node = (e.kind, e.value)
            if node not in ignore and (not use_roles or e.role == "suspect"):
                index[node].add(c["id"])

    held = {}
    if hold_common:
        held = {node: ids for node, ids in index.items()
                if len(ids) >= COMMON_MIN and node not in approve
                and _corroboration(node, index) < CORROBORATION_MIN}

    graph = nx.Graph()
    graph.add_nodes_from(entities, type="complaint")
    for node, ids in index.items():
        if node not in held:
            graph.add_node(node, type=node[0])
            graph.add_edges_from((i, node) for i in ids)

    if method == "louvain":
        parts = nx.community.louvain_communities(graph, seed=0)
    elif method == "components":
        parts = nx.connected_components(graph)
    else:
        raise ValueError(f"unknown method: {method}")
    groups = [{n for n in part if n in entities} for part in parts]
    groups = sorted((g for g in groups if len(g) > 1), key=lambda g: (-len(g), min(g)))
    return Result(graph, groups, entities, held)


def group_graph(result, group):
    """Subgraph of one group, without identifiers that only one complaint mentions."""
    shared = {n for c in group for n in result.graph[c]
              if sum(x in group for x in result.graph[n]) > 1}
    return result.graph.subgraph(set(group) | shared)


def shared_items(result, group):
    """[(identifier, complaint count)] within a group, most connected first."""
    sub = group_graph(result, group)
    items = [(n, sub.degree(n)) for n in sub if isinstance(n, tuple)]
    return sorted(items, key=lambda item: (-item[1], item[0]))


def weak_points(result, group, min_side=3):
    """Identifiers that alone hold two or more sizeable parts of a group together.

    If one of these turns out to be genuine, the group is really several groups.
    """
    sub = group_graph(result, group)
    weak = []
    for node, _ in shared_items(result, group):
        rest = sub.subgraph(set(sub) - {node})
        sizes = [sum(isinstance(n, str) for n in part) for part in nx.connected_components(rest)]
        if sum(s >= min_side for s in sizes) > 1:
            weak.append((node, sorted((s for s in sizes if s >= min_side), reverse=True)))
    return weak


def summarise(result, complaints):
    """One row per group, for tables and reports."""
    by_id = {c["id"]: c for c in complaints}
    rows = []
    for number, group in enumerate(result.groups, 1):
        states = sorted({by_id[i].get("state") or "" for i in group} - {""})
        items = shared_items(result, group)
        rows.append({
            "Group": f"G{number}",
            "Complaints": len(group),
            "States": len(states),
            "State names": ", ".join(states),
            "Amount mentioned (Rs)": sum(amount_lost(by_id[i]["text"]) for i in group),
            "Most connected item": f"{items[0][0][0]}: {items[0][0][1]}" if items else "",
        })
    return rows


def pairs(groups):
    return {pair for g in groups for pair in combinations(sorted(g), 2)}
