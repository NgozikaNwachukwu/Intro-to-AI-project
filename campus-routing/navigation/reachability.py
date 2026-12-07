"""Reachable location lookup under accessibility conditions."""

from collections import deque

from navigation.conditions import Conditions, edge_allowed


def reachable_from(map_dict, start, conditions=None):
    graph = map_dict["graph"]
    if start not in graph:
        raise ValueError(f"Unknown start location: {start!r}")
    conditions = conditions or Conditions()
    reached = {start}
    pending = deque([start])
    while pending:
        current = pending.popleft()
        for edge in graph.get(current, []):
            neighbor = edge.get("to")
            if neighbor in graph and neighbor not in reached and edge_allowed(edge, conditions):
                reached.add(neighbor)
                pending.append(neighbor)
    return reached