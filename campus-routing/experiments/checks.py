"""Cross-algorithm and repeat-consistency checks for experiment rows."""

from collections import defaultdict
import math

from experiments.results_io import build_case_id


def _value(row, key):
    value = row.get(key)
    if key in {"solution_found", "avoid_stairs", "indoor_only"}:
        return value is True or value == "True"
    if value in (None, ""):
        return None
    if key in {"experiment", "round", "layout_seed", "preset_id", "map_size_n", "seed", "repeat", "nodes_explored", "max_memory_bytes", "max_frontier_size", "path_nodes"}:
        return int(value)
    if key in {"solution_cost", "execution_time_s"}:
        return float(value)
    return value


def check_case(rows, expected_algorithms=("ucs", "greedy", "astar")):
    if not rows:
        return {"failed_checks": ["case has no raw rows"], "warnings": []}

    first = rows[0]
    case_id = build_case_id(
        _value(first, "experiment"), first["algorithm"], first["preset"],
        _value(first, "map_size_n"), _value(first, "seed"), _value(first, "round"),
    ).rsplit("-", 1)[0]
    failures = []
    warnings = []
    by_algorithm = defaultdict(list)
    run_ids = set()
    for row in rows:
        by_algorithm[row["algorithm"]].append(row)
        if row.get("run_id") in run_ids:
            failures.append(f"{case_id}: duplicate run_id {row['run_id']}")
        run_ids.add(row.get("run_id"))
        if _value(row, "round") != _value(first, "round"):
            failures.append(f"{case_id}: round differs within one case")

        if _value(row, "nodes_explored") > _value(row, "map_size_n"):
            failures.append(f"{case_id}: nodes_explored exceeds map size")
        if _value(row, "max_frontier_size") < 1:
            failures.append(f"{case_id}: max_frontier_size is below one")
        if _value(row, "execution_time_s") <= 0:
            failures.append(f"{case_id}: execution_time_s is not positive")

    for algorithm in expected_algorithms:
        if algorithm not in by_algorithm:
            failures.append(f"{case_id}: missing algorithm {algorithm}")

    for algorithm, algorithm_rows in by_algorithm.items():
        for column in ("nodes_explored", "max_frontier_size", "solution_cost", "solution_found"):
            observed = {_value(row, column) for row in algorithm_rows}
            if len(observed) > 1:
                failures.append(f"{case_id}: {algorithm} has inconsistent {column} across repeats")
        memories = [_value(row, "max_memory_bytes") for row in algorithm_rows]
        if memories and max(memories) > 0:
            spread = (max(memories) - min(memories)) / max(memories)
            if spread > 0.05:
                warnings.append(
                    f"{case_id}: {algorithm} max_memory_bytes varies by {spread:.1%} across repeats"
                )

    shared_repeats = set.intersection(*(
        {int(row["repeat"]) for row in by_algorithm[name]}
        for name in expected_algorithms if name in by_algorithm
    )) if all(name in by_algorithm for name in expected_algorithms) else set()
    for repeat in sorted(shared_repeats):
        repeated = {
            name: next(row for row in by_algorithm[name] if int(row["repeat"]) == repeat)
            for name in expected_algorithms
        }
        found = {_value(row, "solution_found") for row in repeated.values()}
        if len(found) > 1:
            failures.append(f"{case_id}: algorithms disagree on solution_found for repeat {repeat}")
        ucs_cost = _value(repeated["ucs"], "solution_cost")
        astar_cost = _value(repeated["astar"], "solution_cost")
        greedy_cost = _value(repeated["greedy"], "solution_cost")
        if ucs_cost is not None and astar_cost is not None and not math.isclose(
            ucs_cost, astar_cost, rel_tol=1e-9, abs_tol=0.0,
        ):
            failures.append(f"{case_id}: A* and UCS costs differ for repeat {repeat}")
        if ucs_cost is not None and greedy_cost is not None and greedy_cost + 1e-9 < ucs_cost:
            failures.append(f"{case_id}: Greedy cost is below UCS for repeat {repeat}")

    return {"failed_checks": failures, "warnings": warnings}


def check_rows(rows, expected_algorithms=("ucs", "greedy", "astar")):
    grouped = defaultdict(list)
    for row in rows:
        map_key = (
            _value(row, "experiment"), _value(row, "round"), row["preset"],
            _value(row, "map_size_n"), _value(row, "seed"),
        )
        grouped[map_key].append(row)
    failures = []
    warnings = []
    for (experiment, round_index, preset, size, seed), group in grouped.items():
        starts = {row.get("start") for row in group}
        goals = {row.get("goal") for row in group}
        if len(starts) != 1:
            failures.append(f"E{experiment}-n{size}-rd{round_index}: start differs across algorithms")
        if len(goals) != 1:
            failures.append(f"E{experiment}-n{size}-rd{round_index}: goal differs across algorithms")
        if experiment == 2:
            layout_seeds = {_value(row, "layout_seed") for row in group}
            if len(layout_seeds) != 1:
                failures.append(f"E2-n{size}-rd{round_index}: layout_seed differs across presets")

    if rows:
        exp2_layout = defaultdict(set)
        exp2_locations = defaultdict(set)
        for row in rows:
            if _value(row, "experiment") == 2:
                key = (_value(row, "round"), _value(row, "map_size_n"))
                exp2_layout[key].add(_value(row, "layout_seed"))
                exp2_locations[(key, "start")].add(row.get("start"))
                exp2_locations[(key, "goal")].add(row.get("goal"))
        for (round_index, size), seeds in exp2_layout.items():
            if len(seeds) != 1:
                failures.append(f"E2-n{size}-rd{round_index}: layout_seed differs across presets")
        for (key, kind), values in exp2_locations.items():
            round_index, size = key
            if len(values) != 1:
                failures.append(f"E2-n{size}-rd{round_index}: {kind} differs across presets")

    results = [check_case(group, expected_algorithms) for group in grouped.values()]
    failures.extend(failure for result in results for failure in result["failed_checks"])
    warnings.extend(warning for result in results for warning in result["warnings"])
    return {"failed_checks": failures, "warnings": warnings}