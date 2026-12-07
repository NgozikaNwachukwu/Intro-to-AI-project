import json
import subprocess
import sys
import time
from functools import lru_cache
from pathlib import Path
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from algorithms.astar import astar
from algorithms.greedy import greedy_best_first
from algorithms.ucs import ucs
from graphs.map_generator import generate_map
from graphs.map_presets import PRESETS
from navigation import Conditions, MODES, plan_route
from navigation.compare import accessibility_detour, compare_modes
from navigation.directions import build_directions, directions_text
from navigation.geometry import convex_hull
from navigation.models import RouteResult
from navigation.reachability import reachable_from
from navigation.routing import _call_algorithm
from navigation.sample_map import sample_map
from navigation.trace import MODULES, trace_search
from navigation.verify import verify_route


@lru_cache(maxsize=12)
def _map(preset, size):
    return generate_map(preset, size, 42)


def _direct(map_dict, mode, start, goal, conditions):
    if mode == "Quick Preview":
        return greedy_best_first(
            map_dict["graph"], start, goal, map_dict["coordinates"],
            conditions.avoid_stairs, conditions.indoor_only,
        )
    if mode == "Get Directions":
        return astar(
            map_dict["graph"], start, goal, map_dict["coordinates"],
            conditions.avoid_stairs, conditions.indoor_only,
        )
    return ucs(
        map_dict["graph"], start, goal,
        conditions.avoid_stairs, conditions.indoor_only,
    )


