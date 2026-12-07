import json
from pathlib import Path
import sys
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.figures import compare_figures, map_figure
from app.theme import (
    GRAPHIC_COLORS,
    MAP_BACKGROUND,
    TEXT_COLORS,
    contrast_ratio,
)
from graphs.map_generator import generate_map
from navigation import MODES
from navigation.models import EdgeStep, RouteResult
from navigation import Conditions
from navigation.routing import plan_route
from navigation.sample_map import sample_map


def _ten_node_map():
    nodes = [f"N{index}" for index in range(10)]
    coordinates = {node: (float(index), 0.0) for index, node in enumerate(nodes)}
    graph = {node: [] for node in nodes}
    for index, source in enumerate(nodes):
        target = nodes[(index + 1) % len(nodes)]
        graph[source].append({"to": target, "cost": 15.0, "type": "flat", "environment": "outdoor"})
        graph[target].append({"to": source, "cost": 15.0, "type": "flat", "environment": "outdoor"})
    return {
        "graph": graph,
        "coordinates": coordinates,
        "location_names": {node: f"Location {index}" for index, node in enumerate(nodes)},
        "meta": {"start": "N0", "goal": "N5", "indoor_nodes": []},
    }


class TestFigures(unittest.TestCase):

    def test_map_figure_constant_traces_json_and_markers(self):
        maps = [
            _ten_node_map(),
            generate_map("balanced_campus", 40, 42),
            generate_map("balanced_campus", 400, 42),
            sample_map(),
        ]
        counts = []
        for map_dict in maps:
            start = map_dict["meta"]["start"]
            goal = map_dict["meta"]["goal"]
            route = plan_route(map_dict, start, goal)
            figure = map_figure(map_dict, route=route)
            figure.to_json()
            counts.append(len(figure.data))
            names = [trace.name for trace in figure.data]
            self.assertIn("S · Start", names)
            self.assertIn("G · Destination", names)
            self.assertIn("Chosen route", names)
        self.assertEqual(len(set(counts)), 1)

    def test_replay_and_comparison_figures(self):
        map_dict = generate_map("balanced_campus", 40, 42)
        start, goal = map_dict["meta"]["start"], map_dict["meta"]["goal"]
        results = {label: plan_route(map_dict, start, goal, label) for label in MODES}
        traces = {}
        for label in MODES:
            from navigation.trace import trace_search
            traces[label] = trace_search(map_dict, start, goal, label)
        figures = compare_figures(map_dict, results, traces)
        self.assertEqual(set(figures), set(MODES))
        sizes = {len(figure.data) for figure in figures.values()}
        self.assertEqual(len(sizes), 1)
        replay = map_figure(
            map_dict, route=results["Get Directions"], trace=traces["Get Directions"],
            replay_step=len(traces["Get Directions"].expanded),
        )
        self.assertEqual(len(replay.data), len(next(iter(figures.values())).data))
        chosen_route = next(trace for trace in replay.data if trace.name == "Chosen route")
        static_explored = next(
            trace for trace in figures["Get Directions"].data
            if trace.name == "Explored locations"
        )
        replay_explored = next(trace for trace in replay.data if trace.name == "Expanded so far")
        replay_waiting = next(trace for trace in replay.data if trace.name == "Waiting locations")
        replay_current = next(trace for trace in replay.data if trace.name == "Current location")
        self.assertIsNot(chosen_route.visible, False)
        self.assertEqual(
            len(replay_explored.x), len(static_explored.x),
        )
        self.assertEqual(
            len(replay_waiting.x),
            len(traces["Get Directions"].waiting_after[-1]),
        )
        self.assertEqual(len(replay_current.x), 1)

    def test_color_contrast(self):
        for color in GRAPHIC_COLORS:
            self.assertGreaterEqual(contrast_ratio(color, MAP_BACKGROUND), 3.0)
        for color in TEXT_COLORS:
            self.assertGreaterEqual(contrast_ratio(color, MAP_BACKGROUND), 4.5)

    def test_poor_weather_fades_only_outdoor_edges(self):
        map_dict = generate_map("balanced_campus", 40, 42)
        figure = map_figure(map_dict, conditions=Conditions(indoor_only=True))
        edge_traces = {
            (trace.legendgroup, trace.meta["environment"]): trace
            for trace in figure.data[:8]
        }
        self.assertEqual(edge_traces[("flat", "indoor")].opacity, 0.72)
        self.assertEqual(edge_traces[("flat", "outdoor")].opacity, 0.16)
        self.assertEqual(edge_traces[("flat", "outdoor")].line.dash, "dot")

    def test_400_node_figure_under_two_seconds(self):
        map_dict = generate_map("balanced_campus", 400, 42)
        started = time.perf_counter()
        figure = map_figure(map_dict)
        figure.to_json()
        self.assertLess(time.perf_counter() - started, 2.0)


if __name__ == "__main__":
    unittest.main()