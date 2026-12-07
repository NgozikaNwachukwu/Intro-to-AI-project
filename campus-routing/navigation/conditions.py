"""Accessibility conditions shared by routing and reachability."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Conditions:
    avoid_stairs: bool = False
    indoor_only: bool = False


def edge_environment(edge):
    return edge.get("environment", "outdoor")


def edge_allowed(edge, conditions):
    conditions = conditions or Conditions()
    if conditions.avoid_stairs and edge.get("type") == "stairs":
        return False
    if conditions.indoor_only and edge_environment(edge) != "indoor":
        return False
    return True