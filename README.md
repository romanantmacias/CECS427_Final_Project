# Emergency Route Finder

An application designed to route emergency vehicles around closed roads. Pick two landmarks near CSULB, block real streets, and see the shortest open route on a real map. Built with Python, Streamlit, NetworkX (Dijkstra's algorithm), and Plotly, using street data from OpenStreetMap downloaded with OSMnx.


## Setup

Use **Python 3.11 or 3.12** (tested with 3.12.10). Python 3.14 does not work: one of Streamlit's dependencies (pyarrow) fails to install on it.

Open a terminal inside this project folder and create a virtual environment:

```sh
python -m venv .venv
```

Activate it:

- Windows PowerShell: `.venv\Scripts\Activate.ps1`
- macOS/Linux: `source .venv/bin/activate`

Install the packages and start the app:

```sh
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Open the address Streamlit prints, usually http://localhost:8501. Stop the app with Ctrl+C.

If PowerShell blocks activation, either run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, or skip activation and use `.venv\Scripts\python.exe` in place of `python` (`.venv/bin/python` on macOS/Linux).

No API key is needed. The street network is stored in `data/csulb_map.json`, so routing works offline. The map background is loaded from OpenStreetMap, so without internet the roads and route still draw, just on a blank background.

## Using the app

- **Starting location / Destination**: choose from 8 real landmarks (CSULB, University Police, Fire Stations 14, 17 and 22, VA Medical Center, Wilson and Millikan High Schools).
- **Blocked streets**: choose one or more streets by name. Every segment of that street is closed and the route is recalculated right away.
- **Reopen all roads**: clears all closures.

The map shows the chosen route in thick green, blocked streets in red, and open roads in gray. Landmark dots are orange for the start, purple for the destination, and blue for the others; hover a dot to see its name. Scroll to zoom and drag to pan.

Above the map, the app shows the number of open roads, the number of connected components (more than 1 means the closures split the network), and the route distance. Below the map, a table lists the route street by street with distances in miles.

## Quick demo

1. Fire Station 22 to VA Medical Center (the default): **1.64 mi**.
2. Block Bellflower Boulevard: the route detours, **2.23 mi**.
3. Instead, block Courage Way and Navy Way: **no route**, because they are the only streets into the VA Medical Center.
4. Click "Reopen all roads": **1.64 mi** returns.
5. Choose Fire Station 22 for both locations: **0 mi**.

## Tests

```sh
python -m unittest discover -s tests -v
```

24 tests using Python's built-in unittest:

- **Routing logic** on a tiny 5-intersection map whose answers can be checked by hand, including a brute-force comparison of every possible path.
- **The real CSULB map**: it loads, is fully connected, gives the expected route, and detours correctly around closures.
- **The Streamlit app**, run without a browser using Streamlit's AppTest: it walks through the quick demo above.

## Changing the map

The map file is already included, so this is only needed to change the area or the landmarks.

1. Edit `CENTER`, `RADIUS_M`, or `LANDMARKS` at the top of `build_map.py`. To add a landmark, right-click the place in Google Maps, copy its latitude and longitude, and add a line to `LANDMARKS`.
2. Run it (needs internet):

   ```sh
   python build_map.py
   ```

It prints how far each landmark is from its nearest intersection. More than about 200 m usually means the landmark is outside the map, so increase `RADIUS_M`.

## Files

- `app.py`: the Streamlit page: sidebar controls, route results, map, and tables.
- `routing.py`: loads and validates the map, closes streets, runs Dijkstra, and builds the street-by-street route steps.
- `visualization.py`: draws the streets, closures, route, and landmarks on an OpenStreetMap background with Plotly.
- `build_map.py`: downloads the streets from OpenStreetMap and builds `data/csulb_map.json`.
- `data/csulb_map.json`: the saved map: 1,876 intersections, 2,871 road segments, and 8 landmarks within about 3 km of CSULB.
- `tests/`: routing tests and Streamlit app tests.
- `requirements.txt`: all required packages, with the versions we tested.

## Network explanation

The road network is a weighted, undirected graph:

- **Nodes** are real street intersections, placed on the map by their longitude and latitude.
- **Edges** are road segments between two intersections.
- **Edge weights** are segment lengths in miles, which must be positive.
- **Landmarks** are matched to their nearest intersection.

Blocking a street removes all of its segments from a copy of the graph, so the original map is never changed. The app then calls `nx.single_source_dijkstra(..., weight="weight")`; NetworkX supplies the Dijkstra implementation. Every change of closures creates a fresh copy and a new calculation.

Dijkstra repeatedly settles the unsettled node with the smallest known distance and improves its neighbors' distances. Nonnegative weights make settled distances final, and we require strictly positive, finite weights. A typical heap-based bound is O((V+E) log V), plus O(V+E) to copy the graph and count connected components. When two routes are equally short, either one may be returned. Breadth-first search would minimize the number of road segments instead, which can differ from the shortest total distance.

## Limitations

- All roads are treated as two-way, so real one-way rules are ignored.
- Routes minimize distance, not travel time. There is no traffic, no traffic lights, and no turn delays.
- Only the largest connected part of the network is kept. Where several roads join the same two intersections, only the shortest is kept.
- 173 short segments, mostly parking-lot and campus drives, have no name in OpenStreetMap. They are used for routing but cannot be blocked by name.
- The VA Medical Center mainly serves veterans. It is used because it is the nearest hospital inside the map area.
- Street data is only as accurate and current as OpenStreetMap.

## Team
  
**Elias Acevado**           

Project Contribution: README, app.py, report             

Presentation Contribution: Evaluation and Improvements 

**Bao Nguyenphuoc**

Project Contribution: presentation slides, build_map.py    

Presentation Contribution: Problem Statement 

**Mobin Achakzad**          

Project Contribution: routing.py, presentation slides      

Presentation Contribution: Algorithm 

**Hill Vaghasiya**          

Project Contribution: visualization.py, report             

Presentation Contribution: Network Perspective

**Francisco Sesmas**       

Project Contribution: tests, routing.py  

Presentation Contribution: CECS 427 Concepts

**Roman Macias**            

Project Contribution: app.py, report

Presentation Contribution: Working Demo and Results 

## Credits

- Street data © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, available under the Open Database License (ODbL).
- [NetworkX](https://networkx.org/) implements routing, [OSMnx](https://osmnx.readthedocs.io/) downloads the street network, [Streamlit](https://docs.streamlit.io/) supplies the interface, and [Plotly](https://plotly.com/python/) draws the map.
- Developed with AI assistance for debugging and stylization
