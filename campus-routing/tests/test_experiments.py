import csv
import json
from pathlib import Path
import statistics
import tempfile
import tracemalloc
import unittest
from unittest.mock import patch

sys_path = Path(__file__).resolve().parents[1]
import sys
sys.path.insert(0, str(sys_path))

from algorithms.astar import astar
from algorithms.greedy import greedy_best_first
from algorithms.ucs import ucs
from experiments import __main__ as experiment_cli
from experiments.adapters import ALGORITHMS, SHARED_METRICS
from experiments.checks import check_case
from experiments.config import ExperimentConfig, build_configs
from experiments.results_io import (
    RAW_COLUMNS,
    SUMMARY_COLUMNS,
    TABLE_COLUMNS,
    append_raw_row,
    export_results,
    read_raw_rows,
)
from experiments.runner import run_case, run_experiment
from graphs.map_generator import generate_map


def _result():
    return {
        "path": ["N0", "N1"],
        "solution_cost": 15.0,
        "solution_found": True,
        "nodes_explored": 2,
        "max_frontier_size": 1,
        "execution_time": 0.001,
        "max_memory": 100,
    }


class TestExperimentEngine(unittest.TestCase):

    def test_config_and_adapters(self):
        configs = build_configs(experiment="all")
        self.assertEqual([config.experiment for config in configs], [1, 2])
        self.assertEqual(configs[0].sizes[-1], 6400)
        self.assertEqual(configs[0].repeats, 600)
        self.assertEqual(configs[1].repeats, 600)
        self.assertEqual(configs[0].presets, ("balanced_campus",))
        self.assertEqual(len(configs[1].presets), 6)

        map_dict = generate_map("balanced_campus", 20, 42)
        start, goal = map_dict["meta"]["start"], map_dict["meta"]["goal"]
        results = {name: adapter(map_dict, start, goal) for name, adapter in ALGORITHMS.items()}
        self.assertEqual(set(results), {"ucs", "greedy", "astar"})
        for result in results.values():
            self.assertEqual(tuple(result), SHARED_METRICS)
        self.assertEqual(results["ucs"]["solution_cost"], results["astar"]["solution_cost"])

    def test_run_case_round_robin_same_map_and_no_engine_tracing(self):
        map_dict = generate_map("balanced_campus", 20, 42)
        calls = []

        def fake(name):
            def invoke(received_map, start, goal, **filters):
                calls.append((name, received_map, tracemalloc.is_tracing()))
                return _result()
            return invoke

        algorithms = {name: fake(name) for name in ("ucs", "greedy", "astar")}
        rows = run_case(map_dict, algorithms, repeats=3, warmup=1)
        self.assertEqual(len(rows), 9)
        self.assertEqual([row["algorithm"] for row in rows], ["ucs", "greedy", "astar"] * 3)
        self.assertEqual([name for name, _, _ in calls], ["ucs", "greedy", "astar"] * 4)
        self.assertTrue(all(received is map_dict for _, received, _ in calls))
        self.assertTrue(all(not tracing for _, _, tracing in calls))

    def test_raw_resume_summary_and_table_schemas(self):
        config = ExperimentConfig(
            experiment=1,
            presets=("balanced_campus",),
            sizes=(20,),
            seeds=(42,),
            repeats=3,
            warmup=0,
        )
        with tempfile.TemporaryDirectory() as directory:
            out_dir = Path(directory)
            run_experiment(config, out_dir)
            raw_path = out_dir / "raw_runs.csv"
            first_rows = read_raw_rows(raw_path)
            self.assertEqual(len(first_rows), 9)
            run_experiment(config, out_dir)
            second_rows = read_raw_rows(raw_path)
            self.assertEqual(len(second_rows), 9)
            self.assertEqual(len({row["run_id"] for row in second_rows}), 9)

            with raw_path.open(newline="", encoding="utf-8") as source:
                self.assertEqual(tuple(next(csv.reader(source))), RAW_COLUMNS)
            summary = export_results(out_dir)
            self.assertEqual(len(summary), 3)
            with (out_dir / "summary.csv").open(newline="", encoding="utf-8") as source:
                self.assertEqual(tuple(next(csv.reader(source))), SUMMARY_COLUMNS)
            with (out_dir / "tables" / "exp1_ucs.csv").open(newline="", encoding="utf-8") as source:
                table_rows = list(csv.DictReader(source))
                self.assertEqual(tuple(table_rows[0].keys()), TABLE_COLUMNS)
            ucs_raw = [float(row["execution_time_s"]) for row in second_rows if row["algorithm"] == "ucs"]
            ucs_summary = next(row for row in summary if row["algorithm"] == "ucs")
            self.assertEqual(float(ucs_summary["execution_time_s"]), statistics.median(ucs_raw))

    def test_checks_detect_corrupted_astar_cost(self):
        map_dict = generate_map("balanced_campus", 20, 42)
        rows = run_case(map_dict, repeats=2, warmup=0)
        check = check_case(rows)
        self.assertEqual(check["failed_checks"], [])
        corrupted = [dict(row) for row in rows]
        astar_row = next(row for row in corrupted if row["algorithm"] == "astar")
        astar_row["solution_cost"] += 1
        self.assertTrue(any("A* and UCS costs differ" in failure for failure in check_case(corrupted)["failed_checks"]))

    def test_cli_returns_two_for_failed_check(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(experiment_cli, "run_experiment", return_value={"errors": []}), \
                    patch.object(experiment_cli, "export_results", return_value=[]), \
                    patch.object(experiment_cli, "read_raw_rows", return_value=[]), \
                    patch.object(experiment_cli, "check_rows", return_value={"failed_checks": ["corrupt"], "warnings": []}):
                result = experiment_cli.main(["run", "--quick", "--out", directory])
            self.assertEqual(result, 2)
            with (Path(directory) / "run_manifest.json").open(encoding="utf-8") as source:
                self.assertEqual(json.load(source)["failed_checks"], ["corrupt"])

    def test_algorithm_error_is_logged_and_later_cases_continue(self):
        config = ExperimentConfig(
            experiment=1,
            presets=("balanced_campus",),
            sizes=(20, 21),
            seeds=(42,),
            repeats=1,
            warmup=0,
        )
        original_ucs = ALGORITHMS["ucs"]

        def flaky_ucs(map_dict, start, goal, **filters):
            if map_dict["meta"]["n"] == 20:
                raise RuntimeError("deliberate test failure")
            return original_ucs(map_dict, start, goal, **filters)

        with tempfile.TemporaryDirectory() as directory:
            with patch.dict("experiments.runner.ALGORITHMS", {"ucs": flaky_ucs}):
                outcome = run_experiment(config, directory)
            self.assertEqual(len(outcome["errors"]), 1)
            self.assertTrue((Path(directory) / "errors.log").exists())
            rows = read_raw_rows(Path(directory) / "raw_runs.csv")
            self.assertEqual(len(rows), 3)
            self.assertTrue(all(row["map_size_n"] == "21" for row in rows))


if __name__ == "__main__":
    unittest.main()