"""Streamlit web page for the Emergency Route Finder.

Run with: python -m streamlit run app.py

How Streamlit works: this whole file runs top to bottom every time the user
changes anything (picks a place, blocks a street, clicks a button). Each run
reads the current widget values, recomputes the route, and redraws the page.
There is no event loop to manage.

Flow of one run:
  1. Load the map (cached, so only the first run actually reads the file).
  2. Sidebar: user picks start, destination, and streets to block.
  3. routing.py computes the route with and without closures.
  4. Show metrics, route text, the map (visualization.py), and tables.
"""
import networkx as nx
import streamlit as st
from routing import active_graph, find_route, load_graph, roads_on_street, route_steps, street_list
from visualization import make_figure

# Landmark names the dropdowns start on (must match names in data/csulb_map.json).
DEFAULT_START, DEFAULT_DESTINATION = "Fire Station 22", "VA Medical Center"

st.set_page_config(page_title="Emergency Route Finder", layout="wide")
st.title("Emergency Route Finder")
st.caption("CECS 427 classroom prototype. Real CSULB-area streets. Not for real emergency navigation.")


@st.cache_resource
def get_graph():
    """Load the map once. find_route works on a copy, so sharing it is safe."""
    return load_graph()


def clear_roads():
    """Called by the "Reopen all roads" button: empties the blocked-streets box."""
    st.session_state["blocked"] = []


def miles_text(miles):
    """Format a distance for display: 1.64134 -> '1.64 mi', 2.0 -> '2 mi'."""
    return f"{round(miles, 2):g} mi"


# Show a readable error on the page instead of crashing if the map file is missing or bad.
try:
    graph = get_graph()
except (OSError, ValueError, KeyError, TypeError) as exc:
    st.error(f"Could not load map data: {exc}")
    st.stop()

places = graph.graph["landmarks"]          # landmark name -> intersection node
names = list(places)
# street name -> list of its road segments; this is what the "Blocked streets" box offers.
closures = {street: roads_on_street(graph, street) for street in street_list(graph)}

# ---- Sidebar controls -------------------------------------------------------
# Each widget's key= stores its value in st.session_state, so it survives re-runs
# and can be changed from code (see clear_roads). The tests also find widgets by key.
with st.sidebar:
    st.header("Plan a route")
    start_name = st.selectbox("Starting location", names, index=names.index(DEFAULT_START), key="start")
    dest_name = st.selectbox("Destination", names, index=names.index(DEFAULT_DESTINATION), key="destination")
    st.button("Reopen all roads", on_click=clear_roads)
    selected = st.multiselect("Blocked streets", list(closures), key="blocked",
        help="Select one or more streets. The map and route update right away.")
    st.write("Roads work in both directions. All weights are distances in miles.")

# ---- Compute the route -----------------------------------------------------
start, destination = places[start_name], places[dest_name]     # names -> intersection IDs
# Every segment of every selected street (a set, because two streets can share a segment).
blocked = sorted({road for street in selected for road in closures[street]})
path, distance = find_route(graph, start, destination, blocked)  # with closures
_, baseline = find_route(graph, start, destination)              # all roads open, for comparison
active = active_graph(graph, blocked)                            # map minus closures, for the metrics

# ---- Results ---------------------------------------------------------------
left, middle, right = st.columns(3)
left.metric("Open roads", f"{active.number_of_edges()} / {graph.number_of_edges()}")
# More than 1 component = closures have split the road network into separate pieces.
middle.metric("Connected components", nx.number_connected_components(active))
right.metric("Route distance", "No route" if distance is None else miles_text(distance))

steps = route_steps(graph, path) if path else []
if path is None:
    st.error("No open route connects these locations. Reopen a street or choose different locations.")
elif start == destination:
    st.success("You are already at the destination. Distance: 0 mi.")
else:
    # e.g. "Route: Fire Station 22 → East Atherton Street → ... → VA Medical Center"
    st.success("Route: " + " → ".join([start_name, *[street for street, _ in steps], dest_name]))
    st.write(f"With all roads open: {miles_text(baseline)}. "
             f"Extra distance from closures: {miles_text(distance - baseline)}.")

st.plotly_chart(make_figure(graph, path, blocked, start, destination), width='stretch',
    config={"scrollZoom": True, "displaylogo": False})
st.caption("Green = chosen route. Red = blocked street. Gray = open road. "
           "Scroll to zoom, drag to pan. Map data © OpenStreetMap contributors.")

if steps:
    st.subheader("Route steps")
    st.table([{"Street": street, "Distance (mi)": round(miles, 2)} for street, miles in steps])

with st.expander("Blocked streets"):
    if selected:
        st.table([{"Street": s, "Road segments closed": len(closures[s])} for s in selected])
    else:
        st.write("No streets are blocked.")

with st.expander("How it works and credits"):
    st.write("Intersections are nodes. Road segments are edges weighted by length in miles. "
             "Landmarks are snapped to their nearest intersection. Blocking a street removes all of "
             "its segments from a copy of the graph, then we call NetworkX single_source_dijkstra. "
             "Every closure creates a new network snapshot.")
    st.write("Street data © OpenStreetMap contributors (ODbL), downloaded once with OSMnx "
             "by build_map.py. All roads are treated as two-way.")
    st.markdown("[NetworkX Dijkstra](https://networkx.org/documentation/stable/reference/algorithms/generated/networkx.algorithms.shortest_paths.weighted.single_source_dijkstra.html) · [OSMnx](https://osmnx.readthedocs.io/) · [OpenStreetMap](https://www.openstreetmap.org/copyright) · [Streamlit](https://docs.streamlit.io/) · [Plotly](https://plotly.com/python/tile-map-layers/)")
    st.write("Code and draft materials were generated with AI assistance "
             "(OpenAI Codex, then Claude). Team names and actual contributions still need to be filled in.")
