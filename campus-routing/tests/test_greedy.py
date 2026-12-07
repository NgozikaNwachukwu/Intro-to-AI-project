
import math
import random
import tracemalloc
import unittest
from pathlib import Path
import sys

# Allow imports from campus-routing
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from algorithms.greedy import greedy_best_first
from algorithms.ucs import ucs
from algorithms.astar import astar, heuristic
from graphs.sample_graph import graph, coordinates


def edge_allowed(edge, avoid_stairs=False, indoor_only=False):
    """Same accessibility rules used by UCS, A* and Greedy."""
    if avoid_stairs and edge["type"] == "stairs":
        return False
    if indoor_only and edge.get("environment") != "indoor":
        return False
    return True


def route_cost(graph, path, avoid_stairs=False, indoor_only=False):
    """
    Recalculate a route's cost from the graph. Returns None if any step
    is not a permitted edge. For parallel edges, uses the cheapest
    permitted one.
    """
    total = 0
    for a, b in zip(path, path[1:]):
        costs = [e["cost"] for e in graph.get(a, [])
                 if e["to"] == b
                 and edge_allowed(e, avoid_stairs, indoor_only)]
        if not costs:
            return None
        total += min(costs)
    return total


def generate_grid_campus(size, seed, edge_keep=0.85):
    """
    Deterministic size x size campus map for testing.
    Neighbouring grid points are joined in both directions (so the map
    has cycles). Each edge costs at least its straight-line length, so
    the Euclidean heuristic never overestimates. edge_keep controls
    path density.
    """
    rng = random.Random(seed)
    coords = {}
    g = {}
    for r in range(size):
        for c in range(size):
            node = f"N{r}_{c}"
            coords[node] = (c, r)
            g[node] = []

    for r in range(size):
        for c in range(size):
            for dr, dc in ((0, 1), (1, 0)):
                r2, c2 = r + dr, c + dc
                if r2 >= size or c2 >= size or rng.random() > edge_keep:
                    continue
                a, b = f"N{r}_{c}", f"N{r2}_{c2}"
                edge_type = rng.choice(["flat", "ramp", "stairs", "elevator"])
                environment = rng.choice(["indoor", "outdoor"])
                cost = round(15 * rng.uniform(1.0, 2.0), 2)
                for x, y in ((a, b), (b, a)):
                    g[x].append({"to": y, "cost": cost, "type": edge_type,
                                 "environment": environment})
    return g, coords


