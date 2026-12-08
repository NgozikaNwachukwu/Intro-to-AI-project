# Greedy Best-First Search: implementation, testing and evaluation

Contribution: Greedy Best-First Search (GBFS), the "Quick Preview" route mode.
Sources:
- **[Official]** = the shared team run in `results/`: 600 measured repeats, rounds 1–5, no accessibility filters. **This run is still incomplete.** The figures below cover only the 205 comparison cases completed so far (see §3) and will change when the run finishes.
- **[Preliminary]** = my local accessibility runs in `results_local/`: not official, round 1 only, 15 repeats, a different machine, gitignored.

## 1. Implementation

`algorithms/greedy.py`, `greedy_best_first(graph, start, goal, coordinates, avoid_stairs=False, indoor_only=False, heuristic=None)`

- **Selection:** a binary heap ordered by `(h(n), insertion counter, node)`. Only h(n) decides the order; g(n) is tracked solely to report the route cost. Ties in h(n) are broken in insertion order (FIFO).
- **Heuristic:** straight-line distance × 15 m per coordinate unit, shared with A*. On generated maps every edge cost is at least 15 m × its Euclidean length, so h never overestimates a single edge (checked on all experiment presets in `test_greedy`).
- **Graph search:** a visited set means each node is expanded at most once, so cycles terminate. Because h(n) is fixed, a node that has already been reached is never re-opened. The one exception is parallel edges from the same node (e.g. stairs and an elevator between the same two buildings): the cheapest *permitted* edge's cost is reported.
- **Accessibility filters:** identical rules to UCS and A*. `avoid_stairs` skips `type == "stairs"`, and `indoor_only` skips any edge whose `environment` is not `"indoor"`.
- **Outputs:** the same keys as UCS and A* (`path`, `solution_cost`, `solution_found`, `nodes_explored`, `max_frontier_size`, `execution_time`, `max_memory`), plus `expansion_order`, which the experiment adapter drops (about 1.5 KB at n = 6400).
- **Edge cases:** an unknown start or goal raises `ValueError`, as does a negative edge cost. An unreachable goal returns `solution_found=False`, `path=[]`, `solution_cost=None`. Start = goal returns cost 0 after one expansion. `tracemalloc` is always stopped, even on errors.
- **Integration:**
  - Experiment engine: `experiments/adapters.py → run_greedy`.
  - App: `navigation/routing.py` (mode "Quick Preview").
  - Generator: uses the `graph`/`coordinates` map format directly.

## 2. Functional and integration testing

Run from `campus-routing/` with `requirements.txt` installed:
- **Greedy algorithm tests** (`python -m unittest tests.test_greedy`): **31/31 passed**.
- **Greedy analysis tests** (`python -m unittest tests.test_greedy_analysis`): **4/4 passed**.
- **Full system suite** (`python -m unittest discover -s tests`): **112/112 passed**, 0 failed, 0 skipped.

| Module | Tests | Result |
|---|---|---|
| test_greedy | 31 | pass |
| test_greedy_analysis | 4 | pass |
| test_app / test_figures | 9 / 5 | pass |
| test_ucs / test_ucs_advanced | 8 / 11 | pass |
| test_astar / test_astar_advanced | 8 / 6 | pass |
| test_experiments / test_map_generator / test_map_rounds / test_navigation | 6 / 8 / 5 / 11 | pass |

What the Greedy tests cover:
- **Ordering:** expansion follows h(n), not g(n).
- **Robustness:** cycles, parallel edges, directed edges, disconnected graphs, start = goal, unknown nodes, negative costs.
- **Filters:** stairs-free, indoor-only and combined filters, on hand-built graphs, synthetic grids and the real experiment maps (all six presets, rounds 1–3).
- **Route checks:** recomputed path costs match the reported cost, and Greedy's cost is never below the UCS optimum while A*'s equals UCS.
- **Non-optimal example:** `test_more_expensive_than_ucs` shows Greedy returning a valid route that costs more than UCS's.
- **Reachable indoor-only and combined routes on generated maps:**

| Map (n = 400, round 1) | Filter | UCS / A* / Greedy nodes | UCS cost | Greedy cost | Gap |
|---|---|---|---|---|---|
| stair_heavy | indoor-only | 79 / 69 / 25 | 2488.4 | 2629.2 | +5.7% |
| balanced_campus | indoor-only | 90 / 73 / 24 | 1760.4 | 2035.6 | +15.6% |
| balanced_campus | indoor + stairs-free | 26 / 21 / 16 | 807.7 | 825.0 | +2.1% |
| sparse_corridors | indoor-only | 137 / 110 / 41 | 1947.6 | 1983.1 | +1.8% |
| sparse_corridors | indoor + stairs-free | 42 / 41 / 19 | 889.5 | 897.7 | +0.9% |

