"""Map measurements and structural validation."""

import math
import statistics

from graphs.map_presets import PRESETS, UNIT_M


TYPE_NAMES = {
    "flat": "flat",
    "stairs": "stairs",
    "ramps": "ramp",
    "elevators": "elevator",
}


def _undirected_edges(graph):
    seen = set()
    for source, edges in graph.items():
        if not isinstance(edges, list):
            continue
        for edge in edges:
            if not isinstance(edge, dict):
                continue
            target = edge.get("to")
            if target not in graph:
                continue
            pair = tuple(sorted((source, target)))
            if pair not in seen:
                seen.add(pair)
                yield source, target, edge


def _connected(graph):
    if not graph:
        return False
    visited = set()
    pending = [next(iter(graph))]
    while pending:
        node = pending.pop()
        if node in visited:
            continue
        visited.add(node)
        pending.extend(
            edge.get("to") for edge in graph.get(node, [])
            if isinstance(edge, dict)
            and edge.get("to") in graph
            and edge.get("to") not in visited
        )
    return len(visited) == len(graph)


def measure_map(map_dict):
    graph = map_dict["graph"]
    coordinates = map_dict["coordinates"]
    meta = map_dict.get("meta", {})
    nodes = list(graph)
    edges = list(_undirected_edges(graph))
    type_counts = {name: 0 for name in ("flat", "stairs", "ramp", "elevator")}
    ratios = []

    for source, target, edge in edges:
        edge_type = edge.get("type")
        if edge_type in type_counts:
            type_counts[edge_type] += 1
        if source in coordinates and target in coordinates:
            x1, y1 = coordinates[source]
            x2, y2 = coordinates[target]
            distance = math.hypot(x2 - x1, y2 - y1)
            if distance > 0 and isinstance(edge.get("cost"), (int, float)):
                ratios.append(edge["cost"] / (UNIT_M * distance))

    indoor_nodes = meta.get("indoor_nodes")
    if indoor_nodes is None:
        indoor_nodes = {
            node
            for source, target, edge in edges
            if edge.get("environment") == "indoor"
            for node in (source, target)
        }
    indoor_pct = 100 * len(indoor_nodes) / len(nodes) if nodes else 0.0
    ratio_mean = statistics.fmean(ratios) if ratios else 0.0
    ratio_cv = (
        statistics.pstdev(ratios) / ratio_mean
        if len(ratios) > 1 and ratio_mean > 0
        else 0.0
    )
    edge_total = len(edges)

    return {
        "n_nodes": len(nodes),
        "n_edges": edge_total,
        "avg_degree": 2 * edge_total / len(nodes) if nodes else 0.0,
        "type_pct": {
            edge_type: 100 * count / edge_total if edge_total else 0.0
            for edge_type, count in type_counts.items()
        },
        "indoor_pct": indoor_pct,
        "is_connected": _connected(graph),
        "mean_ratio": ratio_mean,
        "cv": ratio_cv,
    }


