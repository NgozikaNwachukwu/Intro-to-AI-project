"""Greedy Best-First Search analysis of experiment results (read-only).

Reads raw_runs.csv produced by `python -m experiments run` and compares
Greedy with UCS and A* on matched cases (same experiment, round, preset,
size, seed and accessibility filters). Never writes to the results folder.

Usage, from campus-routing/:
    python -m experiments.greedy_analysis --results results --out results_local/greedy_analysis

Only analyse one machine's results per call: timings and memory from
different computers are not comparable. The run manifest's OS and Python
version are printed so the source is clear.
"""

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean, median

from experiments.results_io import read_raw_rows

ALGORITHMS = ("ucs", "greedy", "astar")
CASE_KEYS = ("experiment", "round", "preset", "map_size_n", "seed",
             "avoid_stairs", "indoor_only")
# Must be identical across the three algorithms within one case
INSTANCE_KEYS = ("start", "goal", "layout_seed", "n_edges",
                 "avoid_stairs", "indoor_only")


def _bool(value):
    return str(value).strip().lower() == "true"


def _cost(value):
    return float(value) if value not in ("", None) else None


def summarise_cases(rows):
    """One record per (case, algorithm), using medians for timing/memory."""
    grouped = defaultdict(list)
    for row in rows:
        key = tuple(row[k] for k in CASE_KEYS)
        grouped[(key, row["algorithm"])].append(row)

    cases = defaultdict(dict)
    for (key, algorithm), runs in grouped.items():
        cases[key][algorithm] = {
            "repeats": len(runs),
            "instance": {tuple(r[k] for k in INSTANCE_KEYS) for r in runs},
            "nodes": median(int(r["nodes_explored"]) for r in runs),
            "frontier": median(int(r["max_frontier_size"]) for r in runs),
            "time_ms": median(float(r["execution_time_s"]) for r in runs) * 1000,
            "memory_kb": median(int(r["max_memory_bytes"]) for r in runs) / 1024,
            "found": _bool(runs[0]["solution_found"]),
            "cost": _cost(runs[0]["solution_cost"]),
        }
    return cases


def fairness_problems(cases):
    problems = []
    for key, by_algorithm in cases.items():
        missing = [a for a in ALGORITHMS if a not in by_algorithm]
        if missing:
            problems.append(f"{key}: missing {missing}")
            continue
        instances = set().union(*(by_algorithm[a]["instance"] for a in ALGORITHMS))
        if len(instances) != 1:
            problems.append(f"{key}: algorithms ran on different instances {instances}")
        if len({by_algorithm[a]["repeats"] for a in ALGORITHMS}) != 1:
            problems.append(f"{key}: unequal repeat counts")
    return problems


def compare(cases):
    """Per-case Greedy vs UCS/A* comparison records."""
    records = []
    for key, by_algorithm in sorted(cases.items(), key=lambda kv: (
            int(kv[0][0]), int(kv[0][1]), kv[0][2], int(kv[0][3]))):
        if any(a not in by_algorithm for a in ALGORITHMS):
            continue
        g, u, a = (by_algorithm[x] for x in ("greedy", "ucs", "astar"))
        record = dict(zip(CASE_KEYS, key))
        for name, result in (("ucs", u), ("greedy", g), ("astar", a)):
            for metric in ("nodes", "frontier", "time_ms", "memory_kb", "cost"):
                record[f"{name}_{metric}"] = result[metric]
        record["all_found"] = g["found"] and u["found"] and a["found"]
        gap = None
        if record["all_found"] and u["cost"]:
            gap = (g["cost"] - u["cost"]) / u["cost"] * 100
        record["greedy_cost_gap_pct"] = gap
        record["greedy_non_optimal"] = gap is not None and gap > 1e-9
        records.append(record)
    return records


def _ratio(num, den):
    return num / den if den else None


def _fmt(value, digits=2):
    if value is None:
        return "n/a"
    if isinstance(value, float):
        return f"{value:.{digits}f}"
    return str(value)


def group_table(records, group_key, label):
    """Markdown table aggregating per-case medians over a grouping key."""
    groups = defaultdict(list)
    for record in records:
        groups[record[group_key]].append(record)
    order = sorted(groups, key=lambda k: int(k) if str(k).isdigit() else str(k))

    lines = [
        f"| {label} | cases | nodes U / A* / G | time ms U / A* / G | "
        f"peak KB U / A* / G | frontier U / A* / G | G fewer nodes than U, A* | "
        f"G faster than U, A* | non-optimal | mean gap % | max gap % |",
        "|" + "---|" * 11,
    ]
    for key in order:
        rows = groups[key]
        def med(metric):
            return " / ".join(_fmt(median(r[f"{a}_{metric}"] for r in rows), 1 if metric != "time_ms" else 3)
                              for a in ("ucs", "astar", "greedy"))
        def wins(metric, other):
            return sum(r[f"greedy_{metric}"] < r[f"{other}_{metric}"] for r in rows)
        gaps = [r["greedy_cost_gap_pct"] for r in rows if r["greedy_cost_gap_pct"] is not None]
        n = len(rows)
        lines.append(
            f"| {key} | {n} | {med('nodes')} | {med('time_ms')} | {med('memory_kb')} | "
            f"{med('frontier')} | {wins('nodes', 'ucs')}/{n}, {wins('nodes', 'astar')}/{n} | "
            f"{wins('time_ms', 'ucs')}/{n}, {wins('time_ms', 'astar')}/{n} | "
            f"{sum(r['greedy_non_optimal'] for r in rows)}/{len(gaps)} | "
            f"{_fmt(mean(gaps) if gaps else None)} | {_fmt(max(gaps) if gaps else None)} |"
        )
    return "\n".join(lines)


