import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from experiments.greedy_analysis import compare, fairness_problems, overall, summarise_cases


def row(algorithm, repeat, nodes, time_s, memory, frontier, cost, start="S", found=True):
    return {
        "experiment": "1", "round": "1", "preset": "balanced_campus",
        "map_size_n": "50", "seed": "42", "avoid_stairs": "False", "indoor_only": "False",
        "algorithm": algorithm, "repeat": str(repeat), "start": start, "goal": "G",
        "layout_seed": "7", "n_edges": "75", "nodes_explored": str(nodes),
        "execution_time_s": str(time_s), "max_memory_bytes": str(memory),
        "max_frontier_size": str(frontier), "solution_found": str(found),
        "solution_cost": "" if not found else str(cost),
    }


def case(greedy_cost=120.0, greedy_start="S", found=True):
    rows = []
    for repeat, scale in ((1, 1.0), (2, 3.0), (3, 2.0)):
        rows.append(row("ucs", repeat, 40, 0.004 * scale, 4096, 10, 100.0, found=found))
        rows.append(row("astar", repeat, 20, 0.006 * scale, 3072, 12, 100.0, found=found))
        rows.append(row("greedy", repeat, 5, 0.001 * scale, 1024, 11, greedy_cost,
                        start=greedy_start, found=found))
    return rows


class TestGreedyAnalysis(unittest.TestCase):

    def test_gap_medians_and_wins(self):
        cases = summarise_cases(case())
        self.assertEqual(fairness_problems(cases), [])
        [record] = compare(cases)
        self.assertAlmostEqual(record["greedy_cost_gap_pct"], 20.0)
        self.assertTrue(record["greedy_non_optimal"])
        # Median of 1, 3 and 2 ms
        self.assertAlmostEqual(record["greedy_time_ms"], 2.0)
        self.assertAlmostEqual(record["ucs_memory_kb"], 4.0)
        totals = overall([record])
        self.assertEqual(totals["greedy_non_optimal_cases"], 1)
        self.assertEqual(totals["greedy_fewer_nodes_than_ucs"], 1)
        self.assertEqual(totals["greedy_fewer_frontier_than_ucs"], 0)
        self.assertAlmostEqual(totals["median_ratio_nodes_greedy_over_astar"], 0.25)

    def test_optimal_greedy_has_zero_gap(self):
        [record] = compare(summarise_cases(case(greedy_cost=100.0)))
        self.assertEqual(record["greedy_cost_gap_pct"], 0.0)
        self.assertFalse(record["greedy_non_optimal"])

    def test_no_solution_excluded_from_gap(self):
        [record] = compare(summarise_cases(case(found=False)))
        self.assertIsNone(record["greedy_cost_gap_pct"])
        self.assertEqual(overall([record])["matched_successful_cases"], 0)

    def test_different_instances_are_reported(self):
        problems = fairness_problems(summarise_cases(case(greedy_start="X")))
        self.assertEqual(len(problems), 1)
        self.assertIn("different instances", problems[0])


if __name__ == "__main__":
    unittest.main()