(stair_heavy indoor + stairs-free is skipped by the test because its largest region has only 7 locations.)

App checks:
- `streamlit run app/streamlit_app.py` starts and reports healthy.
- Quick Preview runs with every filter combination, with no exceptions, and shows the "not the cheapest route" caveat.
- The app's routing layer returns the same indoor + stairs-free route (cost 825.0) as the test.

## 3. Experimental configuration

**[Official]** `results/summary.csv` and `results/partial_run_manifest.json` (commit `9f96aa5`):

| Setting | Value |
|---|---|
| Status | **Partial.** 615 of 840 case groups present (73.2%); 368,124 raw runs |
| Seed | 42 |
| Repeats | **600 measured runs + 1 warm-up** |
| Filters | none |
| Experiment 1 | balanced_campus, n = 50 … 6400 (doubling): **complete**, all 8 sizes × 5 rounds = 40 cases |
| Experiment 2 | all 6 presets × the same 8 sizes: **165 of 240 cases**. Rounds 1–3 are complete (144 cases). Round 4 has only balanced_campus and open_quad (all 8 sizes) and stair_heavy (n = 50–800). Round 5 has not run yet. |
| Compared here | **205 cases** in which all three algorithms finished (40 + 165) |

- One case (Experiment 2, round 4, stair_heavy, n = 800) stopped at 308 of 600 repeats. All three algorithms have the same 308 repeats, so it is still a fair comparison and is included.
- Every one of the 205 cases has the same start, goal, layout seed, edge count, filters and repeat count for all three algorithms. This check used `summary.csv`.
- The run-level fairness check in `greedy_analysis.py` needs `results/raw_runs.csv`. That file is stored in Git LFS and must be fetched (`git lfs pull`) before the script can rerun it.
- `results/run_manifest.json` still describes the earlier 15-repeat run (rounds 1–3, 7,560 runs), so machine details for the 600-repeat run are not recorded.
- An earlier version of this report used that 15-repeat run (168 cases). The 205 cases here replace it. Node counts, frontier sizes and costs are deterministic, so they are identical in the overlapping cases; only the timings and the case count changed.
- **Rerun when the shared run is complete:** `git lfs pull`, then `python -m experiments.greedy_analysis --results results --out results_local/greedy_analysis_official`.

**[Preliminary]** `python -m experiments.accessibility_runs run --mode {unconstrained,stairs_free,indoor_only}`:
- Round 1, 15 repeats, Linux, same sizes and presets.
- 2,520 runs per mode, 0 errors, 0 failed checks.
- The deterministic metrics (nodes, frontier, cost, start, goal) of the unconstrained mode match the official 600-repeat round 1 exactly in all 56 cases (168 algorithm rows).
- These runs are local and are not part of the official results.

## 4. Results: comparison against UCS and A* [Official, 205 completed cases]

- Timing and memory are medians over the 600 repeats within each case, then over cases.
- "Gap" = (Greedy cost − UCS cost) / UCS cost, over cases where every algorithm found a route. All three algorithms found a route in all 205 cases, and the UCS cost is never zero.
- All figures cover only the completed cases of the unfinished shared run (§3).

| Over all 205 cases | Greedy vs UCS | Greedy vs A* |
|---|---|---|
| Fewer nodes explored | 205 / 205 (median ratio 0.08) | 205 / 205 (0.13) |
| Faster | 204 / 205 (0.21) | 205 / 205 (0.09) |
| Lower peak memory | 204 / 205 (0.17) | 202 / 205 (0.27) |
| Smaller max frontier | **35 / 205 (1.21)** | 172 / 205 (0.79) |

The only case in which Greedy was not faster, and did not use less memory, than UCS is Experiment 2, round 2, sparse_corridors, n = 50.

**Route quality:**
- Greedy was non-optimal in **197 / 205 cases (96.1%)**.
- Gap: **mean 21.1%**, median 17.9%, max 78.1% (Experiment 2, round 2, stair_heavy, n = 200). The mean over the non-optimal cases alone is 22.0%.
- A* matched UCS's cost in every case.

**Experiment 1: scalability (balanced_campus, median of 5 rounds)**