def overall(records):
    matched = [r for r in records if r["greedy_cost_gap_pct"] is not None]
    gaps = [r["greedy_cost_gap_pct"] for r in matched]
    non_optimal = [g for g in gaps if g > 1e-9]
    n = len(records)
    def share(metric, other):
        return sum(r[f"greedy_{metric}"] < r[f"{other}_{metric}"] for r in records)
    def med_ratio(metric, other):
        ratios = [_ratio(r[f"greedy_{metric}"], r[f"{other}_{metric}"]) for r in records]
        ratios = [x for x in ratios if x is not None]
        return median(ratios) if ratios else None
    return {
        "cases": n,
        "matched_successful_cases": len(matched),
        "cases_without_solution": sum(not r["all_found"] for r in records),
        "greedy_non_optimal_cases": len(non_optimal),
        "greedy_non_optimal_pct": _ratio(len(non_optimal), len(matched)) * 100 if matched else None,
        "mean_gap_pct_all_matched": mean(gaps) if gaps else None,
        "median_gap_pct_all_matched": median(gaps) if gaps else None,
        "mean_gap_pct_non_optimal_only": mean(non_optimal) if non_optimal else None,
        "max_gap_pct": max(gaps) if gaps else None,
        **{f"greedy_fewer_{m}_than_{o}": share(m, o)
           for m in ("nodes", "time_ms", "memory_kb", "frontier") for o in ("ucs", "astar")},
        **{f"median_ratio_{m}_greedy_over_{o}": med_ratio(m, o)
           for m in ("nodes", "time_ms", "memory_kb", "frontier") for o in ("ucs", "astar")},
    }


def build_report(results_dir, records, problems, manifest):
    lines = [f"# Greedy Best-First Search analysis: `{results_dir}`", ""]
    if manifest:
        lines += [
            f"- Machine: {manifest.get('os')}, Python {str(manifest.get('python_version', '')).split()[0]}, "
            f"{manifest.get('cpu_count')} CPUs",
            f"- Commit: {manifest.get('git_commit')}",
            f"- Configs: " + "; ".join(
                f"E{c['experiment']} round {c['round_index']} ({c['repeats']} repeats, "
                f"avoid_stairs={c['avoid_stairs']}, indoor_only={c['indoor_only']})"
                for c in manifest.get("configs", [])),
            "",
        ]
    lines += [
        "Timing and memory are medians over repeats within each case, then medians over cases "
        "in each row. Node counts, frontier and cost are deterministic per case. "
        "U = UCS, G = Greedy. Gap % = (Greedy cost − UCS cost) / UCS cost × 100, "
        "on cases where all three found a route and the UCS cost is nonzero.",
        "",
        f"Fairness check (same start, goal, layout, edges, filters and repeat count for all three "
        f"algorithms in every case): {'PASSED' if not problems else 'FAILED'}",
        "",
    ]
    for problem in problems[:20]:
        lines.append(f"- {problem}")

    totals = overall(records)
    lines += ["## Overall", "", "| metric | value |", "|---|---|"]
    lines += [f"| {k} | {_fmt(v)} |" for k, v in totals.items()]

    by_filter = defaultdict(list)
    for record in records:
        by_filter[(record["avoid_stairs"], record["indoor_only"])].append(record)
    for (stairs, indoor), subset in sorted(by_filter.items()):
        suffix = f" (avoid_stairs={stairs}, indoor_only={indoor})"
        for experiment, title, key, label in (
            ("1", "Experiment 1: graph size (balanced_campus)", "map_size_n", "n"),
            ("2", "Experiment 2: presets", "preset", "preset"),
            ("2", "Experiment 2: by size, all presets", "map_size_n", "n"),
        ):
            rows = [r for r in subset if r["experiment"] == experiment]
            if rows:
                lines += ["", f"## {title}{suffix}", "", group_table(rows, key, label)]
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--results", default="results", help="folder containing raw_runs.csv (read only)")
    parser.add_argument("--out", default="results_local/greedy_analysis")
    args = parser.parse_args(argv)

    results_dir = Path(args.results)
    out_dir = Path(args.out)
    if out_dir.resolve() == results_dir.resolve():
        parser.error("--out must differ from --results so shared results are never overwritten")

    rows = read_raw_rows(results_dir / "raw_runs.csv")
    if not rows:
        parser.error(f"no rows in {results_dir / 'raw_runs.csv'}")
    manifest_path = results_dir / "run_manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else None

    cases = summarise_cases(rows)
    problems = fairness_problems(cases)
    records = compare(cases)

    out_dir.mkdir(parents=True, exist_ok=True)
    with (out_dir / "greedy_case_comparison.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    report = build_report(results_dir, records, problems, manifest)
    (out_dir / "greedy_report.md").write_text(report, encoding="utf-8")
    print(report)
    print(f"Wrote {out_dir / 'greedy_report.md'} and {out_dir / 'greedy_case_comparison.csv'}")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
