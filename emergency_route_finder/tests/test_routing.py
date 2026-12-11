"""Tests for routing.py.

Run all tests from the emergency_route_finder folder:
    python -m unittest discover -s tests -v

Two groups:
  RoutingLogicTests - the algorithm and data checks, on a tiny 5-intersection map
                      whose answers can be worked out by hand.
  RealMapTests      - the saved CSULB map (data/csulb_map.json) loads and routes sensibly.
"""
import json
from pathlib import Path
import tempfile
import unittest
import networkx as nx
from routing import (load_graph, find_route, active_graph, road_key,
                     roads_on_street, route_steps, street_list)


def write_map(directory, roads, landmarks=None):
    """Save a tiny map in the same JSON format as data/csulb_map.json."""
    ids = sorted({r['source'] for r in roads} | {r['target'] for r in roads})
    data = {'landmarks': landmarks or {},
            'nodes': [{'id': n, 'x': i, 'y': 0} for i, n in enumerate(ids)],
            'roads': roads}
    path = Path(directory) / 'map.json'
    path.write_text(json.dumps(data))
    return path


# A small hand-checkable map:  A-B-C-D along First St (1 mi each),
# A-E-D along Second St (2 mi each).  Shortest A->D is First St, 3 mi.
SMALL_ROADS = [
    {'source': 'A', 'target': 'B', 'miles': 1, 'streets': ['First St']},
    {'source': 'B', 'target': 'C', 'miles': 1, 'streets': ['First St']},
    {'source': 'C', 'target': 'D', 'miles': 1, 'streets': ['First St']},
    {'source': 'A', 'target': 'E', 'miles': 2, 'streets': ['Second St']},
    {'source': 'E', 'target': 'D', 'miles': 2, 'streets': ['Second St']},
]


class RoutingLogicTests(unittest.TestCase):
    """Checks the routing logic on a tiny map we can verify by hand."""

    def setUp(self):
        # Runs before every test: write the tiny map to a temporary file and load it
        # through load_graph, the same function the app uses.
        with tempfile.TemporaryDirectory() as directory:
            self.g = load_graph(write_map(directory, SMALL_ROADS, {'Start': 'A', 'Goal': 'D'}))

    def test_baseline(self):
        self.assertEqual(find_route(self.g, 'A', 'D'), (['A', 'B', 'C', 'D'], 3))

    def test_detour(self):
        path, miles = find_route(self.g, 'A', 'D', [('C', 'D')])
        self.assertEqual((path, miles), (['A', 'E', 'D'], 4))

    def test_block_whole_street(self):
        blocked = roads_on_street(self.g, 'First St')
        self.assertEqual(len(blocked), 3)
        self.assertEqual(find_route(self.g, 'A', 'D', blocked), (['A', 'E', 'D'], 4))

    def test_isolated_destination(self):
        # Close every road touching D: no route, and the network splits into 2 pieces.
        blocked = list(self.g.edges('D'))
        self.assertEqual(find_route(self.g, 'A', 'D', blocked), (None, None))
        self.assertEqual(nx.number_connected_components(active_graph(self.g, blocked)), 2)

    def test_same_location(self):
        self.assertEqual(find_route(self.g, 'A', 'A'), (['A'], 0))

    def test_all_roads_closed(self):
        self.assertEqual(find_route(self.g, 'A', 'D', list(self.g.edges())), (None, None))
        self.assertEqual(find_route(self.g, 'A', 'A', list(self.g.edges())), (['A'], 0))

    def test_reopening_and_no_mutation(self):
        # A closure must not change the original map, so the next search sees all roads again.
        before = list(self.g.edges(data=True))
        find_route(self.g, 'A', 'D', [('C', 'D')])
        self.assertEqual(list(self.g.edges(data=True)), before)
        self.assertEqual(find_route(self.g, 'A', 'D')[1], 3)

    def test_reverse_road_closure(self):
        # Roads are two-way, so closing (D, C) must close the same road as (C, D).
        self.assertEqual(find_route(self.g, 'A', 'D', [('D', 'C')])[1], 4)

    def test_unknown_location(self):
        with self.assertRaises(ValueError):
            find_route(self.g, 'Missing', 'D')

    def test_unknown_road(self):
        with self.assertRaises(ValueError):
            find_route(self.g, 'A', 'D', [('A', 'D')])

    def test_route_steps_merge_same_street(self):
        self.assertEqual(route_steps(self.g, ['A', 'B', 'C', 'D']), [('First St', 3)])
        self.assertEqual(route_steps(self.g, ['B', 'A', 'E']), [('First St', 1), ('Second St', 2)])

    def test_landmarks_loaded(self):
        self.assertEqual(self.g.graph['landmarks'], {'Start': 'A', 'Goal': 'D'})

    def test_landmark_must_be_on_map(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                load_graph(write_map(directory, SMALL_ROADS, {'Nowhere': 'Z'}))

    def test_bad_weight(self):
        # Dijkstra needs positive real distances; load_graph must reject anything else.
        for weight in [-1, 0, float('inf'), float('nan'), True, 'two']:
            roads = [{'source': 'A', 'target': 'B', 'miles': weight}]
            with tempfile.TemporaryDirectory() as directory:
                with self.assertRaises(ValueError):
                    load_graph(write_map(directory, roads))

    def test_equal_cost_routes(self):
        # Two equally short routes: either answer is correct, the distance must be right.
        g = nx.Graph()
        g.add_weighted_edges_from([('A', 'B', 1), ('B', 'D', 1), ('A', 'C', 1), ('C', 'D', 1)])
        path, miles = find_route(g, 'A', 'D')
        self.assertEqual(miles, 2)
        self.assertIn(path, [['A', 'B', 'D'], ['A', 'C', 'D']])

    def test_all_pairs_against_independent_oracle(self):
        # Check Dijkstra against brute force: list EVERY possible path between every pair of
        # intersections, take the shortest, and compare. ("Oracle" = a slow method we trust.)
        # Exhaustive simple paths are practical only for this tiny map.
        for blocked in [[], [('C', 'D')], list(self.g.edges('D'))]:
            active = active_graph(self.g, blocked)
            for start in active:
                for end in active:
                    with self.subTest(blocked=blocked, start=start, end=end):
                        path, miles = find_route(self.g, start, end, blocked)
                        if start == end:
                            self.assertEqual((path, miles), ([start], 0))
                            continue
                        totals = [sum(active[u][v]['weight'] for u, v in zip(p, p[1:]))
                                  for p in nx.all_simple_paths(active, start, end)]
                        self.assertEqual(miles, min(totals) if totals else None)
                        if path:
                            self.assertEqual(sum(active[u][v]['weight'] for u, v in zip(path, path[1:])), miles)


class RealMapTests(unittest.TestCase):
    """The saved CSULB map from build_map.py (OpenStreetMap data)."""

    @classmethod
    def setUpClass(cls):
        # Load the real map once for the whole class (faster than once per test).
        cls.g = load_graph()
        cls.lm = cls.g.graph['landmarks']

    def test_map_loads_and_is_connected(self):
        self.assertGreater(self.g.number_of_nodes(), 1000)
        self.assertTrue(nx.is_connected(self.g))
        self.assertIn('VA Medical Center', self.lm)
        for node in self.lm.values():
            self.assertIn(node, self.g)

    def test_all_weights_positive(self):
        for _, _, d in self.g.edges(data=True):
            self.assertGreater(d['weight'], 0)

    def test_known_route(self):
        path, miles = find_route(self.g, self.lm['Fire Station 22'], self.lm['VA Medical Center'])
        self.assertAlmostEqual(miles, 1.64, places=2)
        self.assertEqual(path[0], self.lm['Fire Station 22'])
        self.assertEqual(path[-1], self.lm['VA Medical Center'])

    def test_blocking_a_street_never_shortens_route(self):
        a, b = self.lm['Fire Station 22'], self.lm['VA Medical Center']
        _, base = find_route(self.g, a, b)
        blocked = roads_on_street(self.g, 'Bellflower Boulevard')
        self.assertGreater(len(blocked), 0)
        path, miles = find_route(self.g, a, b, blocked)
        self.assertGreater(miles, base)
        used = {road_key(u, v) for u, v in zip(path, path[1:])}
        self.assertFalse(used & set(blocked))   # the detour avoids every closed segment

    def test_cut_off_destination(self):
        # Courage Way and Navy Way are the only streets into the VA Medical Center.
        blocked = roads_on_street(self.g, 'Courage Way') + roads_on_street(self.g, 'Navy Way')
        self.assertEqual(find_route(self.g, self.lm['Fire Station 22'], self.lm['VA Medical Center'], blocked),
                         (None, None))

    def test_street_list_skips_unnamed(self):
        streets = street_list(self.g)
        self.assertIn('Bellflower Boulevard', streets)
        self.assertNotIn('Unnamed road', streets)

    def test_route_steps_add_up(self):
        path, miles = find_route(self.g, self.lm['Fire Station 22'], self.lm['VA Medical Center'])
        steps = route_steps(self.g, path)
        self.assertAlmostEqual(sum(d for _, d in steps), miles)
        for (a, _), (b, _) in zip(steps, steps[1:]):
            self.assertNotEqual(a, b)   # same street back to back is merged into one step


if __name__ == '__main__':
    unittest.main()