| n | Nodes U / A* / G | Time ms U / A* / G | Peak KB U / A* / G | Frontier U / A* / G | Mean gap |
|---|---|---|---|---|---|
| 50 | 48 / 27 / 11 | 0.21 / 0.49 / 0.14 | 8.2 / 6.5 / 4.9 | 15 / 16 / 14 | 16.7% |
| 100 | 100 / 53 / 15 | 0.41 / 0.99 / 0.19 | 20.3 / 10.0 / 5.8 | 20 / 26 / 20 | 10.0% |
| 200 | 200 / 175 / 24 | 0.80 / 2.08 / 0.28 | 30.2 / 31.9 / 10.6 | 25 / 37 / 33 | 19.2% |
| 400 | 397 / 231 / 38 | 1.63 / 3.77 / 0.41 | 74.6 / 34.0 / 12.6 | 39 / 58 / 45 | 25.1% |
| 800 | 800 / 667 / 55 | 3.49 / 8.54 / 0.56 | 115.3 / 118.3 / 19.3 | 53 / 94 / 69 | 34.9% |
| 1600 | 1600 / 1334 / 75 | 7.25 / 17.26 / 0.77 | 292.5 / 296.7 / 23.6 | 80 / 122 / 93 | 19.4% |
| 3200 | 3200 / 2288 / 101 | 14.67 / 33.73 / 1.10 | 452.9 / 302.5 / 41.3 | 109 / 186 / 135 | 21.4% |
| 6400 | 6400 / 5068 / 148 | 29.46 / 76.25 / 1.55 | 1157.8 / 987.3 / 50.8 | 159 / 251 / 193 | 24.9% |

Log-log fit of the per-size medians (fitted exponent k in metric ≈ c·n^k):

| Metric | UCS | A* | Greedy |
|---|---|---|---|
| Nodes | 1.01 | 1.08 | 0.54 |
| Time | 1.03 | 1.03 | 0.50 |
| Memory | 0.99 | 1.03 | 0.50 |
| Frontier | 0.49 | 0.57 | 0.54 |

- UCS and A* grow roughly linearly with n: start and goal sit at opposite corners, so UCS expands almost the whole map.
- Greedy grows roughly with √n, i.e. with the length of the route rather than the size of the map.
- At n = 6400, Greedy is 19.0× faster than UCS and 49.2× faster than A* (median time). See the A* caveat in §6.
- The route-cost gap shows no consistent trend with n. It ranges from 10.0% to 34.9% across sizes and is 21–25% at the three largest sizes.

**Experiment 2: presets (all completed cases per preset)**

| Preset | Cases | Nodes U / A* / G (median) | Non-optimal | Mean gap | Max gap |
|---|---|---|---|---|---|
| dense_web | 24 | 600 / 326 / 26 | 24/24 | 14.4% | 29.5% |
| open_quad | 32 | 600 / 316 / 39 | 31/32 | 13.9% | 29.9% |
| accessibility | 24 | 598 / 414 / 49 | 23/24 | 19.7% | 42.8% |
| balanced_campus | 32 | 598 / 402 / 51 | 31/32 | 21.4% | 52.9% |
| sparse_corridors | 24 | 584 / 490 / 94 | 21/24 | 12.8% | 48.7% |
| stair_heavy | 29 | 385 / 286 / 35 | 28/29 | **42.1%** | **78.1%** |

- Coverage is uneven because round 4 has only three presets and round 5 is missing (§3).
- stair_heavy has extra round-4 cases only at n ≤ 800, which lowers its median node counts.
- On the balanced rounds 1–3 subset (24 cases per preset) the mean gaps are: dense_web 14.4%, open_quad 13.3%, accessibility 19.7%, balanced_campus 23.2%, sparse_corridors 12.8%, stair_heavy 42.8%. The ranking is the same.

- **Best for search effort:** dense_web, where many edges lead roughly toward the goal.
- **Worst for search effort:** sparse_corridors, which forces detours. It is also where Greedy lost on time once (1 of 24 cases slower than UCS).
- **Best route quality:** sparse_corridors and open_quad, where few alternatives exist or straight lines work.
- **Worst route quality:** stair_heavy. Stairs carry high cost multipliers, but the straight-line heuristic cannot see edge cost, so Greedy walks straight onto expensive stairs.

## 5. Accessibility constraints [Preliminary, local runs only]

The official shared run uses no accessibility filters, so this section comes only from my local runs in `results_local/` (round 1, 15 repeats, Linux).

