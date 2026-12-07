import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from algorithms.astar import astar, heuristic, calculate_safe_scale
from algorithms.ucs import ucs
from graphs.sample_graph import graph, coordinates


class TestAStarAdvanced(unittest.TestCase):

    def test_heuristic_consistency(self):
        scale = calculate_safe_scale(graph, coordinates)

        for goal in coordinates:
            for node, edges in graph.items():
                for edge in edges:
                    h_current = heuristic(
                        node, goal, coordinates, scale
                    )

                    h_neighbor = heuristic(
                        edge["to"], goal, coordinates, scale
                    )

                    self.assertLessEqual(
                        h_current,
                        edge["cost"] + h_neighbor + 1e-9
                    )

    def test_heuristic_overestimation(self):
        test_graph = {
            "A": [
                {"to": "B", "cost": 1, "type": "flat"},
                {"to": "C", "cost": 10, "type": "flat"}
            ],
            "B": [
                {"to": "C", "cost": 1, "type": "flat"}
            ],
            "C": []
        }

        coords = {
            "A": (0, 0),
            "B": (100, 100),
            "C": (1, 0)
        }

        result = astar(test_graph, "A", "C", coords)

        self.assertTrue(result["solution_found"])
        self.assertEqual(result["solution_cost"], 2)
        self.assertEqual(result["path"], ["A", "B", "C"])

    def test_astar_matches_ucs(self):
        for start in coordinates:
            for goal in coordinates:
                for avoid_stairs in [False, True]:
                    for indoor_only in [False, True]:

                        a = astar(
                            graph, start, goal, coordinates,
                            avoid_stairs=avoid_stairs,
                            indoor_only=indoor_only
                        )

                        u = ucs(
                            graph, start, goal,
                            avoid_stairs=avoid_stairs,
                            indoor_only=indoor_only
                        )

                        self.assertEqual(
                            a["solution_found"],
                            u["solution_found"]
                        )

                        self.assertEqual(
                            a["solution_cost"],
                            u["solution_cost"]
                        )

    def test_large_graph(self):
        size = 1000

        large_graph = {
            str(i): [
                {
                    "to": str(i + 1),
                    "cost": 15,
                    "type": "flat"
                }
            ]
            for i in range(size - 1)
        }

        large_graph[str(size - 1)] = []

        coords = {
            str(i): (i, 0)
            for i in range(size)
        }

        result = astar(
            large_graph, "0", str(size - 1), coords
        )

        self.assertTrue(result["solution_found"])
        self.assertEqual(result["solution_cost"], 14985)
        self.assertEqual(len(result["path"]), 1000)

    def test_combined_accessibility(self):
        test_graph = {
            "A": [
                {
                    "to": "B", "cost": 5,
                    "type": "stairs",
                    "environment": "indoor"
                },
                {
                    "to": "C", "cost": 10,
                    "type": "ramp",
                    "environment": "outdoor"
                },
                {
                    "to": "D", "cost": 20,
                    "type": "elevator",
                    "environment": "indoor"
                }
            ],
            "B": [
                {
                    "to": "D", "cost": 5,
                    "type": "flat",
                    "environment": "indoor"
                }
            ],
            "C": [
                {
                    "to": "D", "cost": 5,
                    "type": "flat",
                    "environment": "indoor"
                }
            ],
            "D": []
        }

        coords = {
            "A": (0, 0),
            "B": (1, 0),
            "C": (0, 1),
            "D": (1, 1)
        }

        result = astar(
            test_graph, "A", "D", coords,
            avoid_stairs=True,
            indoor_only=True
        )

        self.assertTrue(result["solution_found"])
        self.assertEqual(result["path"], ["A", "D"])
        self.assertEqual(result["solution_cost"], 20)

    def test_negative_edge_cost(self):
        test_graph = {
            "A": [
                {"to": "B", "cost": -5, "type": "flat"}
            ],
            "B": []
        }

        coords = {"A": (0, 0), "B": (1, 0)}

        with self.assertRaises(ValueError):
            astar(test_graph, "A", "B", coords)


if __name__ == "__main__":
    unittest.main()
