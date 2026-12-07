"""Deterministic campus map generation for UCS and A*."""

import argparse
import heapq
import json
import math
import random

from graphs.map_presets import PRESETS, UNIT_M, WEIGHT_MODEL, make_spec
from graphs.map_stats import measure_map


TYPE_NAMES = {
    "flat": "flat",
    "stairs": "stairs",
    "ramps": "ramp",
    "elevators": "elevator",
}


def _distance(points, first, second):
    x1, y1 = points[first]
    x2, y2 = points[second]
    return math.hypot(x2 - x1, y2 - y1)


def _geometry(n, rng):
    cols = math.ceil(math.sqrt(n))
    cells = rng.sample([(x, y) for y in range(cols) for x in range(cols)], n)
    points = {}
    for index, (column, row) in enumerate(cells):
        points[index] = (
            round(column * 3 + rng.uniform(-1.05, 1.05), 2),
            round(row * 3 + rng.uniform(-1.05, 1.05), 2),
        )
    return points


def _candidate_edges(points, k):
    node_ids = sorted(points)
    pairs = set()
    for node in node_ids:
        nearest = heapq.nsmallest(
            k,
            (other for other in node_ids if other != node),
            key=lambda other: (_distance(points, node, other), other),
        )
        for other in nearest:
            pairs.add((min(node, other), max(node, other)))
    return [
        (first, second, _distance(points, first, second))
        for first, second in sorted(pairs)
    ]


class _UnionFind:
    def __init__(self, size):
        self.parent = list(range(size))
        self.rank = [0] * size

    def find(self, node):
        while node != self.parent[node]:
            self.parent[node] = self.parent[self.parent[node]]
            node = self.parent[node]
        return node

    def union(self, first, second):
        root_first = self.find(first)
        root_second = self.find(second)
        if root_first == root_second:
            return False
        if self.rank[root_first] < self.rank[root_second]:
            root_first, root_second = root_second, root_first
        self.parent[root_second] = root_first
        if self.rank[root_first] == self.rank[root_second]:
            self.rank[root_first] += 1
        return True


def _topology(points, spec, preset, rng):
    n = len(points)
    degree_cap = math.ceil(preset.avg_degree[1]) + 3
    k = min(n - 1, max(8, math.ceil(1.5 * preset.avg_degree[1]) + 2))

    while True:
        candidates = _candidate_edges(points, k)
        tree_order = sorted(
            candidates,
            key=lambda edge: (edge[2] * rng.uniform(1.0, 1.5), edge[0], edge[1]),
        )
        union_find = _UnionFind(n)
        degrees = [0] * n
        selected = []
        for edge in tree_order:
            first, second, _ = edge
            if degrees[first] >= degree_cap or degrees[second] >= degree_cap:
                continue
            if union_find.union(first, second):
                selected.append(edge)
                degrees[first] += 1
                degrees[second] += 1
                if len(selected) == n - 1:
                    break

        if len(selected) != n - 1:
            if k == n - 1:
                raise RuntimeError("could not build a degree-capped spanning tree")
            k = min(n - 1, max(k + 1, k * 2))
            continue

        selected_pairs = {(edge[0], edge[1]) for edge in selected}
        remaining = [edge for edge in candidates if (edge[0], edge[1]) not in selected_pairs]
        extra_order = sorted(
            remaining,
            key=lambda edge: (
                -math.log(max(rng.random(), 1e-15)) * edge[2],
                edge[0],
                edge[1],
            ),
        )
        for edge in extra_order:
            first, second, _ = edge
            if degrees[first] >= degree_cap or degrees[second] >= degree_cap:
                continue
            selected.append(edge)
            selected_pairs.add((first, second))
            degrees[first] += 1
            degrees[second] += 1
            if len(selected) == spec.n_edges:
                return selected

        if k == n - 1:
            raise RuntimeError("candidate graph cannot satisfy the requested edge count")
        k = min(n - 1, max(k + 1, k * 2))


def _indoor_nodes(points, count, rng):
    unassigned = set(points)
    indoor = set()
    while len(indoor) < count:
        seed = rng.choice(sorted(unassigned))
        blob_size = min(rng.randint(4, 12), count - len(indoor))
        nearby = heapq.nsmallest(
            blob_size,
            unassigned,
            key=lambda node: (_distance(points, seed, node), node),
        )
        indoor.update(nearby)
        unassigned.difference_update(nearby)
    return indoor


def _assign_types(edges, edge_counts, indoor_nodes, rng):
    remaining = list(edges)
    assigned = {}
    for preset_type in ("elevators", "stairs", "ramps"):
        count = edge_counts.get(preset_type, 0)
        ranked = sorted(
            remaining,
            key=lambda edge: (
                0 if edge[0] in indoor_nodes and edge[1] in indoor_nodes else 1,
                rng.random(),
            ),
        )
        for edge in ranked[:count]:
            assigned[(edge[0], edge[1])] = TYPE_NAMES[preset_type]
        used = {(edge[0], edge[1]) for edge in ranked[:count]}
        remaining = [edge for edge in remaining if (edge[0], edge[1]) not in used]

    flat_count = edge_counts.get("flat", 0)
    if len(remaining) != flat_count:
        raise RuntimeError("preset edge type counts do not match the edge total")
    for first, second, _ in remaining:
        assigned[(first, second)] = "flat"
    return assigned


