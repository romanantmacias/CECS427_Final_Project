"""Download the real street network around CSULB and save it as data/csulb_map.json.

Run once (needs internet):  python build_map.py
The app only reads the saved JSON, so it works offline and never calls OSMnx itself.
Re-run this only to change the map area (CENTER / RADIUS_M) or the LANDMARKS.
Map data (c) OpenStreetMap contributors, ODbL.

Steps:
  1. Download every drivable road within RADIUS_M of CENTER (OSMnx -> OpenStreetMap).
  2. Clean it up: keep one connected network, make roads two-way, drop duplicates.
  3. Snap each landmark to its nearest intersection.
  4. Save nodes, roads, and landmarks as JSON in the format routing.load_graph() expects.
"""
import json
from pathlib import Path

import osmnx as ox

# Save downloads in ./cache so re-running is fast and does not hit the OSM servers again.
ox.settings.use_cache = True

CENTER = (33.7838, -118.1141)   # (latitude, longitude), roughly the center of CSULB
RADIUS_M = 3000                 # meters from CENTER; large enough to include all landmarks
OUT_FILE = Path(__file__).parent / "data" / "csulb_map.json"
METERS_PER_MILE = 1609.344   # OSM lengths are in meters; the app uses miles

# Real places, coordinates looked up from OpenStreetMap.
# To add a place: right-click it in Google Maps, copy "lat, lon", add a line here, re-run.
LANDMARKS = {
    "CSULB": (33.7838, -118.1141),
    "University Police": (33.78433, -118.10918),
    "Fire Station 22": (33.78837, -118.10904),
    "VA Medical Center": (33.77857, -118.11870),
    "Fire Station 14": (33.76955, -118.13202),
    "Fire Station 17": (33.79792, -118.13644),
    "Wilson High School": (33.77701, -118.14077),
    "Millikan High School": (33.80726, -118.10985),
}


def street_names(data):
    """OSM 'name' can be missing, a string, or a list (merged segments).

    Always returns a list. Falls back to 'ref' (e.g. "I 405" for the freeway),
    then to "Unnamed road" (mostly parking-lot and campus drives).
    """
    name = data.get("name") or data.get("ref")
    if not name:
        return ["Unnamed road"]
    return sorted(set(name)) if isinstance(name, list) else [name]


def main():
    # 1. Download. OSMnx returns a directed multigraph: one-way info kept, and
    #    possibly several parallel edges between the same two intersections.
    directed = ox.graph_from_point(CENTER, dist=RADIUS_M, network_type="drive")
    # Keep only the part where every intersection can reach every other one.
    directed = ox.truncate.largest_component(directed, strongly=False)
    # Treat every road as two-way (simplification: real one-way rules are ignored).
    multi = ox.convert.to_undirected(directed)

    # 2. Collapse parallel roads between the same two intersections: keep the shortest.
    #    (Our nx.Graph allows only one edge per pair, and Dijkstra would pick the shortest anyway.)
    roads = {}
    for u, v, data in multi.edges(data=True):
        if u == v or data["length"] <= 0:
            continue                       # skip loops and zero-length segments
        key = tuple(sorted((u, v)))
        if key not in roads or data["length"] < roads[key]["length"]:
            roads[key] = data

    # Intersections: x = longitude, y = latitude. Rounded to 6 decimals (~10 cm) to keep the file small.
    nodes = [{"id": n, "x": round(d["x"], 6), "y": round(d["y"], 6)}
             for n, d in multi.nodes(data=True)]
    road_list = []
    for (u, v), data in roads.items():
        road = {"source": u, "target": v,
                "miles": round(data["length"] / METERS_PER_MILE, 5),
                "streets": street_names(data)}
        if "geometry" in data:             # curved road shape, for drawing only
            road["shape"] = [[round(x, 6), round(y, 6)] for x, y in data["geometry"].coords]
        road_list.append(road)

    # 3. Snap each landmark to the closest intersection. Note the argument order:
    #    X = longitude, Y = latitude (the reverse of how Google Maps shows coordinates).
    #    A distance of more than ~200 m means the landmark is outside the map: raise RADIUS_M.
    landmarks = {}
    for name, (lat, lon) in LANDMARKS.items():
        node, dist = ox.distance.nearest_nodes(multi, X=lon, Y=lat, return_dist=True)
        landmarks[name] = int(node)
        print(f"{name}: node {node}, {dist:.0f} m away")

    # 4. Save. "source" credits OpenStreetMap, as its license requires.
    OUT_FILE.write_text(json.dumps(
        {"source": "OpenStreetMap contributors (ODbL), downloaded with OSMnx",
         "center": CENTER, "radius_m": RADIUS_M,
         "landmarks": landmarks, "nodes": nodes, "roads": road_list}),
        encoding="utf-8")
    print(f"\nSaved {len(nodes)} intersections and {len(road_list)} roads to {OUT_FILE}")


# Runs main() only when started as a script (python build_map.py), not when imported.
if __name__ == "__main__":
    main()
