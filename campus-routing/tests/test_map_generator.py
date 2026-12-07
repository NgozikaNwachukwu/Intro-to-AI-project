import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from algorithms.astar import astar, calculate_safe_scale
from algorithms.greedy import greedy_best_first
from algorithms.ucs import ucs
from graphs.map_generator import generate_map, generate_suite
from graphs.map_io import load_map, save_map
from graphs.map_presets import CV_BANDS, PRESETS, make_spec
from graphs.map_stats import measure_map, validate_map


class TestMapGenerator(unittest.TestCase):

    def test_preset_targets_and_map_invariants(self):
        for preset in PRESETS:
            for size in (20, 50, 200):
                with self.subTest(preset=preset, size=size):
                    map_dict = generate_map(preset, size, base_seed=7)
                    spec = make_spec(preset, size, base_seed=7)
                    stats = measure_map(map_dict)

                    self.assertEqual(stats["n_nodes"], size)
                    self.assertEqual(stats["n_edges"], spec.n_edges)
                    self.assertTrue(stats["is_connected"])
                    self.assertEqual(len(map_dict["meta"]["indoor_nodes"]), spec.indoor_nodes)
                    self.assertEqual(len(set(map_dict["coordinates"].values())), size)
                    self.assertEqual(validate_map(map_dict), [])
                    self.assertLessEqual(
                        max(map(len, map_dict["graph"].values())),
                        math.ceil(PRESETS[preset].avg_degree[1]) + 3,
                    )

                    actual_counts = {name: 0 for name in ("flat", "stairs", "ramp", "elevator")}
                    for node, edges in map_dict["graph"].items():
                        for edge in edges:
                            if node < edge["to"]:
                                actual_counts[edge["type"]] += 1
                                distance = (
                                    (map_dict["coordinates"][node][0] - map_dict["coordinates"][edge["to"]][0]) ** 2
                                    + (map_dict["coordinates"][node][1] - map_dict["coordinates"][edge["to"]][1]) ** 2
                                ) ** 0.5
                                self.assertGreaterEqual(edge["cost"] + 1e-9, 15 * distance)
                    for key, count in spec.edge_counts.items():
                        actual_type = {"ramps": "ramp", "elevators": "elevator"}.get(key, key)
                        self.assertEqual(actual_counts[actual_type], count)
                        actual_pct = 100 * count / spec.n_edges
                        expected_min, expected_max = PRESETS[preset].type_pct[key]
                        self.assertGreaterEqual(actual_pct, expected_min - 5)
                        self.assertLessEqual(actual_pct, expected_max + 5)

    def test_indoor_heavy_presets_have_an_indoor_route(self):
        for preset, preset_data in PRESETS.items():
            if preset_data.indoor_pct[0] < 40:
                continue
            with self.subTest(preset=preset):
                map_dict = generate_map(preset, 80, base_seed=31)
                indoor_nodes = set(map_dict["meta"]["indoor_nodes"])
                has_indoor_edge = any(
                    edge["environment"] == "indoor" and edge["to"] in indoor_nodes
                    for node in indoor_nodes
                    for edge in map_dict["graph"][node]
                )
                self.assertTrue(has_indoor_edge)

    def test_astar_and_ucs_agree_with_filters(self):
        for preset in PRESETS:
            with self.subTest(preset=preset):
                map_dict = generate_map(preset, 30, base_seed=19)
                graph = map_dict["graph"]
                start = map_dict["meta"]["start"]
                goal = map_dict["meta"]["goal"]
                coordinates = map_dict["coordinates"]
                self.assertEqual(calculate_safe_scale(graph, coordinates), 15.0)
                for avoid_stairs, indoor_only in ((False, False), (True, False), (False, True), (True, True)):
                    a_result = astar(
                        graph, start, goal, coordinates,
                        avoid_stairs=avoid_stairs, indoor_only=indoor_only,
                    )
                    u_result = ucs(
                        graph, start, goal,
                        avoid_stairs=avoid_stairs, indoor_only=indoor_only,
                    )
                    greedy_result = greedy_best_first(
                        graph, start, goal, coordinates,
                        avoid_stairs=avoid_stairs, indoor_only=indoor_only,
                    )
                    self.assertEqual(a_result["solution_found"], u_result["solution_found"])
                    self.assertEqual(a_result["solution_cost"], u_result["solution_cost"])
                    self.assertEqual(greedy_result["solution_found"], u_result["solution_found"])
                    if greedy_result["solution_found"]:
                        self.assertEqual(greedy_result["path"][0], start)
                        self.assertEqual(greedy_result["path"][-1], goal)
                        reported_cost = sum(
                            next(edge["cost"] for edge in graph[source] if edge["to"] == target)
                            for source, target in zip(
                                greedy_result["path"], greedy_result["path"][1:]
                            )
                        )
                        self.assertAlmostEqual(greedy_result["solution_cost"], reported_cost)

    def test_deterministic_across_hash_seeds(self):
        project_dir = Path(__file__).resolve().parents[1]
        script = (
            "import json; from graphs.map_generator import generate_map; "
            "print(json.dumps(generate_map('dense_web', 30, 11), sort_keys=True))"
        )
        outputs = []
        for hash_seed in ("1", "98765"):
            environment = dict(os.environ, PYTHONHASHSEED=hash_seed)
            result = subprocess.run(
                [sys.executable, "-c", script],
                cwd=project_dir,
                env=environment,
                check=True,
                capture_output=True,
                text=True,
            )
            outputs.append(result.stdout)
        self.assertEqual(outputs[0], outputs[1])

    def test_json_round_trip(self):
        map_dict = generate_map("accessibility", 30, 3)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "nested" / "map.json"
            save_map(map_dict, path)
            loaded = load_map(path)
        self.assertEqual(json.dumps(map_dict, sort_keys=True), json.dumps(loaded, sort_keys=True))
        self.assertTrue(all(isinstance(point, tuple) for point in loaded["coordinates"].values()))

    def test_suite_handles_one_shot_sizes(self):
        result = list(generate_suite(iter((20, 24)), presets=("open_quad",), base_seed=5))
        self.assertEqual([entry[1] for entry in result], [20, 24])
        self.assertEqual([entry[0] for entry in result], [2, 2])

    def test_weight_variance_bands_across_seeds(self):
        for preset, preset_data in PRESETS.items():
            cvs = [generate_map(preset, 200, seed)["meta"]["stats"]["cv"] for seed in range(5)]
            mean_cv = sum(cvs) / len(cvs)
            low, high = CV_BANDS[preset_data.expected_cv_band]
            with self.subTest(preset=preset, mean_cv=mean_cv):
                self.assertGreaterEqual(mean_cv, low)
                self.assertLess(mean_cv, high)

    def test_large_map_smoke(self):
        map_dict = generate_map("dense_web", 1000, base_seed=42)
        self.assertEqual(len(map_dict["graph"]), 1000)
        self.assertTrue(map_dict["meta"]["stats"]["is_connected"])
        self.assertEqual(validate_map(map_dict), [])


if __name__ == "__main__":
    unittest.main()