**Stairs-free (round 1, 56 cases):**
- A route exists in only 25 cases:
  - Experiment 2 (24 cases): accessibility 8/8, open_quad 8/8, dense_web 7/8, balanced_campus 1/8, and 0/8 for both sparse_corridors and stair_heavy.
  - Experiment 1 (balanced_campus): 1 of 8 cases.
- **When a route exists:** Greedy's behaviour barely changes. Node count ratio vs unconstrained is 1.00, and the mean gap goes from 16.5% to 16.6% on the same 25 cases.
- **When no route exists:** all three algorithms exhaust the same reachable region (identical node counts), so Greedy has no advantage. It was not faster than UCS in any of those 31 cases.

**Indoor-only (56 cases):** no route in any case. The cause is in the generator's design, not the search (`python -m experiments.accessibility_runs diagnose`):
- Indoor nodes are generated as building clusters of 4–12 nodes, and an edge is indoor only if both endpoints are.
- At n = 3200 a map has 27–93 separate indoor islands, depending on the preset.
- Start and goal are fixed at opposite map corners and were never in the same indoor island (0 / 48 maps).

Indoor-only and combined routing are therefore validated with endpoints chosen inside one building (§2), not through the experiment's fixed endpoints.

## 6. Strengths, limitations and failure cases

**Strengths (measured, official):**
- Explores a small fraction of the map: 8% of UCS's nodes and 13% of A*'s (median).
- Explored fewer nodes than both UCS and A* in all 205 cases. It was faster and used less memory than UCS in 204/205 cases; the exception is one n = 50 case.
- Its effort scales with about √n instead of n, so the advantage widens on larger maps (19× faster than UCS at n = 6400).

**Limitations (measured, official):**
- Not optimal: 96.1% of routes cost more than the optimum, by 21.1% on average and up to 78.1%.
- Its max frontier is usually *larger* than UCS's (1.21× median; smaller in only 35/205 cases), because it opens many branches toward the goal without settling them.

**Failure cases:**
- **Stair-heavy maps:** the heuristic ignores costly edge types.
- **No route exists:** Greedy has to explore everything, the same as UCS, and loses its speed advantage.
- **Dead ends (sparse corridors):** these force backtracking.

The straight-line heuristic never accounts for accessibility costs.

**Measurement caveats:**
- A*'s timed region includes `calculate_safe_scale`, a full pass over the graph that took about 7.7 ms of A*'s ~37 ms at n = 6400 in a local measurement. Part of Greedy's speed advantage over A* is therefore A*'s setup cost rather than search work.
- Official timings come from the shared run, whose machine details are not recorded yet (§3). Do not mix them with the preliminary local Linux timings.
- The shared run is incomplete. Experiment 2 round 4 is partial and round 5 is missing, so the official figures may shift slightly when it finishes.

**Theoretical expectations, not measured here:**
- On adversarial graphs Greedy can explore more nodes than A*.
- Without the visited set, Greedy can loop.

## 7. Presentation-ready findings

These figures cover the 205 completed cases of the shared 600-repeat run, which is still in progress.

1. **Greedy is the fastest option.** In all 205 official cases it explored fewer locations than both UCS and A*. It was faster in 204/205 cases vs UCS and 205/205 vs A*.
2. **It pays for that in route quality.** 96.1% of its routes cost more than the optimum: 21.1% more on average, and up to 78.1% more on stair-heavy campuses.
3. **It scales better.** UCS and A* work grows roughly linearly with campus size; Greedy's grows roughly with √n. At 6,400 locations Greedy expanded 148 nodes, against 6,400 for UCS, and was 19× faster (1.55 ms vs 29.5 ms).
4. **Accessibility settings expose its blind spot.** The heuristic sees only straight-line distance, so stairs and impassable areas mislead it. When no accessible route exists, it is no faster than UCS (preliminary local runs).
5. **Recommended use:** a quick preview of the route. For final accessible directions use A* (optimal, fewer nodes than UCS) or UCS.

## 8. Reproduce

From `campus-routing/`:

```
python -m pip install -r requirements.txt
python -m unittest tests.test_greedy tests.test_greedy_analysis   # 35 tests
python -m unittest discover -s tests                              # 112 tests
git lfs pull                                                      # fetch results/raw_runs.csv
python -m experiments.greedy_analysis --results results --out results_local/greedy_analysis_official
python -m experiments.accessibility_runs diagnose
python -m experiments.accessibility_runs run --mode stairs_free   # ~2 min, writes results_local/ only
```
