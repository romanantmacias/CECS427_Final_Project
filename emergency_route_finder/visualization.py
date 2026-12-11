"""Plotly drawing of the real CSULB street map: hover, pan and zoom.

make_figure() returns a Plotly figure that app.py displays with st.plotly_chart.
It uses Scattermap, which draws on top of OpenStreetMap background tiles
(free, no API key). Coordinates are (longitude, latitude).
"""
import plotly.graph_objects as go
from routing import road_key

# Colors (hex codes). Roads: blocked = red, route = green, open = gray.
BLOCKED, ROUTE, OPEN = "#c62828", "#087f5b", "#a4adb7"
# Landmark dots: start = orange, destination = purple, everything else = blue.
START, DESTINATION, PLACE = "#ffb020", "#9b7ce8", "#277da8"


def _road_lines(graph, edges):
    """Join many roads into ONE line trace. None between roads lifts the pen.

    One trace with thousands of points draws far faster than thousands of traces.

    Returns two parallel lists, e.g. lons = [x1, x2, x3, None, x4, x5, None, ...].
    Plotly draws a line through consecutive points and breaks it at each None.
    """
    lons, lats = [], []
    for u, v in edges:
        # Use the road's real curve if we have it, otherwise a straight line between its two ends.
        shape = graph[u][v].get("shape") or [graph.nodes[u]["pos"], graph.nodes[v]["pos"]]
        for lon, lat in shape:
            lons.append(lon)
            lats.append(lat)
        lons.append(None)
        lats.append(None)
    return lons, lats


def make_figure(graph, path=None, blocked=(), start=None, destination=None):
    """Real streets on an OpenStreetMap background (no API key needed).

    graph       - the full map from routing.load_graph()
    path        - list of intersection IDs on the chosen route (None if no route)
    blocked     - list of closed roads as (u, v) pairs
    start, destination - intersection IDs, used to color the landmark dots
    """
    # Sort every road into exactly one group: blocked, on the route, or open.
    blocked = {road_key(*edge) for edge in blocked}
    route = {road_key(u, v) for u, v in zip(path or [], (path or [])[1:])}
    open_roads = [(u, v) for u, v in graph.edges() if road_key(u, v) not in blocked | route]

    fig = go.Figure()
    # Drawn bottom to top: open roads, closed roads, the route, then landmarks.
    for edges, color, width, name in [
        (open_roads, OPEN, 2, "Open road"),
        (blocked, BLOCKED, 4, "Blocked road"),
        (route, ROUTE, 6, "Route"),
    ]:
        lons, lats = _road_lines(graph, edges)
        fig.add_trace(go.Scattermap(lon=lons, lat=lats, mode="lines", name=name,
            line=dict(color=color, width=width), hoverinfo="skip"))

    # Landmark dots with their names; hovering a dot also shows the name.
    names = list(graph.graph["landmarks"])
    nodes = [graph.graph["landmarks"][n] for n in names]
    fig.add_trace(go.Scattermap(
        lon=[graph.nodes[n]["pos"][0] for n in nodes],
        lat=[graph.nodes[n]["pos"][1] for n in nodes],
        mode="markers+text", text=names, textposition="top center", name="Landmark",
        textfont=dict(color="#122238", size=12),
        marker=dict(size=14, color=[START if n == start else DESTINATION if n == destination
                                    else PLACE for n in nodes]),
        hovertext=names, hoverinfo="text", showlegend=False))

    # Center the view on the middle of the whole map.
    lons = [graph.nodes[n]["pos"][0] for n in graph]
    lats = [graph.nodes[n]["pos"][1] for n in graph]
    fig.update_layout(height=600, margin=dict(l=0, r=0, t=0, b=0),
        map=dict(style="open-street-map", zoom=13.3,
                 center=dict(lon=(min(lons) + max(lons)) / 2, lat=(min(lats) + max(lats)) / 2)),
        legend=dict(x=0.01, y=0.99, bgcolor="rgba(255,255,255,0.85)"),
        uirevision="csulb")   # keeps your zoom/pan when the route updates
    return fig