def validate_map(map_dict):
    problems = []
    if not isinstance(map_dict, dict):
        return ["map must be a dictionary"]
    graph = map_dict.get("graph")
    coordinates = map_dict.get("coordinates")
    location_names = map_dict.get("location_names")
    meta = map_dict.get("meta", {})
    if not isinstance(graph, dict) or not graph:
        return ["graph must be a non-empty adjacency dictionary"]
    if not isinstance(coordinates, dict):
        return ["coordinates must be a dictionary"]
    if not isinstance(location_names, dict):
        return ["location_names must be a dictionary"]

    nodes = set(graph)
    valid_coordinates = set()
    if set(coordinates) != nodes:
        problems.append("coordinates must have exactly one entry per graph node")
    if not nodes.issubset(location_names):
        problems.append("location_names must name every graph node")
    coordinate_values = []
    for node in nodes:
        point = coordinates.get(node)
        if not isinstance(point, (tuple, list)) or len(point) != 2:
            problems.append(f"node {node!r} must have a 2D coordinate")
            continue
        if not all(isinstance(value, (int, float)) and math.isfinite(value) for value in point):
            problems.append(f"node {node!r} has a non-finite coordinate")
            continue
        valid_coordinates.add(node)
        coordinate_values.append(tuple(point))
    if len(set(coordinate_values)) != len(coordinate_values):
        problems.append("node coordinates must be unique")

    directed = {}
    for source, edges in graph.items():
        if not isinstance(edges, list):
            problems.append(f"edges for node {source!r} must be a list")
            continue
        seen_targets = set()
        for edge in edges:
            if not isinstance(edge, dict):
                problems.append(f"an edge from {source!r} must be a dictionary")
                continue
            target = edge.get("to")
            try:
                target_is_node = target in nodes
            except TypeError:
                target_is_node = False
            if not target_is_node:
                problems.append(f"edge from {source!r} targets unknown node {target!r}")
                continue
            if target in seen_targets:
                problems.append(f"duplicate edge from {source!r} to {target!r}")
            seen_targets.add(target)
            directed[(source, target)] = edge
            if edge.get("type") not in {"flat", "stairs", "ramp", "elevator"}:
                problems.append(f"edge {source!r}->{target!r} has an invalid type")
            if edge.get("environment") not in {"indoor", "outdoor"}:
                problems.append(f"edge {source!r}->{target!r} has an invalid environment")
            cost = edge.get("cost")
            if not isinstance(cost, (int, float)) or not math.isfinite(cost) or cost < 0:
                problems.append(f"edge {source!r}->{target!r} has an invalid cost")
                continue
            if source in valid_coordinates and target in valid_coordinates:
                x1, y1 = coordinates[source]
                x2, y2 = coordinates[target]
                distance = math.hypot(x2 - x1, y2 - y1)
                if distance == 0:
                    problems.append(f"edge {source!r}->{target!r} has zero length")
                elif cost + 1e-9 < UNIT_M * distance:
                    problems.append(f"edge {source!r}->{target!r} violates the heuristic cost bound")

    for (source, target), edge in directed.items():
        reverse = directed.get((target, source))
        if reverse is None:
            problems.append(f"edge {source!r}->{target!r} has no reverse edge")
        elif any(reverse.get(key) != edge.get(key) for key in ("type", "cost", "environment")):
            problems.append(f"edge {source!r}->{target!r} differs from its reverse")

    if not _connected(graph):
        problems.append("graph must be connected")
    start, goal = meta.get("start"), meta.get("goal")
    if start not in nodes or goal not in nodes or start == goal:
        problems.append("meta.start and meta.goal must be distinct graph nodes")

    indoor_nodes = meta.get("indoor_nodes")
    if indoor_nodes is not None:
        indoor_nodes = set(indoor_nodes)
        if not indoor_nodes.issubset(nodes):
            problems.append("meta.indoor_nodes contains an unknown node")
        for (source, target), edge in directed.items():
            expected = "indoor" if source in indoor_nodes and target in indoor_nodes else "outdoor"
            if edge.get("environment") != expected:
                problems.append(f"edge {source!r}->{target!r} has the wrong environment")

    spec = meta.get("spec", {})
    if spec:
        if len(nodes) != spec.get("n"):
            problems.append("node count does not match meta.spec.n")
        stats = measure_map(map_dict)
        if stats["n_edges"] != spec.get("n_edges"):
            problems.append("edge count does not match meta.spec.n_edges")
        actual_counts = {name: 0 for name in ("flat", "stairs", "ramp", "elevator")}
        for source, target, edge in _undirected_edges(graph):
            if edge.get("type") in actual_counts:
                actual_counts[edge["type"]] += 1
        expected_counts = {
            TYPE_NAMES[key]: count for key, count in spec.get("edge_counts", {}).items()
            if key in TYPE_NAMES
        }
        if any(actual_counts.get(key) != count for key, count in expected_counts.items()):
            problems.append("edge type counts do not match meta.spec.edge_counts")
        if indoor_nodes is not None and len(indoor_nodes) != spec.get("indoor_nodes"):
            problems.append("indoor node count does not match meta.spec.indoor_nodes")
        preset = PRESETS.get(meta.get("preset"))
        if preset:
            if not (preset.avg_degree[0] - 0.1 <= stats["avg_degree"] <= preset.avg_degree[1] + 0.1):
                problems.append("average degree is outside the preset range")
            degree_cap = math.ceil(preset.avg_degree[1]) + 3
            if any(len(edges) > degree_cap for edges in graph.values()):
                problems.append("node degree exceeds the preset cap")

    return problems