def _edge_cost(edge_type, distance, preset, rng):
    model = dict(WEIGHT_MODEL[edge_type])
    override_key = {"ramp": "ramps", "elevator": "elevators"}.get(edge_type, edge_type)
    model.update(preset.weight_overrides.get(override_key, {}))
    base = UNIT_M * distance
    multiplier = rng.uniform(*model["mult"])
    fee = rng.uniform(*model["fee"])
    noise = rng.uniform(-model["noise"], model["noise"])
    cost = max(base, base * multiplier * (1 + noise) + fee)
    return math.ceil(cost * 10) / 10


def generate_map_from_spec(spec, preset=None, layout_seed=None):
    selected_preset = preset if hasattr(preset, "weight_overrides") else PRESETS[spec.preset]
    graph_seed = spec.graph_seed
    geometry_rng = random.Random(
        f"{layout_seed if layout_seed is not None else graph_seed}:geometry"
    )
    topology_rng = random.Random(f"{graph_seed}:topology")
    environment_rng = random.Random(f"{graph_seed}:environment")
    types_rng = random.Random(f"{graph_seed}:types")
    weights_rng = random.Random(f"{graph_seed}:weights")

    points = _geometry(spec.n, geometry_rng)
    edges = _topology(points, spec, selected_preset, topology_rng)
    indoor_nodes = _indoor_nodes(points, spec.indoor_nodes, environment_rng)
    edge_types = _assign_types(edges, spec.edge_counts, indoor_nodes, types_rng)

    node_ids = [f"N{index}" for index in range(spec.n)]
    numeric_to_node = dict(enumerate(node_ids))
    coordinates = {
        numeric_to_node[index]: points[index]
        for index in range(spec.n)
    }
    graph = {node: [] for node in node_ids}
    for first, second, distance in edges:
        source = numeric_to_node[first]
        target = numeric_to_node[second]
        edge_type = edge_types[(first, second)]
        environment = (
            "indoor" if first in indoor_nodes and second in indoor_nodes else "outdoor"
        )
        cost = _edge_cost(edge_type, distance, selected_preset, weights_rng)
        forward = {"to": target, "cost": cost, "type": edge_type, "environment": environment}
        reverse = {"to": source, "cost": cost, "type": edge_type, "environment": environment}
        graph[source].append(forward)
        graph[target].append(reverse)

    min_x = min(point[0] for point in points.values())
    min_y = min(point[1] for point in points.values())
    max_x = max(point[0] for point in points.values())
    max_y = max(point[1] for point in points.values())
    start_index = min(
        points,
        key=lambda index: ((points[index][0] - min_x) ** 2 + (points[index][1] - min_y) ** 2, index),
    )
    goal_index = min(
        points,
        key=lambda index: ((max_x - points[index][0]) ** 2 + (max_y - points[index][1]) ** 2, index),
    )
    if start_index == goal_index:
        goal_index = max(points, key=lambda index: _distance(points, start_index, index))
    start, goal = numeric_to_node[start_index], numeric_to_node[goal_index]
    location_names = {node: f"Location {index}" for index, node in enumerate(node_ids)}
    location_names[start] = "Main Entrance"
    location_names[goal] = "Gym"
    indoor_node_ids = sorted(numeric_to_node[index] for index in indoor_nodes)

    map_dict = {
        "graph": graph,
        "coordinates": coordinates,
        "location_names": location_names,
        "meta": {
            "schema_version": 1,
            "preset": spec.preset,
            "preset_id": spec.preset_id,
            "n": spec.n,
            "base_seed": spec.base_seed,
            "spec": spec.to_dict(),
            "start": start,
            "goal": goal,
            "indoor_nodes": indoor_node_ids,
        },
    }
    map_dict["meta"]["stats"] = measure_map(map_dict)
    return map_dict


def generate_map(preset, n, base_seed=42):
    spec = make_spec(preset, n, base_seed)
    return generate_map_from_spec(spec)


def generate_suite(sizes, presets=None, base_seed=42):
    if presets is None:
        presets = PRESETS
    sizes = tuple(sizes)
    if not sizes:
        return
    for preset in presets:
        for n in sizes:
            map_dict = generate_map(preset, n, base_seed)
            yield map_dict["meta"]["preset_id"], n, map_dict


def _print_stats(map_dict):
    stats = map_dict["meta"]["stats"]
    print(f"Preset: {map_dict['meta']['preset']} ({map_dict['meta']['preset_id']})")
    print(f"Nodes: {stats['n_nodes']}  Edges: {stats['n_edges']}  Average degree: {stats['avg_degree']:.2f}")
    print(f"Connected: {stats['is_connected']}  Indoor nodes: {stats['indoor_pct']:.1f}%")
    print(f"Types (%): {json.dumps(stats['type_pct'], sort_keys=True)}")
    print(f"Weight ratio mean: {stats['mean_ratio']:.3f}  CV: {stats['cv']:.3f}")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Generate a deterministic campus routing map.")
    parser.add_argument("--preset", choices=PRESETS, default="balanced_campus")
    parser.add_argument("--n", type=int, default=200)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out")
    args = parser.parse_args(argv)
    map_dict = generate_map(args.preset, args.n, args.seed)
    _print_stats(map_dict)
    if args.out:
        from graphs.map_io import save_map
        save_map(map_dict, args.out)
        print(f"Saved: {args.out}")


if __name__ == "__main__":
    main()