"""Independent route verification against map edges and user conditions."""

import math

from navigation.conditions import Conditions, edge_allowed
from navigation.models import AccessibilityCheck


def _allowed_edge(graph, source, target, conditions):
    options = [
        edge for edge in graph.get(source, [])
        if edge.get("to") == target and edge_allowed(edge, conditions)
    ]
    return min(options, key=lambda edge: edge["cost"]) if options else None


def verify_route(map_dict, path, conditions=None, expected_cost=None):
    conditions = conditions or Conditions()
    if not path:
        return AccessibilityCheck(False, ["No route is available to verify."])

    graph = map_dict["graph"]
    violations = []
    recomputed_cost = 0.0
    for source, target in zip(path, path[1:]):
        edge = _allowed_edge(graph, source, target, conditions)
        if edge is None:
            candidates = [item for item in graph.get(source, []) if item.get("to") == target]
            if not candidates:
                violations.append(f"There is no path edge from {source} to {target}.")
            else:
                if conditions.avoid_stairs and all(item.get("type") == "stairs" for item in candidates):
                    violations.append(f"The route uses stairs from {source} to {target}.")
                if conditions.indoor_only and all(
                    item.get("environment", "outdoor") != "indoor" for item in candidates
                ):
                    violations.append(f"The route leaves the building from {source} to {target}.")
            continue
        recomputed_cost += edge["cost"]

    if expected_cost is not None and not math.isclose(
        recomputed_cost, expected_cost, rel_tol=1e-9, abs_tol=1e-9,
    ):
        violations.append(
            f"Route cost mismatch: edges total {recomputed_cost:.6g}, "
            f"algorithm reported {expected_cost:.6g}."
        )
    return AccessibilityCheck(not violations, violations)