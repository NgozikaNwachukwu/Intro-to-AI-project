
import unittest
import tracemalloc
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from algorithms.ucs import ucs
from algorithms.astar import astar
from graphs.map_generator import generate_map
from graphs.map_presets import PRESETS


class TestUCSAdvanced(unittest.TestCase):

    def test_combined_accessibility(self):
        graph = {
            "A": [
                {"to": "D", "cost": 2, "type": "stairs",
                 "environment": "indoor"},
                {"to": "D", "cost": 4, "type": "flat",
                 "environment": "outdoor"},
                {"to": "B", "cost": 5, "type": "ramp",
                 "environment": "indoor"}
            ],
            "B": [
                {"to": "D", "cost": 5, "type": "elevator",
                 "environment": "indoor"}
            ],
            "D": []
        }

        result = ucs(
            graph, "A", "D",
            avoid_stairs=True,
            indoor_only=True
        )

        self.assertTrue(result["solution_found"])
        self.assertEqual(result["path"], ["A", "B", "D"])
        self.assertEqual(result["solution_cost"], 10)

    def test_negative_edge_cost(self):
        graph = {
            "A": [{"to": "B", "cost": -5, "type": "flat"}],
            "B": []
        }

        with self.assertRaises(ValueError):
            ucs(graph, "A", "B")

    def test_invalid_locations(self):
        graph = {"A": [], "B": []}

        with self.assertRaises(ValueError):
            ucs(graph, "X", "B")

        with self.assertRaises(ValueError):
            ucs(graph, "A", "X")

    def test_memory_cleanup_after_error(self):
        graph = {
            "A": [{"to": "B", "cost": -1, "type": "flat"}],
            "B": []
        }

        with self.assertRaises(ValueError):
            ucs(graph, "A", "B")

        self.assertFalse(tracemalloc.is_tracing())

    def test_cyclic_graph(self):
        graph = {
            "A": [{"to": "B", "cost": 2, "type": "flat"}],
            "B": [
                {"to": "A", "cost": 2, "type": "flat"},
                {"to": "C", "cost": 3, "type": "flat"}
            ],
            "C": []
        }

        result = ucs(graph, "A", "C")

        self.assertTrue(result["solution_found"])
        self.assertEqual(result["path"], ["A", "B", "C"])
        self.assertEqual(result["solution_cost"], 5)
        self.assertEqual(result["nodes_explored"], 3)

    def test_parallel_edges(self):
        graph = {
            "A": [
                {"to": "B", "cost": 2, "type": "stairs"},
                {"to": "B", "cost": 10, "type": "flat"},
                {"to": "B", "cost": 5, "type": "ramp"}
            ],
            "B": []
        }

        normal = ucs(graph, "A", "B")
        accessible = ucs(graph, "A", "B", avoid_stairs=True)

        self.assertEqual(normal["solution_cost"], 2)
        self.assertEqual(accessible["solution_cost"], 5)

    def test_zero_cost_edges(self):
        graph = {
            "A": [{"to": "B", "cost": 0, "type": "flat"}],
            "B": [{"to": "C", "cost": 3, "type": "flat"}],
            "C": []
        }

        result = ucs(graph, "A", "C")

        self.assertTrue(result["solution_found"])
        self.assertEqual(result["solution_cost"], 3)

    def test_all_generated_presets(self):
        for preset in PRESETS:
            with self.subTest(preset=preset):
                campus = generate_map(preset, 100, 42)

                result = ucs(
                    campus["graph"],
                    campus["meta"]["start"],
                    campus["meta"]["goal"]
                )

                self.assertTrue(result["solution_found"])
                self.assertGreater(result["solution_cost"], 0)
                self.assertLessEqual(result["nodes_explored"], 100)

    def test_generated_route_validity(self):
        configurations = [
            (False, False),
            (True, False),
            (False, True),
            (True, True)
        ]

        for preset in PRESETS:
            campus = generate_map(preset, 100, 42)
            graph = campus["graph"]
            start = campus["meta"]["start"]
            goal = campus["meta"]["goal"]

            for stairs, indoor in configurations:
                with self.subTest(
                    preset=preset, stairs=stairs, indoor=indoor
                ):
                    result = ucs(
                        graph, start, goal,
                        avoid_stairs=stairs,
                        indoor_only=indoor
                    )

                    if not result["solution_found"]:
                        self.assertEqual(result["path"], [])
                        self.assertIsNone(result["solution_cost"])
                        continue

                    path = result["path"]
                    total_cost = 0

                    self.assertEqual(path[0], start)
                    self.assertEqual(path[-1], goal)

                    for source, target in zip(path, path[1:]):
                        valid_edges = [
                            edge for edge in graph[source]
                            if edge["to"] == target
                            and (not stairs or edge["type"] != "stairs")
                            and (
                                not indoor
                                or edge.get("environment") == "indoor"
                            )
                        ]

                        self.assertTrue(valid_edges)

                        total_cost += min(
                            edge["cost"] for edge in valid_edges
                        )

                    self.assertAlmostEqual(
                        total_cost, result["solution_cost"], places=6
                    )

    def test_optimality_against_astar(self):
        for preset in PRESETS:
            campus = generate_map(preset, 100, 42)

            for stairs, indoor in [
                (False, False),
                (True, False),
                (False, True),
                (True, True)
            ]:
                with self.subTest(
                    preset=preset, stairs=stairs, indoor=indoor
                ):
                    graph = campus["graph"]
                    start = campus["meta"]["start"]
                    goal = campus["meta"]["goal"]

                    u = ucs(
                        graph, start, goal,
                        avoid_stairs=stairs,
                        indoor_only=indoor
                    )

                    a = astar(
                        graph, start, goal,
                        campus["coordinates"],
                        avoid_stairs=stairs,
                        indoor_only=indoor
                    )

                    self.assertEqual(
                        u["solution_found"], a["solution_found"]
                    )

                    if u["solution_found"]:
                        self.assertAlmostEqual(
                            u["solution_cost"],
                            a["solution_cost"],
                            places=6
                        )

    def test_large_generated_graph(self):
        campus = generate_map("balanced_campus", 500, 42)

        result = ucs(
            campus["graph"],
            campus["meta"]["start"],
            campus["meta"]["goal"]
        )

        self.assertTrue(result["solution_found"])
        self.assertGreater(result["solution_cost"], 0)
        self.assertLessEqual(result["nodes_explored"], 500)
        self.assertGreater(result["max_memory"], 0)
        self.assertGreater(result["execution_time"], 0)


if __name__ == "__main__":
    unittest.main()
