"""Algorithm comparison and accessibility-detour analysis."""

from navigation.conditions import Conditions, edge_allowed
from navigation.models import Detour
from navigation.modes import MODES
from navigation.routing import plan_route
from navigation.verify import verify_route


def compare_modes(map_dict, start, goal, conditions=None):
    conditions = conditions or Conditions()
    return {
        label: plan_route(map_dict, start, goal, label, conditions)
        for label in MODES
    }


def accessibility_detour(map_dict, start, goal, conditions=None):
    conditions = conditions or Conditions()
    unrestricted_conditions = Conditions()
    unrestricted = plan_route(
        map_dict, start, goal, "Verified Accessible", unrestricted_conditions,
    )
    restricted = plan_route(
        map_dict, start, goal, "Verified Accessible", conditions,
    )
    if not unrestricted.found or not restricted.found:
        return Detour(
            unrestricted=unrestricted,
            restricted=restricted,
            extra_cost=None,
            extra_walking_distance_m=None,
            percent_more=None,
            message="A route is unavailable under one or both sets of conditions.",
        )

    baseline_meets_needs = verify_route(
        map_dict, unrestricted.path, conditions,
    ).passed
    if baseline_meets_needs:
        return Detour(
            unrestricted=unrestricted,
            restricted=restricted,
            extra_cost=0.0,
            extra_walking_distance_m=0.0,
            percent_more=0.0,
            no_detour_needed=True,
            message="No detour needed; the unrestricted cheapest route already meets your needs.",
        )

    avoided = [
        edge_step for edge_step in unrestricted.steps
        if not edge_allowed({
            "type": edge_step.edge_type,
            "environment": edge_step.environment,
        }, conditions)
    ]
    extra_cost = max(0.0, restricted.cost - unrestricted.cost)
    extra_walking = max(
        0.0, restricted.walking_distance_m - unrestricted.walking_distance_m,
    )
    percentage = 100 * extra_cost / unrestricted.cost if unrestricted.cost else 0.0
    return Detour(
        unrestricted=unrestricted,
        restricted=restricted,
        extra_cost=extra_cost,
        extra_walking_distance_m=extra_walking,
        percent_more=percentage,
        avoided=avoided,
        message=(
            f"Your needs add {extra_cost:.1f} m of cost "
            f"({percentage:.1f}%) and {extra_walking:.1f} m of walking."
        ),
    )