class TestGreedy(unittest.TestCase):

    def test_normal_route(self):
        # E and SC tie at h=75; FIFO picks E
        result = greedy_best_first(graph, "S", "G", coordinates)

        self.assertTrue(result["solution_found"])
        self.assertEqual(result["path"], ["S", "B", "E", "G"])
        self.assertEqual(result["solution_cost"], 320)
        self.assertEqual(result["nodes_explored"], 4)

    def test_avoid_stairs(self):
        result = greedy_best_first(
            graph, "S", "G", coordinates,
            avoid_stairs=True
        )

        self.assertTrue(result["solution_found"])
        self.assertEqual(result["path"], ["S", "B", "E", "G"])
        self.assertEqual(result["solution_cost"], 320)

    def test_start_equals_goal(self):
        result = greedy_best_first(graph, "S", "S", coordinates)

        self.assertTrue(result["solution_found"])
        self.assertEqual(result["path"], ["S"])
        self.assertEqual(result["solution_cost"], 0)

    def test_unreachable_destination(self):
        result = greedy_best_first(graph, "G", "S", coordinates)

        self.assertFalse(result["solution_found"])
        self.assertEqual(result["path"], [])
        self.assertIsNone(result["solution_cost"])

    def test_accessibility_blocks_route(self):
        test_graph = {
            "A": [
                {"to": "B", "cost": 5, "type": "stairs"}
            ],
            "B": []
        }

        test_coordinates = {
            "A": (0, 0),
            "B": (0, 0)
        }

        result = greedy_best_first(
            test_graph, "A", "B", test_coordinates,
            avoid_stairs=True
        )

        self.assertFalse(result["solution_found"])

    def test_indoor_only(self):
        test_graph = {
            "A": [
                {"to": "B", "cost": 5, "type": "flat",
                 "environment": "outdoor"},
                {"to": "C", "cost": 8, "type": "ramp",
                 "environment": "indoor"}
            ],
            "B": [
                {"to": "D", "cost": 5, "type": "flat",
                 "environment": "indoor"}
            ],
            "C": [
                {"to": "D", "cost": 8, "type": "elevator",
                 "environment": "indoor"}
            ],
            "D": []
        }

        test_coordinates = {
            "A": (0, 0),
            "B": (0, 0),
            "C": (0, 0),
            "D": (0, 0)
        }

        result = greedy_best_first(
            test_graph, "A", "D", test_coordinates,
            indoor_only=True
        )

        self.assertTrue(result["solution_found"])
        self.assertEqual(result["path"], ["A", "C", "D"])
        self.assertEqual(result["solution_cost"], 16)

    def test_not_optimal_when_route_looks_wrong_way(self):
        # B looks closer to D, but the cheaper route is through C
        test_graph = {
            "A": [
                {"to": "B", "cost": 50, "type": "flat"},
                {"to": "C", "cost": 50, "type": "flat"}
            ],
            "B": [
                {"to": "D", "cost": 200, "type": "ramp"}
            ],
            "C": [
                {"to": "D", "cost": 80, "type": "flat"}
            ],
            "D": []
        }

        test_coordinates = {
            "A": (0, 0),
            "B": (3, 0),
            "C": (0, 3),
            "D": (4, 0)
        }

        greedy = greedy_best_first(
            test_graph, "A", "D", test_coordinates
        )
        optimal = ucs(test_graph, "A", "D")

        self.assertEqual(greedy["path"], ["A", "B", "D"])
        self.assertEqual(greedy["solution_cost"], 250)
        self.assertEqual(optimal["solution_cost"], 130)
        self.assertLessEqual(
            greedy["nodes_explored"], optimal["nodes_explored"]
        )

    def test_custom_heuristic(self):
        def zero(node, goal, coords):
            return 0

        result = greedy_best_first(
            graph, "S", "G", coordinates, heuristic=zero
        )

        self.assertTrue(result["solution_found"])
        self.assertEqual(result["path"][0], "S")
        self.assertEqual(result["path"][-1], "G")

    def test_negative_cost_rejected(self):
        test_graph = {
            "A": [
                {"to": "B", "cost": -1, "type": "flat"}
            ],
            "B": []
        }

        with self.assertRaises(ValueError):
            greedy_best_first(
                test_graph, "A", "B", {"A": (0, 0), "B": (0, 0)}
            )

    def test_metrics_returned(self):
        result = greedy_best_first(graph, "S", "G", coordinates)

        self.assertGreater(result["nodes_explored"], 0)
        self.assertGreaterEqual(result["max_frontier_size"], 1)
        self.assertGreaterEqual(result["execution_time"], 0)
        self.assertGreaterEqual(result["max_memory"], 0)


