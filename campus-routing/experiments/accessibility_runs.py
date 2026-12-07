"""Preliminary accessibility-filter runs through the shared experiment engine.

The official experiments run without accessibility filters, and the
`experiments run` CLI has no flag for them. This module reuses the same
configs, runner, export and checks with avoid_stairs / indoor_only set,
writing to a separate folder so official results are never touched.

Usage, from campus-routing/:
    python -m experiments.accessibility_runs run --mode stairs_free
    python -m experiments.accessibility_runs run --mode unconstrained
    python -m experiments.accessibility_runs run --mode indoor_only
    python -m experiments.accessibility_runs diagnose

Each mode gets its own folder (results_local/prelim_<mode>) because case IDs
do not include the filters. Results are PRELIMINARY: one round, one machine.
`diagnose` explains why indoor-only cases have no route on generated maps.
"""

import argparse
from dataclasses import asdict, replace
from datetime import datetime, timezone
import os
from pathlib import Path
import platform
import sys

from experiments.checks import check_rows
from experiments.config import EXPERIMENT_1, EXPERIMENT_2
from experiments.results_io import export_results, read_raw_rows, write_manifest
from experiments.runner import run_experiment

MODES = {
    "unconstrained": (False, False),
    "stairs_free": (True, False),
    "indoor_only": (False, True),
    "combined": (True, True),
}


def run(mode, out_dir, round_index=1, repeats=15):
    from experiments.__main__ import _git_commit

    out_dir = Path(out_dir)
    if out_dir.resolve() == Path("results").resolve():
        raise ValueError("refusing to write preliminary runs into the official results folder")
    avoid_stairs, indoor_only = MODES[mode]
    configs = [
        replace(config, repeats=repeats, round_index=round_index,
                avoid_stairs=avoid_stairs, indoor_only=indoor_only)
        for config in (EXPERIMENT_1, EXPERIMENT_2)
    ]
    started = datetime.now(timezone.utc).isoformat()
    errors = []
    for config in configs:
        print(f"Experiment {config.experiment}: mode={mode}, round={round_index}, "
              f"repeats={repeats}, sizes={config.sizes}", flush=True)
        errors += run_experiment(config, out_dir)["errors"]
    export_results(out_dir)
    rows = read_raw_rows(out_dir / "raw_runs.csv")
    checks = check_rows(rows)
    write_manifest(out_dir / "run_manifest.json", {
        "note": "PRELIMINARY local accessibility run, not official results",
        "mode": mode,
        "started_at_utc": started,
        "ended_at_utc": datetime.now(timezone.utc).isoformat(),
        "git_commit": _git_commit(),
        "python_version": sys.version,
        "os": platform.platform(),
        "cpu_count": os.cpu_count(),
        "configs": [asdict(config) for config in configs],
        "errors": errors,
        "failed_checks": checks["failed_checks"],
        "warnings": checks["warnings"],
        "raw_run_count": len(rows),
    })
    print(f"{mode}: {len(rows)} rows, {len(errors)} errors, "
          f"{len(checks['failed_checks'])} failed checks, {len(checks['warnings'])} warnings")
    return 1 if errors or checks["failed_checks"] else 0


def _components(graph, allowed):
    seen, components = set(), []
    for source in graph:
        if source in seen or not any(allowed(edge) for edge in graph[source]):
            continue
        component, stack = {source}, [source]
        seen.add(source)
        while stack:
            node = stack.pop()
            for edge in graph[node]:
                if allowed(edge) and edge["to"] not in seen:
                    seen.add(edge["to"])
                    component.add(edge["to"])
                    stack.append(edge["to"])
        components.append(component)
    return components


def diagnose(round_index=1, base_seed=42):
    """Report indoor connectivity of the experiment maps and their start/goal."""
    from graphs.map_presets import PRESETS
    from graphs.map_rounds import generate_round_map

    indoor = lambda edge: edge["environment"] == "indoor"
    totals = {"maps": 0, "start_indoor": 0, "goal_indoor": 0, "same_indoor_island": 0}
    print("| preset | n | indoor nodes % | indoor islands | largest island |")
    print("|---|---|---|---|---|")
    for preset in PRESETS:
        for n in EXPERIMENT_1.sizes:
            map_dict = generate_round_map(preset, n, round_index, base_seed)
            meta = map_dict["meta"]
            start, goal = meta["start"], meta["goal"]
            indoor_nodes = set(meta["indoor_nodes"])
            islands = _components(map_dict["graph"], indoor)
            totals["maps"] += 1
            totals["start_indoor"] += start in indoor_nodes
            totals["goal_indoor"] += goal in indoor_nodes
            totals["same_indoor_island"] += any(start in c and goal in c for c in islands)
            print(f"| {preset} | {n} | {meta['stats']['indoor_pct']:.0f} | {len(islands)} | "
                  f"{max(map(len, islands)) if islands else 0} |")
    print()
    print(f"Maps: {totals['maps']}; start indoor: {totals['start_indoor']}; "
          f"goal indoor: {totals['goal_indoor']}; start and goal in the same indoor "
          f"island: {totals['same_indoor_island']}")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    run_parser = commands.add_parser("run", help="run one preliminary accessibility mode")
    run_parser.add_argument("--mode", choices=tuple(MODES), required=True)
    run_parser.add_argument("--out", help="default: results_local/prelim_<mode>")
    run_parser.add_argument("--round", type=int, default=1)
    run_parser.add_argument("--repeats", type=int, default=15)
    diagnose_parser = commands.add_parser("diagnose", help="explain indoor-only reachability")
    diagnose_parser.add_argument("--round", type=int, default=1)
    args = parser.parse_args(argv)

    if args.command == "diagnose":
        return diagnose(args.round)
    try:
        return run(args.mode, args.out or f"results_local/prelim_{args.mode}",
                   args.round, args.repeats)
    except ValueError as error:
        parser.error(str(error))


if __name__ == "__main__":
    raise SystemExit(main())