class TestNavigation(unittest.TestCase):

    def test_plan_route_matches_direct_algorithms_on_generated_and_sample_maps(self):
        for map_dict in (_map("balanced_campus", 30), sample_map()):
            start, goal = map_dict["meta"]["start"], map_dict["meta"]["goal"]
            for mode in MODES:
                with self.subTest(preset=map_dict["meta"]["preset"], mode=mode):
                    result = plan_route(map_dict, start, goal, mode)
                    direct = _direct(map_dict, mode, start, goal, Conditions())
                    self.assertIsInstance(result, RouteResult)
                    self.assertEqual(result.path, direct["path"])
                    self.assertEqual(result.cost, direct["solution_cost"])
                    self.assertEqual(result.found, direct["solution_found"])
                    self.assertEqual(result.nodes_explored, direct["nodes_explored"])
                    self.assertEqual(result.max_queue_size, direct["max_frontier_size"])
                    self.assertGreater(result.time_ms, 0)
                    self.assertEqual(result.memory_kib, direct["max_memory"] / 1024)
                    if result.found:
                        self.assertTrue(result.check.passed)
                        self.assertLessEqual(result.walking_distance_m, result.cost + 1e-8)

    def test_verify_route_rejects_forbidden_and_missing_edges(self):
        map_dict = sample_map()
        self.assertTrue(verify_route(map_dict, ["S", "B"], Conditions()).passed)
        stairs = verify_route(map_dict, ["S", "L"], Conditions(avoid_stairs=True))
        self.assertFalse(stairs.passed)
        self.assertTrue(any("stairs" in item for item in stairs.violations))
        outdoor = verify_route(map_dict, ["S", "B"], Conditions(indoor_only=True))
        self.assertFalse(outdoor.passed)
        self.assertTrue(any("building" in item for item in outdoor.violations))
        missing = verify_route(map_dict, ["S", "G"])
        self.assertFalse(missing.passed)

    def test_reachable_set_matches_ucs_for_every_destination(self):
        for preset in PRESETS:
            map_dict = _map(preset, 30)
            start = map_dict["meta"]["start"]
            conditions = Conditions(avoid_stairs=True)
            reachable = reachable_from(map_dict, start, conditions)
            for goal in map_dict["graph"]:
                direct = ucs(
                    map_dict["graph"], start, goal,
                    avoid_stairs=conditions.avoid_stairs,
                    indoor_only=conditions.indoor_only,
                )
                self.assertEqual(direct["solution_found"], goal in reachable)

    def test_tracing_matches_plain_runs_across_presets_and_filters(self):
        filter_options = (
            Conditions(),
            Conditions(avoid_stairs=True),
            Conditions(indoor_only=True),
        )
        for preset in PRESETS:
            for size in (30, 150):
                map_dict = _map(preset, size)
                start, goal = map_dict["meta"]["start"], map_dict["meta"]["goal"]
                for mode in MODES:
                    for conditions in filter_options:
                        with self.subTest(preset=preset, size=size, mode=mode, conditions=conditions):
                            plain = plan_route(map_dict, start, goal, mode, conditions)
                            original_heapq = MODULES[MODES[mode].algorithm].heapq
                            trace = trace_search(map_dict, start, goal, mode, conditions)
                            self.assertIs(MODULES[MODES[mode].algorithm].heapq, original_heapq)
                            self.assertEqual(len(trace.expanded), plain.nodes_explored)
                            self.assertEqual(len(trace.waiting_after), plain.nodes_explored)
                            self.assertEqual(trace.path, plain.path)
                            self.assertEqual(trace.cost, plain.cost)
                            self.assertEqual(trace.found, plain.found)
                            if mode == "Quick Preview":
                                self.assertEqual(trace.expanded, greedy_best_first(
                                    map_dict["graph"], start, goal, map_dict["coordinates"],
                                    conditions.avoid_stairs, conditions.indoor_only,
                                )["expansion_order"])

    def test_trace_restores_heapq_when_algorithm_raises(self):
        original = MODULES["astar"].heapq
        with patch("navigation.trace._call_algorithm", side_effect=RuntimeError("failure")):
            with self.assertRaises(RuntimeError):
                trace_search(_map("balanced_campus", 30), "N0", "N1", "Get Directions")
        self.assertIs(MODULES["astar"].heapq, original)

    def test_navigation_imports_without_ui_libraries(self):
        script = (
            "import builtins; original=builtins.__import__; "
            "blocked=('streamlit','plotly'); "
            "builtins.__import__=lambda name,*a,**k: (_ for _ in ()).throw(ImportError(name)) "
            "if name.startswith(blocked) else original(name,*a,**k); "
            "import navigation; print('ok')"
        )
        result = subprocess.run(
            [sys.executable, "-c", script], cwd=ROOT, capture_output=True,
            text=True, check=True,
        )
        self.assertEqual(result.stdout.strip(), "ok")

    def test_directions_merge_flat_edges_only(self):
        map_dict = _map("balanced_campus", 50)
        route = plan_route(
            map_dict, map_dict["meta"]["start"], map_dict["meta"]["goal"],
        )
        directions = build_directions(map_dict, route)
        self.assertEqual(directions[0].kind, "start")
        self.assertEqual(directions[-1].kind, "arrive")
        travel = [step for step in directions if step.kind == "travel"]
        self.assertAlmostEqual(sum(step.length_m for step in travel), route.walking_distance_m)
        self.assertAlmostEqual(sum(step.cost for step in travel), route.cost)
        for step in travel:
            if step.edge_type != "flat":
                self.assertEqual(step.text.count("to "), 1)
        text = directions_text(directions)
        self.assertIn("Start at", text)
        self.assertIn("Arrive at", text)

    def test_comparison_and_accessibility_detour(self):
        map_dict = _map("stair_heavy", 50)
        start, goal = map_dict["meta"]["start"], map_dict["meta"]["goal"]
        results = compare_modes(map_dict, start, goal, Conditions(avoid_stairs=True))
        if results["Verified Accessible"].found:
            self.assertEqual(results["Get Directions"].cost, results["Verified Accessible"].cost)
            if results["Quick Preview"].found:
                self.assertGreaterEqual(
                    results["Quick Preview"].cost,
                    results["Verified Accessible"].cost,
                )
        detour = accessibility_detour(map_dict, start, goal, Conditions(avoid_stairs=True))
        if detour.unrestricted.found and detour.restricted.found:
            self.assertGreaterEqual(detour.extra_cost, 0)
            self.assertGreaterEqual(detour.extra_walking_distance_m, 0)
            self.assertTrue(all(step.edge_type == "stairs" for step in detour.avoided))

    def test_detour_is_zero_when_unrestricted_route_meets_needs(self):
        map_dict = _map("accessibility", 30)
        detour = accessibility_detour(
            map_dict,
            map_dict["meta"]["start"],
            map_dict["meta"]["goal"],
            Conditions(avoid_stairs=True),
        )
        self.assertTrue(detour.no_detour_needed)
        self.assertEqual(detour.extra_cost, 0)
        self.assertEqual(detour.extra_walking_distance_m, 0)

    def test_plan_and_trace_400_nodes_under_two_seconds(self):
        map_dict = _map("balanced_campus", 400)
        start, goal = map_dict["meta"]["start"], map_dict["meta"]["goal"]
        started = time.perf_counter()
        plan_route(map_dict, start, goal, "Get Directions")
        trace_search(map_dict, start, goal, "Get Directions")
        self.assertLess(time.perf_counter() - started, 2.0)

    def test_convex_hull(self):
        hull = convex_hull([(0, 0), (1, 0), (1, 1), (0, 1), (0.5, 0.5)])
        self.assertEqual(len(hull), 4)
        self.assertEqual(convex_hull([(1, 1)]), [(1, 1)])


if __name__ == "__main__":
    unittest.main()