class TestGreedyBehaviour(unittest.TestCase):
    """Detailed checks of Greedy's expansion order, routes and costs."""

    # Fixture with a dead end: C looks closest but cannot reach G.
    # h (units): B = 9.43, C = 7.07, D = 8.25
    DEAD_END_COORDS = {
        "A": (0, 0), "B": (2, 5), "C": (5, 5), "D": (8, 8), "G": (10, 0)
    }

    @staticmethod
    def dead_end_graph(scale=1):
        return {
            "A": [
                {"to": "B", "cost": 1 * scale, "type": "flat"},
                {"to": "C", "cost": 5 * scale, "type": "flat"},
                {"to": "D", "cost": 20 * scale, "type": "flat"}
            ],
            "B": [{"to": "G", "cost": 1 * scale, "type": "flat"}],
            "C": [],
            "D": [{"to": "G", "cost": 20 * scale, "type": "flat"}],
            "G": []
        }

    # Test 1: simple valid path
    def test_simple_chain(self):
        test_graph = {
            "A": [{"to": "B", "cost": 10, "type": "flat"}],
            "B": [{"to": "C", "cost": 20, "type": "ramp"}],
            "C": []
        }
        test_coordinates = {"A": (0, 0), "B": (1, 0), "C": (2, 0)}

        result = greedy_best_first(test_graph, "A", "C", test_coordinates)

        self.assertTrue(result["solution_found"])
        self.assertEqual(result["path"], ["A", "B", "C"])
        self.assertEqual(result["solution_cost"], 30)
        self.assertEqual(result["nodes_explored"], 3)

    # Test 2: expansion follows the lowest h(n)
    def test_sample_graph_expansion_order(self):
        # h: S=150, L=R=134.2, B=75, then E=SC=75 (FIFO picks E), G=0
        result = greedy_best_first(graph, "S", "G", coordinates)

        self.assertEqual(result["expansion_order"], ["S", "B", "E", "G"])
        self.assertEqual(
            result["nodes_explored"], len(result["expansion_order"])
        )

    def test_expands_lowest_heuristic_and_recovers_from_dead_end(self):
        result = greedy_best_first(
            self.dead_end_graph(), "A", "G", self.DEAD_END_COORDS
        )

        # C (lowest h) is a dead end, then D, never B
        self.assertEqual(result["expansion_order"], ["A", "C", "D", "G"])
        self.assertEqual(result["path"], ["A", "D", "G"])
        self.assertEqual(result["solution_cost"], 40)

    def test_priority_ignores_edge_costs(self):
        # Scaling every edge cost must not change the expansion order,
        # because Greedy ranks the frontier by h(n) only (not g or g+h).
        cheap = greedy_best_first(
            self.dead_end_graph(1), "A", "G", self.DEAD_END_COORDS
        )
        costly = greedy_best_first(
            self.dead_end_graph(1000), "A", "G", self.DEAD_END_COORDS
        )

        self.assertEqual(cheap["expansion_order"], costly["expansion_order"])
        self.assertEqual(cheap["path"], costly["path"])
        self.assertEqual(costly["solution_cost"], 40000)

    # Test 3: Greedy can return a more expensive route than UCS
    def test_more_expensive_than_ucs(self):
        test_graph = self.dead_end_graph()

        greedy = greedy_best_first(
            test_graph, "A", "G", self.DEAD_END_COORDS
        )
        optimal = ucs(test_graph, "A", "G")

        self.assertEqual(optimal["path"], ["A", "B", "G"])
        self.assertEqual(optimal["solution_cost"], 2)
        self.assertGreater(greedy["solution_cost"], optimal["solution_cost"])

    # Test 4: accessibility restrictions
    def test_stairs_shortcut_avoided(self):
        test_graph = {
            "A": [
                {"to": "B", "cost": 75, "type": "stairs"},
                {"to": "C", "cost": 50, "type": "ramp"}
            ],
            "B": [{"to": "G", "cost": 75, "type": "flat"}],
            "C": [{"to": "D", "cost": 80, "type": "elevator"}],
            "D": [{"to": "G", "cost": 90, "type": "flat"}],
            "G": []
        }
        test_coordinates = {
            "A": (0, 0), "B": (5, 0), "C": (0, 3), "D": (5, 3), "G": (10, 0)
        }

        normal = greedy_best_first(test_graph, "A", "G", test_coordinates)
        self.assertEqual(normal["path"], ["A", "B", "G"])

        no_stairs = greedy_best_first(
            test_graph, "A", "G", test_coordinates, avoid_stairs=True
        )
        self.assertEqual(no_stairs["path"], ["A", "C", "D", "G"])
        self.assertEqual(no_stairs["solution_cost"], 220)
        self.assertIsNotNone(
            route_cost(test_graph, no_stairs["path"], avoid_stairs=True)
        )

    def test_parallel_edges_report_cheapest_permitted_edge(self):
        # Two buildings joined by a ramp, an elevator and stairs
        test_graph = {
            "A": [
                {"to": "B", "cost": 30, "type": "ramp"},
                {"to": "B", "cost": 10, "type": "elevator"},
                {"to": "B", "cost": 5, "type": "stairs"}
            ],
            "B": []
        }
        test_coordinates = {"A": (0, 0), "B": (1, 0)}

        result = greedy_best_first(test_graph, "A", "B", test_coordinates)
        self.assertEqual(result["solution_cost"], 5)

        result = greedy_best_first(
            test_graph, "A", "B", test_coordinates, avoid_stairs=True
        )
        self.assertEqual(result["solution_cost"], 10)
        self.assertEqual(
            result["solution_cost"],
            ucs(test_graph, "A", "B", avoid_stairs=True)["solution_cost"]
        )

    # Test 5: no possible route
    def test_indoor_only_on_graph_without_indoor_edges(self):
        # The sample graph has no "environment" data, so no edge counts
        # as indoor (same rule as UCS and A*).
        result = greedy_best_first(
            graph, "S", "G", coordinates, indoor_only=True
        )

        self.assertFalse(result["solution_found"])
        self.assertEqual(result["path"], [])
        self.assertIsNone(result["solution_cost"])
        self.assertEqual(result["nodes_explored"], 1)

    def test_disconnected_components(self):
        test_graph = {
            "A": [{"to": "B", "cost": 1, "type": "flat"}],
            "B": [{"to": "A", "cost": 1, "type": "flat"}],
            "C": [{"to": "D", "cost": 1, "type": "flat"}],
            "D": [{"to": "C", "cost": 1, "type": "flat"}]
        }
        test_coordinates = {
            "A": (0, 0), "B": (1, 0), "C": (2, 0), "D": (3, 0)
        }

        result = greedy_best_first(test_graph, "A", "D", test_coordinates)

        self.assertFalse(result["solution_found"])
        self.assertEqual(result["nodes_explored"], 2)

    # Test 6: start equals destination
    def test_start_equals_goal_expands_once(self):
        result = greedy_best_first(graph, "B", "B", coordinates)

        self.assertEqual(result["path"], ["B"])
        self.assertEqual(result["solution_cost"], 0)
        self.assertEqual(result["nodes_explored"], 1)

    # Test 7: cycles
    def test_cycle_terminates(self):
        test_graph = {
            "A": [{"to": "B", "cost": 1, "type": "flat"}],
            "B": [{"to": "C", "cost": 1, "type": "flat"}],
            "C": [{"to": "A", "cost": 1, "type": "flat"},
                  {"to": "C", "cost": 1, "type": "flat"}],
            "D": []
        }
        test_coordinates = {
            "A": (0, 0), "B": (1, 0), "C": (1, 1), "D": (5, 5)
        }

        result = greedy_best_first(test_graph, "A", "D", test_coordinates)

        self.assertFalse(result["solution_found"])
        self.assertEqual(result["nodes_explored"], 3)

    # Test 8: different generated map sizes, densities and settings
    def test_generated_maps_against_ucs(self):
        settings = [
            {},
            {"avoid_stairs": True},
            {"indoor_only": True},
            {"avoid_stairs": True, "indoor_only": True}
        ]

        for size in (5, 15, 40):
            for edge_keep in (1.0, 0.85, 0.6):
                test_graph, test_coordinates = generate_grid_campus(
                    size, seed=size * 100 + int(edge_keep * 100),
                    edge_keep=edge_keep
                )
                start = "N0_0"
                goal = f"N{size - 1}_{size - 1}"

                for options in settings:
                    with self.subTest(size=size, edge_keep=edge_keep,
                                      **options):
                        greedy = greedy_best_first(
                            test_graph, start, goal, test_coordinates,
                            **options
                        )
                        optimal = ucs(test_graph, start, goal, **options)

                        # Greedy graph search is complete on finite maps
                        self.assertEqual(greedy["solution_found"],
                                         optimal["solution_found"])

                        # Never expands a node twice
                        order = greedy["expansion_order"]
                        self.assertEqual(len(order), len(set(order)))
                        self.assertEqual(greedy["nodes_explored"], len(order))
                        self.assertLessEqual(len(order), size * size)

                        self.assertGreaterEqual(greedy["execution_time"], 0)
                        self.assertGreaterEqual(greedy["max_memory"], 0)

                        if not greedy["solution_found"]:
                            continue

                        path = greedy["path"]
                        self.assertEqual(path[0], start)
                        self.assertEqual(path[-1], goal)
                        self.assertEqual(len(path), len(set(path)))

                        # Every step is a permitted edge and the cost
                        # matches the graph's weights
                        recomputed = route_cost(test_graph, path, **options)
                        self.assertIsNotNone(recomputed)
                        self.assertAlmostEqual(
                            greedy["solution_cost"], recomputed
                        )

                        self.assertGreaterEqual(
                            greedy["solution_cost"],
                            optimal["solution_cost"] - 1e-9
                        )

    def test_generated_maps_are_reproducible(self):
        first = generate_grid_campus(10, seed=7)
        second = generate_grid_campus(10, seed=7)
        self.assertEqual(first, second)

        a = greedy_best_first(first[0], "N0_0", "N9_9", first[1])
        b = greedy_best_first(second[0], "N0_0", "N9_9", second[1])
        self.assertEqual(a["path"], b["path"])
        self.assertEqual(a["expansion_order"], b["expansion_order"])

    # Test 9: different start and goal selections
    def test_heuristic_depends_on_goal(self):
        # 1 coordinate unit = 15 metres
        self.assertEqual(heuristic("S", "G", coordinates), 150)
        self.assertEqual(heuristic("B", "G", coordinates), 75)
        self.assertAlmostEqual(
            heuristic("B", "SC", coordinates), math.sqrt(20) * 15
        )

    def test_route_changes_with_start_and_goal(self):
        to_science = greedy_best_first(graph, "S", "SC", coordinates)
        self.assertEqual(to_science["path"], ["S", "B", "SC"])
        self.assertEqual(to_science["solution_cost"], 240)

        to_engineering = greedy_best_first(graph, "S", "E", coordinates)
        self.assertEqual(to_engineering["path"], ["S", "B", "E"])
        self.assertEqual(to_engineering["solution_cost"], 220)

        from_library = greedy_best_first(graph, "L", "G", coordinates)
        self.assertEqual(from_library["path"], ["L", "E", "G"])
        self.assertEqual(from_library["solution_cost"], 220)

    # Directed edges and invalid input
    def test_directed_edges(self):
        test_graph = {
            "A": [{"to": "B", "cost": 1, "type": "flat"}],
            "B": []
        }
        test_coordinates = {"A": (0, 0), "B": (1, 0)}

        self.assertTrue(greedy_best_first(
            test_graph, "A", "B", test_coordinates)["solution_found"])
        self.assertFalse(greedy_best_first(
            test_graph, "B", "A", test_coordinates)["solution_found"])

    def test_unknown_location_rejected(self):
        with self.assertRaises(ValueError):
            greedy_best_first(graph, "S", "Nowhere", coordinates)
        with self.assertRaises(ValueError):
            greedy_best_first(graph, "Nowhere", "G", coordinates)

    def test_memory_tracing_stopped_after_error(self):
        if tracemalloc.is_tracing():
            self.skipTest("tracemalloc already running")

        with self.assertRaises(ValueError):
            greedy_best_first(
                {"A": [{"to": "B", "cost": -1, "type": "flat"}], "B": []},
                "A", "B", {"A": (0, 0), "B": (1, 0)}
            )

        self.assertFalse(tracemalloc.is_tracing())

    # Experiment compatibility: same graph instance, same result keys
    def test_same_result_format_as_ucs_and_astar(self):
        test_graph, test_coordinates = generate_grid_campus(12, seed=3)

        results = [
            greedy_best_first(test_graph, "N0_0", "N11_11", test_coordinates),
            ucs(test_graph, "N0_0", "N11_11"),
            astar(test_graph, "N0_0", "N11_11", test_coordinates)
        ]

        shared_keys = set(results[1])
        self.assertEqual(shared_keys, set(results[2]))
        self.assertTrue(shared_keys.issubset(results[0]))


