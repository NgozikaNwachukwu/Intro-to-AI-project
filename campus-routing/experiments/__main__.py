"""Command-line interface for campus routing experiments."""

import argparse
from dataclasses import asdict
from datetime import datetime, timezone
import os
from pathlib import Path
import platform
import subprocess
import sys

from graphs.map_presets import PRESETS
from experiments.checks import check_rows
from experiments.config import build_configs
from experiments.results_io import (
    build_case_id,
    export_results,
    read_raw_rows,
    remove_cases,
    write_manifest,
)
from experiments.runner import run_experiment


ALGORITHM_NAMES = ("ucs", "greedy", "astar")


def _utc_now():
    return datetime.now(timezone.utc).isoformat()


def _git_commit():
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=Path(__file__).resolve().parents[1],
            capture_output=True,
            text=True,
            check=True,
        )
        return result.stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def _expected_cases(configs):
    expected = set()
    for config in configs:
        for algorithm in config.algorithms:
            for preset in config.presets:
                for size in config.sizes:
                    for seed in config.seeds:
                        expected.add(build_case_id(
                            config.experiment, algorithm, preset, size, seed, config.round_index,
                        ))
    return expected


def _status(out_dir, round_count=1):
    rows = read_raw_rows(Path(out_dir) / "raw_runs.csv")
    present = {
        build_case_id(
            int(row["experiment"]), row["algorithm"], row["preset"],
            int(row["map_size_n"]), int(row["seed"]), int(row.get("round", 1)),
        )
        for row in rows
    }
    configs = build_configs(experiment="all", rounds=round_count)
    print(f"Raw runs: {len(rows)}")
    for config in configs:
        for algorithm in config.algorithms:
            expected = {
                build_case_id(config.experiment, algorithm, preset, size, seed, config.round_index)
                for preset in config.presets
                for size in config.sizes
                for seed in config.seeds
            }
            found = expected & present
            missing = sorted(expected - found)
            print(
                f"Experiment {config.experiment} {algorithm}: "
                f"{len(found)}/{len(expected)} cases complete; {len(missing)} missing"
            )
            for case_id in missing:
                print(f"  {case_id}")
    return 0


def _run(args):
    out_dir = Path(args.out)
    selected_round = getattr(args, "round", None)
    if getattr(args, "next_round", False):
        existing_rows = read_raw_rows(out_dir / "raw_runs.csv")
        highest = max((int(row.get("round", 1)) for row in existing_rows), default=0)
        selected_round = highest + 1
    configs = build_configs(
        experiment=args.experiment,
        sizes=args.sizes,
        seeds=args.seeds,
        presets=args.presets,
        repeats=args.repeats,
        quick=args.quick,
        rounds=getattr(args, "rounds", None),
        round_index=selected_round,
    )
    if args.force:
        remove_cases(out_dir / "raw_runs.csv", _expected_cases(configs))

    started = _utc_now()
    errors = []
    for config in configs:
        print(
            f"Experiment {config.experiment}: presets={','.join(config.presets)}, "
            f"sizes={','.join(map(str, config.sizes))}, seeds={','.join(map(str, config.seeds))}, "
            f"repeats={config.repeats}",
            flush=True,
        )
        result = run_experiment(config, out_dir)
        errors.extend(result["errors"])

    summary = export_results(out_dir)
    raw_rows = read_raw_rows(out_dir / "raw_runs.csv")
    checks = check_rows(raw_rows)
    manifest = {
        "schema_version": 2,
        "started_at_utc": started,
        "ended_at_utc": _utc_now(),
        "git_commit": _git_commit(),
        "python_version": sys.version,
        "os": platform.platform(),
        "cpu_count": os.cpu_count(),
        "configs": [asdict(config) for config in configs],
        "failed_checks": checks["failed_checks"],
        "warnings": checks["warnings"],
        "errors": errors,
        "raw_run_count": len(raw_rows),
        "summary_case_count": len(summary),
    }
    write_manifest(out_dir / "run_manifest.json", manifest)
    print(f"Exported {len(raw_rows)} raw runs into {len(summary)} summary cases.")
    print(f"Failed checks: {len(checks['failed_checks'])}; errors: {len(errors)}")
    for warning in checks["warnings"]:
        print(f"WARNING: {warning}")
    for failure in checks["failed_checks"]:
        print(f"FAILED: {failure}")
    if errors:
        return 1
    if checks["failed_checks"]:
        return 2
    return 0


def build_parser():
    parser = argparse.ArgumentParser(description="Run campus routing algorithm experiments.")
    commands = parser.add_subparsers(dest="command", required=True)

    run_parser = commands.add_parser("run", help="run or resume experiments")
    run_parser.add_argument("--experiment", choices=("1", "2", "all"), default="1")
    run_parser.add_argument("--sizes", nargs="+", type=int)
    run_parser.add_argument("--seeds", nargs="+", type=int)
    run_parser.add_argument("--presets", nargs="+", choices=tuple(PRESETS))
    run_parser.add_argument("--repeats", type=int)
    run_parser.add_argument("--out", default="results")
    run_parser.add_argument("--force", action="store_true")
    run_parser.add_argument("--quick", action="store_true")
    run_parser.add_argument("--rounds", type=int, default=3)
    run_parser.add_argument("--round", dest="round", type=int)
    run_parser.add_argument("--next-round", action="store_true")
    run_parser.set_defaults(handler=_run)

    export_parser = commands.add_parser("export", help="rebuild summary and rubric tables from raw data")
    export_parser.add_argument("--out", default="results")
    export_parser.set_defaults(handler=lambda args: _export(args.out))

    status_parser = commands.add_parser("status", help="report completed and missing default cases")
    status_parser.add_argument("--out", default="results")
    status_parser.add_argument("--rounds", type=int, default=3)
    status_parser.set_defaults(handler=lambda args: _status(args.out, getattr(args, "rounds", 1)))
    return parser


def _export(out_dir):
    summary = export_results(out_dir)
    print(f"Exported {len(summary)} cases from {Path(out_dir) / 'raw_runs.csv'}")
    return 0


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.handler(args)
    except (ValueError, OSError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    raise SystemExit(main())