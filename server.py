"""Web server: a JSON API for the linker, plus the website in web/.

    python server.py

The server keeps nothing: uploaded complaints are analysed and discarded.
"""
import csv
import io
import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

import networkx as nx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from mulenet.check import check
from mulenet.evaluate import compare, score
from mulenet.extract import amount_lost
from mulenet.generate import generate
from mulenet.link import analyse, group_graph, shared_items, weak_points

# Limits keep a small free server responsive.
MAX_COMPLAINTS = 500
MAX_TEXT = 2000
MAX_CSV = 1_200_000


class Item(BaseModel):
    kind: Literal["upi", "phone", "account"]
    value: str = Field(max_length=200)


class Complaint(BaseModel):
    id: str = Field("", max_length=60)
    text: str = Field(max_length=MAX_TEXT)
    state: str = Field("", max_length=60)
    date: str = Field("", max_length=30)


class AnalyseRequest(BaseModel):
    # Send `complaints` or `csv` for your own data. Send neither for the demo data.
    complaints: list[Complaint] | None = Field(None, max_length=MAX_COMPLAINTS)
    csv: str | None = Field(None, max_length=MAX_CSV)
    total: int = Field(200, ge=100, le=MAX_COMPLAINTS)
    seed: int = Field(7, ge=1, le=100)
    use_roles: bool = True
    hold_common: bool = True
    split: bool = False
    genuine: list[Item] = Field([], max_length=200)
    approved: list[Item] = Field([], max_length=200)


class CheckRequest(BaseModel):
    text: str = Field(max_length=MAX_TEXT)


def read_csv(text):
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")))
    try:
        rows = [{(k or "").strip().lower(): (v or "").strip()
                 for k, v in row.items() if k is not None} for row in reader]
    except csv.Error as error:
        raise ValueError(f"Could not read the CSV file: {error}")
    if not rows or "text" not in rows[0]:
        raise ValueError("The CSV needs a header row with a column called 'text'.")
    return [row for row in rows if row["text"]]


def prepare(request):
    """Return (complaints, is_demo)."""
    if request.csv is not None:
        rows = read_csv(request.csv)
    elif request.complaints is not None:
        rows = [c.model_dump() for c in request.complaints]
    else:
        return generate(request.total, request.seed), True
    rows = [r for r in rows if r["text"].strip()]
    if not rows:
        raise ValueError("No complaints to analyse.")
    if len(rows) > MAX_COMPLAINTS:
        raise ValueError(f"Please send at most {MAX_COMPLAINTS} complaints.")
    if any(len(r["text"]) > MAX_TEXT for r in rows):
        raise ValueError(f"Each complaint can be at most {MAX_TEXT} characters.")
    return [{"id": r.get("id") or f"C{i:04d}", "text": r["text"],
             "state": r.get("state", ""), "date": r.get("date", "")}
            for i, r in enumerate(rows, 1)], False


def segments(text, entities):
    """Split text into [text, kind, role] pieces so the browser can highlight it."""
    pieces, last = [], 0
    for e in entities:
        if e.start > last:
            pieces.append([text[last:e.start], None, None])
        pieces.append([text[e.start:e.end], e.kind, e.role])
        last = e.end
    if last < len(text):
        pieces.append([text[last:], None, None])
    return pieces


def drawing(result, group):
    """Node positions (0 to 1) and edges for one group."""
    sub = group_graph(result, group)
    graph = nx.Graph()  # rebuilt in a fixed order so the picture is the same every time
    graph.add_nodes_from(sorted(sub, key=str))
    graph.add_edges_from(sorted(sub.edges, key=str))
    positions = nx.spring_layout(graph, seed=3, iterations=80)
    xs = [p[0] for p in positions.values()]
    ys = [p[1] for p in positions.values()]

    def scale(value, low, high):
        return round(float((value - low) / (high - low)), 4) if high > low else 0.5

    index, nodes = {}, []
    for node, (x, y) in positions.items():
        index[node] = len(nodes)
        item = isinstance(node, tuple)
        nodes.append({
            "kind": node[0] if item else "complaint",
            "value": node[1] if item else node,
            "count": graph.degree(node),
            "x": scale(x, min(xs), max(xs)), "y": scale(y, min(ys), max(ys)),
        })
    return nodes, [[index[a], index[b]] for a, b in graph.edges]


def describe(number, result, group, by_id):
    nodes, edges = drawing(result, group)
    return {
        "id": f"G{number}",
        "complaints": sorted(group),
        "states": sorted({by_id[i].get("state") or "" for i in group} - {""}),
        "amount": sum(amount_lost(by_id[i]["text"]) for i in group),
        "items": [{"kind": n[0], "value": n[1], "count": count,
                   "complaints": sorted(set(result.graph[n]) & group)}
                  for n, count in shared_items(result, group)],
        "weak": [{"kind": n[0], "value": n[1], "parts": parts}
                 for n, parts in weak_points(result, group)],
        "nodes": nodes,
        "edges": edges,
    }


app = FastAPI(title="MuleNet API")
# The website on Vercel calls this API from another address. No cookies or logins are used.
app.add_middleware(CORSMiddleware, allow_methods=["GET", "POST"], allow_headers=["*"],
                   allow_origins=os.environ.get("ALLOWED_ORIGINS", "*").split(","))


@app.get("/api/health")
def health():
    return {"ok": True}


@app.post("/api/analyse")
def analyse_endpoint(request: AnalyseRequest):
    try:
        complaints, demo = prepare(request)
        result = analyse(
            complaints, request.use_roles, request.hold_common,
            ignore=[(i.kind, i.value) for i in request.genuine],
            approve=[(i.kind, i.value) for i in request.approved],
            method="louvain" if request.split else "components")
    except ValueError as error:
        raise HTTPException(400, str(error))
    by_id = {c["id"]: c for c in complaints}
    return {
        "demo": demo,
        "complaints": [{
            "id": c["id"], "state": c.get("state", ""), "date": c.get("date", ""),
            "text": c["text"], "segments": segments(c["text"], result.entities[c["id"]]),
        } for c in complaints],
        "groups": [describe(n, result, g, by_id) for n, g in enumerate(result.groups, 1)],
        "held": [{"kind": node[0], "value": node[1], "complaints": sorted(ids)}
                 for node, ids in sorted(result.held.items(), key=lambda i: (-len(i[1]), i[0]))],
        "score": score(complaints, result) if demo else None,
    }


@lru_cache(maxsize=1)
def accuracy_table():
    return compare()


@app.get("/api/accuracy")
def accuracy():
    return accuracy_table()


@lru_cache(maxsize=1)
def known_complaints():
    """The linked demo complaints that a single message is compared with."""
    return analyse(generate())


@app.post("/api/check")
def check_endpoint(request: CheckRequest):
    if not request.text.strip():
        raise HTTPException(400, "Type or paste a message first.")
    return check(request.text, known_complaints())


@app.get("/config.js")
def config():
    # When this server also serves the website, the API is at the same address.
    return Response('window.API_BASE = "";\n', media_type="application/javascript")


app.mount("/", StaticFiles(directory=Path(__file__).parent / "web", html=True), name="web")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=os.environ.get("HOST", "127.0.0.1"),
                port=int(os.environ.get("PORT", 8000)))