class TestGreedyOnExperimentMaps(unittest.TestCase):
    """
    Greedy on the same round maps the experiment engine generates, called
    through the same adapters, so the checks cover the real experiment inputs.
    """

    FILTERS = [
        {"avoid_stairs": False, "indoor_only": False},
        {"avoid_stairs": True, "indoor_only": False},
        {"avoid_stairs": False, "indoor_only": True},
        {"avoid_stairs": True, "indoor_only": True},
    ]

    def test_all_presets_and_filters_against_ucs_and_astar(self):
        from experiments.adapters import ALGORITHMS
        from graphs.map_presets import PRESETS
        from graphs.map_rounds import generate_round_map

        for preset in PRESETS:
            for n in (50, 100):
                for round_index in (1, 2, 3):
                    map_dict = generate_round_map(preset, n, round_index, 42)
                    test_graph = map_dict["graph"]
                    test_coordinates = map_dict["coordinates"]
                    start = map_dict["meta"]["start"]
                    goal = map_dict["meta"]["goal"]

                    # The straight-line heuristic (15 m per unit) never
                    # exceeds an edge's cost on generated maps
                    for node, edges in test_graph.items():
                        for edge in edges:
                            self.assertLessEqual(
                                heuristic(node, edge["to"], test_coordinates),
                                edge["cost"] + 1e-6
                            )

                    for options in self.FILTERS:
                        with self.subTest(preset=preset, n=n,
                                          round=round_index, **options):
                            results = {
                                name: run(map_dict, start, goal, **options)
                                for name, run in ALGORITHMS.items()
                            }
                            greedy = results["greedy"]
                            optimal = results["ucs"]

                            # Same instance and filters: all agree on
                            # whether a route exists
                            self.assertEqual(greedy["solution_found"],
                                             optimal["solution_found"])
                            self.assertEqual(results["astar"]["solution_found"],
                                             optimal["solution_found"])

                            if not greedy["solution_found"]:
                                self.assertEqual(greedy["path"], [])
                                self.assertIsNone(greedy["solution_cost"])
                                continue

                            path = greedy["path"]
                            self.assertEqual((path[0], path[-1]), (start, goal))
                            self.assertEqual(len(path), len(set(path)))

                            # Every step obeys the filters, and the reported
                            # cost matches the graph's edge weights
                            recomputed = route_cost(test_graph, path, **options)
                            self.assertIsNotNone(recomputed)
                            self.assertAlmostEqual(greedy["solution_cost"],
                                                   recomputed, places=6)

                            # Valid but never cheaper than the optimum
                            self.assertGreaterEqual(
                                greedy["solution_cost"],
                                optimal["solution_cost"] - 1e-9
                            )
                            self.assertAlmostEqual(
                                results["astar"]["solution_cost"],
                                optimal["solution_cost"], places=6
                            )

    def test_reachable_indoor_and_combined_routes(self):
        """
        The generator's fixed start/goal sit at opposite corners and are
        never in the same indoor building, so indoor-only experiment cases
        have no route. Pick endpoints inside one indoor building instead to
        check that reachable indoor-only and indoor + stairs-free routes work.
        """
        from experiments.adapters import ALGORITHMS
        from graphs.map_rounds import generate_round_map

        def largest_component(test_graph, options):
            seen, best = set(), set()
            for source in test_graph:
                if source in seen:
                    continue
                component, stack = {source}, [source]
                seen.add(source)
                while stack:
                    node = stack.pop()
                    for edge in test_graph[node]:
                        if (edge_allowed(edge, **options)
                                and edge["to"] not in seen):
                            seen.add(edge["to"])
                            component.add(edge["to"])
                            stack.append(edge["to"])
                if len(component) > len(best):
                    best = component
            return best

        checked = {"indoor_only": 0, "combined": 0}
        for preset in ("stair_heavy", "balanced_campus", "sparse_corridors"):
            map_dict = generate_round_map(preset, 400, 1, 42)
            test_graph = map_dict["graph"]
            test_coordinates = map_dict["coordinates"]

            for label, options in (
                ("indoor_only", {"avoid_stairs": False, "indoor_only": True}),
                ("combined", {"avoid_stairs": True, "indoor_only": True}),
            ):
                component = sorted(largest_component(test_graph, options))
                if len(component) < 10:
                    continue
                # Farthest pair (by coordinates) inside the same building
                start, goal = max(
                    ((a, b) for a in component for b in component if a < b),
                    key=lambda pair: heuristic(pair[0], pair[1],
                                               test_coordinates)
                )
                with self.subTest(preset=preset, mode=label):
                    results = {
                        name: run(map_dict, start, goal, **options)
                        for name, run in ALGORITHMS.items()
                    }
                    for result in results.values():
                        self.assertTrue(result["solution_found"])

                    path = results["greedy"]["path"]
                    self.assertEqual((path[0], path[-1]), (start, goal))
                    self.assertGreater(len(path), 2)
                    # Every step is indoor (and stair-free when combined)
                    recomputed = route_cost(test_graph, path, **options)
                    self.assertIsNotNone(recomputed)
                    self.assertAlmostEqual(results["greedy"]["solution_cost"],
                                           recomputed, places=6)
                    self.assertGreaterEqual(
                        results["greedy"]["solution_cost"],
                        results["ucs"]["solution_cost"] - 1e-9
                    )
                    self.assertAlmostEqual(results["astar"]["solution_cost"],
                                           results["ucs"]["solution_cost"],
                                           places=6)
                    checked[label] += 1

        # At least one reachable scenario of each kind was exercised
        self.assertGreaterEqual(checked["indoor_only"], 1)
        self.assertGreaterEqual(checked["combined"], 1)


if __name__ == "__main__":
    unittest.main()
