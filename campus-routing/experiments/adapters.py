"""Uniform adapters for the three campus search algorithms."""

from algorithms.astar import astar
from algorithms.greedy import greedy_best_first
from algorithms.ucs import ucs


SHARED_METRICS = (
    "path",
    "solution_cost",
    "solution_found",
    "nodes_explored",
    "max_frontier_size",
    "execution_time",
    "max_memory",
)


def _shared(result):
    missing = set(SHARED_METRICS) - result.keys()
    if missing:
        raise ValueError(f"algorithm result is missing metrics: {sorted(missing)}")
    return {key: result[key] for key in SHARED_METRICS}


def run_ucs(map_dict, start, goal, **filters):
    return _shared(ucs(map_dict["graph"], start, goal, **filters))


def run_greedy(map_dict, start, goal, **filters):
    return _shared(
        greedy_best_first(
            map_dict["graph"], start, goal, map_dict["coordinates"], **filters
        )
    )


def run_astar(map_dict, start, goal, **filters):
    return _shared(
        astar(map_dict["graph"], start, goal, map_dict["coordinates"], **filters)
    )


ALGORITHMS = {
    "ucs": run_ucs,
    "greedy": run_greedy,
    "astar": run_astar,
}