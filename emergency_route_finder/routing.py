"""Routing layer: load the map, close roads, and find the shortest route.

How the map is modeled as a network (graph):
  - Node  = a real street intersection (ID number from OpenStreetMap).
  - Edge  = a road segment between two intersections.
  - Edge weight = the segment's length in miles. "Shortest route" = smallest total weight.
  - The graph is undirected: every road can be driven both ways.

This file has no Streamlit or Plotly code, so it can be tested on its own (tests/test_routing.py).
NetworkX supplies Dijkstra's algorithm; we do not implement it ourselves.
"""
import json
import math
from pathlib import Path

import networkx as nx

# The saved map. build_map.py creates it; the app only reads it (no internet needed).
MAP_FILE = Path(__file__).parent / "data" / "csulb_map.json"


def road_key(u, v):
    """Return one fixed name for a road, no matter which end is listed first.

    Roads are two-way, so (A, B) and (B, A) are the same road. Sorting the pair
    lets us compare roads and store them in sets without double-counting.
    """
    return tuple(sorted((u, v)))


def load_graph(path=MAP_FILE):
    """Read the map JSON and build a NetworkX graph, checking the data as we go.

    Each edge stores:
      weight  - length in miles (what Dijkstra minimizes)
      streets - list of street names for this segment (used for closures and directions)
      shape   - list of [lon, lat] points tracing the road's curve (used only for drawing)
    The landmark names (e.g. "Fire Station 22" -> node ID) are kept in graph.graph["landmarks"].
    """
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    graph = nx.Graph()

    # Intersections. pos = (longitude, latitude), used to place the node on the map.
    for node in data["nodes"]:
        if node["id"] in graph:
            raise ValueError("Duplicate intersection")
        graph.add_node(node["id"], pos=(node["x"], node["y"]))

    # Road segments. Reject bad data now so the rest of the app can trust it.
    for road in data["roads"]:
        u, v, miles = road["source"], road["target"], road["miles"]
        if u not in graph or v not in graph or u == v or graph.has_edge(u, v):
            raise ValueError("Road endpoints must be distinct known intersections with no duplicate road")
        # Dijkstra is only correct with non-negative weights; we require strictly positive,
        # real numbers. (bool is checked separately because Python treats True as the number 1.)
        if isinstance(miles, bool) or not isinstance(miles, (int, float)) or not math.isfinite(miles) or miles <= 0:
            raise ValueError("Road distances must be finite positive numbers")
        # shape is the road's curve, used only for drawing.
        graph.add_edge(u, v, weight=miles, streets=road.get("streets", ["Unnamed road"]),
                       shape=road.get("shape"))

    # Landmarks give readable names to real intersections.
    graph.graph["landmarks"] = data.get("landmarks", {})
    for name, node in graph.graph["landmarks"].items():
        if node not in graph:
            raise ValueError(f"Landmark {name} is not on the map")
    return graph


def roads_on_street(graph, street):
    """All road segments that are part of a named street, e.g. 'Bellflower Boulevard'.

    A street is made of many segments (one per block), so closing a street
    means closing every one of them.
    """
    return [road_key(u, v) for u, v, d in graph.edges(data=True) if street in d["streets"]]


def street_list(graph):
    """Named streets that can be closed (unnamed parking-lot drives are left out)."""
    return sorted({s for _, _, d in graph.edges(data=True) for s in d["streets"]} - {"Unnamed road"})


def route_steps(graph, path):
    """Turn a node path into [(street, miles), ...].

    Back-to-back segments of the same street merge into one step,
    e.g. ("Bellflower Boulevard", 0.5).
    """
    steps = []
    # zip(path, path[1:]) walks the route one segment at a time: (n0, n1), (n1, n2), ...
    for u, v in zip(path, path[1:]):
        street = " / ".join(graph[u][v]["streets"])
        miles = graph[u][v]["weight"]
        if steps and steps[-1][0] == street:
            steps[-1][1] += miles            # still on the same street: extend the last step
        else:
            steps.append([street, miles])    # turned onto a new street: start a new step
    return [(street, miles) for street, miles in steps]


def active_graph(graph, blocked=()):
    """Return a COPY of the map with the blocked roads removed.

    Working on a copy means the original map is never changed, so reopening
    a road is as simple as not listing it as blocked next time.
    """
    active = graph.copy()
    for u, v in blocked:
        if not graph.has_edge(u, v):
            raise ValueError(f"Unknown road: {u} / {v}")
        if active.has_edge(u, v):            # skip roads listed twice
            active.remove_edge(u, v)
    return active


def find_route(graph, start, destination, blocked=()):
    """Return (path, miles), or (None, None) if disconnected.

    path is the list of intersection IDs from start to destination.
    A fresh graph copy prevents a closure from changing the original dataset.
    The UI loads validated positive weights. Custom callers must do the same.
    """
    if start not in graph or destination not in graph:
        raise ValueError("Choose locations that exist in the graph")
    active = active_graph(graph, blocked)
    try:
        # Dijkstra: repeatedly settle the closest unvisited intersection and update
        # its neighbors' distances, until the destination is settled.
        distance, path = nx.single_source_dijkstra(
            active, start, destination, weight="weight"
        )
        return path, distance
    except nx.NetworkXNoPath:
        # The closures split the network and the destination is in a different piece.
        return None, None
