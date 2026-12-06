"""CSV schemas, append-only raw storage, and summary/table exports."""

import csv
import json
import os
from pathlib import Path
import statistics
import tempfile


RAW_COLUMNS = (
    "run_id", "experiment", "algorithm", "preset", "preset_id", "map_size_n",
    "seed", "repeat", "start", "goal", "nodes_explored", "execution_time_s",
    "max_memory_bytes", "max_frontier_size", "solution_found", "solution_cost",
    "path_nodes", "avoid_stairs", "indoor_only", "n_edges", "avg_degree",
    "mean_ratio", "cv", "timestamp_utc",
)

SUMMARY_COLUMNS = (
    "case_id", "experiment", "algorithm", "preset", "preset_id", "map_size_n",
    "seed", "repeats", "start", "goal", "nodes_explored", "execution_time_s",
    "execution_time_min_s", "execution_time_max_s", "max_memory_bytes",
    "max_frontier_size", "solution_found", "solution_cost", "path_nodes",
    "avoid_stairs", "indoor_only", "n_edges", "avg_degree", "mean_ratio", "cv",
    "timestamp_utc",
)

TABLE_COLUMNS = (
    "experiment_table", "map_preset", "preset_id", "map_size_n", "nodes_explored",
    "execution_time_s", "max_memory_bytes", "max_frontier_size", "solution_found",
    "solution_cost", "seed",
)

INTEGER_COLUMNS = {
    "experiment", "preset_id", "map_size_n", "seed", "repeat", "repeats",
    "nodes_explored", "max_memory_bytes", "max_frontier_size", "path_nodes", "n_edges",
}
FLOAT_COLUMNS = {
    "execution_time_s", "execution_time_min_s", "execution_time_max_s", "solution_cost",
    "avg_degree", "mean_ratio", "cv",
}
BOOL_COLUMNS = {"solution_found", "avoid_stairs", "indoor_only"}


def build_case_id(experiment, algorithm, preset, map_size_n, seed):
    return f"E{experiment}-{algorithm}-{preset}-n{map_size_n}-s{seed}"


def build_run_id(case_id, repeat):
    return f"{case_id}-r{repeat:02d}"


def _writer(path, columns, mode):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    exists = path.exists() and path.stat().st_size > 0
    open_mode = "a+" if mode == "a" else mode
    stream = path.open(open_mode, newline="", encoding="utf-8")
    writer = csv.DictWriter(
        stream, fieldnames=columns, extrasaction="ignore", lineterminator="\n",
    )
    if mode == "w" or not exists:
        writer.writeheader()
    elif mode == "a":
        stream.seek(0)
        header = next(csv.reader(stream), [])
        if tuple(header) != tuple(columns):
            stream.close()
            raise ValueError(f"unexpected CSV columns in {path}")
        stream.seek(0, os.SEEK_END)
    return stream, writer


def append_raw_row(path, row):
    stream, writer = _writer(path, RAW_COLUMNS, "a")
    try:
        writer.writerow(row)
        stream.flush()
        os.fsync(stream.fileno())
    finally:
        stream.close()


def read_raw_rows(path):
    path = Path(path)
    if not path.exists():
        return []
    with path.open("r", newline="", encoding="utf-8") as source:
        reader = csv.DictReader(source)
        if tuple(reader.fieldnames or ()) != RAW_COLUMNS:
            raise ValueError(f"unexpected CSV columns in {path}")
        return list(reader)


def _atomic_write(path, columns, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(descriptor, "w", newline="", encoding="utf-8") as output:
            writer = csv.DictWriter(
                output, fieldnames=columns, extrasaction="ignore", lineterminator="\n",
            )
            writer.writeheader()
            writer.writerows(rows)
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary, path)
    except Exception:
        if os.path.exists(temporary):
            os.unlink(temporary)
        raise


def remove_cases(path, case_ids):
    rows = read_raw_rows(path)
    retained = [row for row in rows if build_case_id(
        int(row["experiment"]), row["algorithm"], row["preset"],
        int(row["map_size_n"]), int(row["seed"]),
    ) not in case_ids]
    if len(retained) != len(rows):
        _atomic_write(path, RAW_COLUMNS, retained)


def _parse_value(column, value):
    if value == "" or value is None:
        return None
    if column in INTEGER_COLUMNS:
        return int(value)
    if column in FLOAT_COLUMNS:
        return float(value)
    if column in BOOL_COLUMNS:
        return value == "True"
    return value


def _numeric_median(rows, column):
    values = [_parse_value(column, row.get(column)) for row in rows]
    values = [value for value in values if value is not None]
    if not values:
        return ""
    median = statistics.median(values)
    return int(median) if isinstance(median, float) and median.is_integer() else median


def export_results(out_dir):
    out_dir = Path(out_dir)
    raw_path = out_dir / "raw_runs.csv"
    rows = read_raw_rows(raw_path)
    groups = {}
    for row in rows:
        key = (
            int(row["experiment"]), row["algorithm"], row["preset"],
            int(row["map_size_n"]), int(row["seed"]),
        )
        groups.setdefault(key, []).append(row)

    summary_rows = []
    median_columns = (
        "nodes_explored", "max_memory_bytes", "max_frontier_size", "solution_cost",
        "path_nodes", "n_edges", "avg_degree", "mean_ratio", "cv",
    )
    for key, group in sorted(groups.items()):
        experiment, algorithm, preset, size, seed = key
        first = group[0]
        case_id = build_case_id(experiment, algorithm, preset, size, seed)
        row = {column: first.get(column, "") for column in SUMMARY_COLUMNS}
        row["case_id"] = case_id
        row["repeats"] = len(group)
        row["execution_time_s"] = statistics.median(
            float(item["execution_time_s"]) for item in group
        )
        row["execution_time_min_s"] = min(float(item["execution_time_s"]) for item in group)
        row["execution_time_max_s"] = max(float(item["execution_time_s"]) for item in group)
        for column in median_columns:
            row[column] = _numeric_median(group, column)
        row["timestamp_utc"] = max(item["timestamp_utc"] for item in group)
        summary_rows.append(row)

    _atomic_write(out_dir / "summary.csv", SUMMARY_COLUMNS, summary_rows)
    tables_dir = out_dir / "tables"
    for experiment in (1, 2):
        for algorithm in ("ucs", "greedy", "astar"):
            table_rows = []
            for row in summary_rows:
                if int(row["experiment"]) != experiment or row["algorithm"] != algorithm:
                    continue
                table_rows.append({
                    "experiment_table": experiment,
                    "map_preset": row["preset"],
                    "preset_id": row["preset_id"],
                    "map_size_n": row["map_size_n"],
                    "nodes_explored": row["nodes_explored"],
                    "execution_time_s": row["execution_time_s"],
                    "max_memory_bytes": row["max_memory_bytes"],
                    "max_frontier_size": row["max_frontier_size"],
                    "solution_found": row["solution_found"],
                    "solution_cost": row["solution_cost"],
                    "seed": row["seed"],
                })
            table_rows.sort(key=lambda row: (
                int(row["preset_id"]), int(row["map_size_n"]), int(row["seed"]),
            ))
            _atomic_write(tables_dir / f"exp{experiment}_{algorithm}.csv", TABLE_COLUMNS, table_rows)
    return summary_rows


def write_manifest(path, manifest):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp")
    try:
        with temporary.open("w", encoding="utf-8", newline="\n") as output:
            json.dump(manifest, output, indent=2, sort_keys=True)
            output.write("\n")
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary, path)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise