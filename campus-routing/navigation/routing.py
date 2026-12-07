"""Run the selected search algorithm and build a verified route result."""

import math

from algorithms.astar import astar
from algorithms.greedy import greedy_best_first
from algorithms.ucs import ucs
from graphs.map_presets import UNIT_M
from navigation.conditions import Conditions
from navigation.models import EdgeStep, RouteResult
from navigation.modes import get_mode
from navigation.verify import _allowed_edge, verify_route


def _call_algorithm(map_dict, start, goal, mode, conditions):
    mode = get_mode(mode)
    if mode.algorithm == "ucs":
        return ucs(
            map_dict["graph"], start, goal,
            avoid_stairs=conditions.avoid_stairs,
            indoor_only=conditions.indoor_only,
        )
    algorithm = greedy_best_first if mode.algorithm == "greedy" else astar
    return algorithm(
        map_dict["graph"], start, goal, map_dict["coordinates"],
        avoid_stairs=conditions.avoid_stairs,
        indoor_only=conditions.indoor_only,
    )


def plan_route(map_dict, start, goal, mode="Get Directions", conditions=None):
    conditions = conditions or Conditions()
    mode = get_mode(mode)
    result = _call_algorithm(map_dict, start, goal, mode, conditions)
    path = result["path"]
    found = result["solution_found"]
    steps = []
    walking_distance = 0.0
    if found:
        for source, target in zip(path, path[1:]):
            edge = _allowed_edge(map_dict["graph"], source, target, conditions)
            if edge is None:
                continue
            x1, y1 = map_dict["coordinates"][source]
            x2, y2 = map_dict["coordinates"][target]
            length_m = math.hypot(x2 - x1, y2 - y1) * UNIT_M
            walking_distance += length_m
            steps.append(EdgeStep(
                source=source,
                target=target,
                edge_type=edge.get("type", "flat"),
                environment=edge.get("environment", "outdoor"),
                cost=edge["cost"],
                length_m=length_m,
            ))
    check = verify_route(
        map_dict, path, conditions,
        expected_cost=result["solution_cost"] if found else None,
    )
    return RouteResult(
        mode=mode.label,
        algorithm=mode.algorithm,
        conditions=conditions,
        start=start,
        goal=goal,
        found=found,
        path=path,
        steps=steps,
        cost=result["solution_cost"],
        walking_distance_m=walking_distance if found else None,
        nodes_explored=result["nodes_explored"],
        max_queue_size=result["max_frontier_size"],
        time_ms=result["execution_time"] * 1000,
        memory_kib=result["max_memory"] / 1024,
        check=check,
    )