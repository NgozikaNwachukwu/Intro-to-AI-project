"""Readable and downloadable directions derived from a route result."""

from navigation.models import DirectionStep


TRAVEL_WORDS = {
    "flat": "Walk",
    "stairs": "Take the stairs",
    "ramp": "Use the ramp",
    "elevator": "Take the elevator",
}


def _name(map_dict, node):
    return map_dict["location_names"].get(node, node)


def build_directions(map_dict, route):
    if not route.found:
        return []
    start_name = _name(map_dict, route.start)
    steps = [DirectionStep(kind="start", text=f"Start at {start_name}.", source=route.start)]
    grouped = []
    for edge in route.steps:
        if (
            grouped and edge.edge_type == "flat" and grouped[-1]["edge_type"] == "flat"
            and edge.environment == grouped[-1]["environment"]
        ):
            grouped[-1]["target"] = edge.target
            grouped[-1]["length_m"] += edge.length_m
            grouped[-1]["cost"] += edge.cost
        else:
            grouped.append({
                "source": edge.source,
                "target": edge.target,
                "edge_type": edge.edge_type,
                "environment": edge.environment,
                "length_m": edge.length_m,
                "cost": edge.cost,
            })

    running_total = 0.0
    for edge in grouped:
        running_total += edge["cost"]
        target_name = _name(map_dict, edge["target"])
        environment = "indoors" if edge["environment"] == "indoor" else "outdoors"
        action = TRAVEL_WORDS.get(edge["edge_type"], "Continue")
        if edge["edge_type"] == "flat":
            text = (
                f"{action} {edge['length_m']:.0f} m {environment} "
                f"to {target_name}."
            )
        else:
            text = (
                f"{action} ({edge['length_m']:.0f} m, {environment}) "
                f"to {target_name}."
            )
        steps.append(DirectionStep(
            kind="travel",
            text=text,
            source=edge["source"],
            target=edge["target"],
            edge_type=edge["edge_type"],
            environment=edge["environment"],
            length_m=edge["length_m"],
            cost=edge["cost"],
            running_total=running_total,
        ))
    steps.append(DirectionStep(kind="arrive", text=f"Arrive at {_name(map_dict, route.goal)}.", target=route.goal, running_total=running_total))
    return steps


def directions_text(steps):
    return "\n".join(step.text for step in steps)