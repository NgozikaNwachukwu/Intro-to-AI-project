"""Sequential, resumable execution of configured experiment cases."""

import gc
from functools import lru_cache
import traceback
from datetime import datetime, timezone

from graphs.map_rounds import generate_round_map
from experiments.adapters import ALGORITHMS
from experiments.results_io import (
    append_raw_row,
    build_case_id,
    build_run_id,
    read_raw_rows,
)


@lru_cache(maxsize=256)
def cached_map(preset, size, seed, round_index=1):
    return generate_round_map(preset, size, round_index, seed)


def _now_utc():
    return datetime.now(timezone.utc).isoformat()


def _run_one(adapter, map_dict, start, goal, avoid_stairs, indoor_only):
    gc.collect()
    return adapter(
        map_dict,
        start,
        goal,
        avoid_stairs=avoid_stairs,
        indoor_only=indoor_only,
    )


def run_case(
    map_dict,
    algorithms=None,
    repeats=15,
    warmup=1,
    *,
    experiment=1,
    seed=None,
    avoid_stairs=False,
    indoor_only=False,
    repeat_numbers_by_algorithm=None,
    on_row=None,
):
    algorithms = ALGORITHMS if algorithms is None else algorithms
    algorithm_names = tuple(algorithms)
    if repeats < 1 or warmup < 0:
        raise ValueError("repeats must be positive and warmup cannot be negative")
    if not algorithm_names:
        return []

    meta = map_dict["meta"]
    stats = meta["stats"]
    start, goal = meta["start"], meta["goal"]
    seed = meta["base_seed"] if seed is None else seed
    round_index = meta.get("round", 1)
    pending = repeat_numbers_by_algorithm or {
        name: tuple(range(1, repeats + 1)) for name in algorithm_names
    }
    pending = {
        name: tuple(sorted(set(pending.get(name, ()))))
        for name in algorithm_names
    }

    for name in algorithm_names:
        if pending[name]:
            for _ in range(warmup):
                _run_one(
                    algorithms[name], map_dict, start, goal,
                    avoid_stairs, indoor_only,
                )

    returned_rows = []
    all_repeats = sorted({repeat for repeats_for_algorithm in pending.values() for repeat in repeats_for_algorithm})
    for repeat in all_repeats:
        for name in algorithm_names:
            if repeat not in pending[name]:
                continue
            result = _run_one(
                algorithms[name], map_dict, start, goal,
                avoid_stairs, indoor_only,
            )
            case_id = build_case_id(
                experiment, name, meta["preset"], meta["n"], seed, round_index,
            )
            row = {
                "run_id": build_run_id(case_id, repeat),
                "experiment": experiment,
                "round": round_index,
                "algorithm": name,
                "preset": meta["preset"],
                "preset_id": meta["preset_id"],
                "map_size_n": meta["n"],
                "seed": seed,
                "layout_seed": meta.get("layout_seed", ""),
                "start_goal_distance_m": meta.get("start_goal_distance_m", ""),
                "repeat": repeat,
                "start": start,
                "goal": goal,
                "nodes_explored": result["nodes_explored"],
                "execution_time_s": result["execution_time"],
                "max_memory_bytes": result["max_memory"],
                "max_frontier_size": result["max_frontier_size"],
                "solution_found": result["solution_found"],
                "solution_cost": result["solution_cost"] if result["solution_found"] else "",
                "path_nodes": len(result["path"]) if result["solution_found"] else 0,
                "avoid_stairs": avoid_stairs,
                "indoor_only": indoor_only,
                "n_edges": stats["n_edges"],
                "avg_degree": stats["avg_degree"],
                "mean_ratio": stats["mean_ratio"],
                "cv": stats["cv"],
                "stairs_pct": stats["type_pct"].get("stairs", 0),
                "ramps_pct": stats["type_pct"].get("ramp", 0),
                "elevator_pct": stats["type_pct"].get("elevator", 0),
                "flat_pct": stats["type_pct"].get("flat", 0),
                "indoor_pct": stats["indoor_pct"],
                "timestamp_utc": _now_utc(),
            }
            if on_row is not None:
                on_row(row)
            returned_rows.append(row)
    return returned_rows


def _existing_runs(raw_path):
    existing = {}
    for row in read_raw_rows(raw_path):
        existing.setdefault(row["run_id"], row)
    return existing


def _log_error(path, case_id, error):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as output:
        output.write(f"[{_now_utc()}] {case_id}\n")
        output.write(error)
        if not error.endswith("\n"):
            output.write("\n")
        output.flush()


def run_experiment(config, out_dir, force=False):
    from pathlib import Path

    out_dir = Path(out_dir)
    raw_path = out_dir / "raw_runs.csv"
    errors = []
    existing = _existing_runs(raw_path)

    for preset in config.presets:
        for size in config.sizes:
            for seed in config.seeds:
                map_dict = cached_map(preset, size, seed, config.round_index)
                missing = {}
                for algorithm in config.algorithms:
                    case_id = build_case_id(
                        config.experiment, algorithm, preset, size, seed, config.round_index,
                    )
                    missing[algorithm] = tuple(
                        repeat for repeat in range(1, config.repeats + 1)
                        if build_run_id(case_id, repeat) not in existing
                    )
                active = {name: ALGORITHMS[name] for name in config.algorithms if missing[name]}
                if not active:
                    continue

                def persist(row):
                    append_raw_row(raw_path, row)
                    existing[row["run_id"]] = row

                case_label = f"E{config.experiment}-{preset}-n{size}-s{seed}"
                try:
                    run_case(
                        map_dict,
                        active,
                        repeats=config.repeats,
                        warmup=config.warmup,
                        experiment=config.experiment,
                        seed=seed,
                        avoid_stairs=config.avoid_stairs,
                        indoor_only=config.indoor_only,
                        repeat_numbers_by_algorithm=missing,
                        on_row=persist,
                    )
                except Exception:
                    error = traceback.format_exc()
                    errors.append({"case_id": case_label, "traceback": error})
                    _log_error(out_dir / "errors.log", case_label, error)
    return {"errors": errors}