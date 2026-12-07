# Greedy Best-First Search: implementation, testing and evaluation

Contribution: Greedy Best-First Search (GBFS), the "Quick Preview" route mode.
Sources: **[Official]** = team results in `results/` (rounds 1–3); **[Preliminary]** = local runs in `results_local/` (not official, one round, different machine).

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

Full suite: `python -m unittest discover -s tests` from `campus-routing/`, with `requirements.txt` installed. **101 tests, 101 passed, 0 failed.**

| Module | Tests | Result |
|---|---|---|
| test_greedy | 31 | pass |
| test_greedy_analysis (new) | 4 | pass |
| test_app / test_figures | 9 / 5 | pass |
| test_ucs / test_astar / test_astar_advanced | 8 / 8 / 6 | pass |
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
| sparse_corridors | indoor + stairs-free | 42 / 41 / 19 | 889.5 | 897.7 | +0.9% |

App checks:
- `streamlit run app/streamlit_app.py` starts and reports healthy.
- Quick Preview runs with every filter combination, with no exceptions, and shows the "not the cheapest route" caveat.
- The app's routing layer returns the same indoor + stairs-free route (cost 825.0) as the test.

## 3. Experimental configuration

**[Official]** `results/run_manifest.json`:

| Setting | Value |
|---|---|
| Machine | Windows 11, Python 3.12.10, 28 CPUs |
| Rounds | 1–3 |
| Seed | 42 |
| Repeats | **15 measured runs + 1 warm-up** |
| Filters | none |
| Experiment 1 | balanced_campus, n = 50 … 6400 (doubling) |
| Experiment 2 | all 6 presets × the same 8 sizes |
| Total | 168 cases, 7,560 runs |

All 168 cases passed the fairness check: the three algorithms used the same start, goal, layout, edge set, filters and number of repeats.

**Repeat-count discrepancy:**
- The code default is now 600 repeats × 5 rounds (commit `e7ec7c5`; earlier `b5c6420` set 225). README and `experiment_methodology.md` describe this setup.
- The committed results were produced earlier, with the 15-repeat default.
- Rounds 4–5 and the 600-repeat data are not yet on any remote branch.
- **Rerun after they arrive:** `python -m experiments.greedy_analysis --results results --out results_local/greedy_analysis_official`

**[Preliminary]** `python -m experiments.accessibility_runs run --mode {unconstrained,stairs_free,indoor_only}`:
- Round 1, 15 repeats, Linux, same sizes and presets.
- 2,520 runs per mode, 0 errors, 0 failed checks.
- The deterministic metrics (nodes, frontier, cost) match the official round 1 exactly in all 56 cases.

## 4. Results: comparison against UCS and A* [Official]

Timing and memory are medians over repeats within each case, then over cases. "Gap" = (Greedy cost − UCS cost) / UCS cost, over matched cases where every algorithm found a route; UCS cost is never zero in this data.

| Over all 168 cases | Greedy vs UCS | Greedy vs A* |
|---|---|---|
| Fewer nodes explored | 168 / 168 (median ratio 0.08) | 168 / 168 (0.12) |
| Faster | 167 / 168 (0.21) | 168 / 168 (0.09) |
| Lower peak memory | 167 / 168 (0.17) | 165 / 168 (0.26) |
| Smaller max frontier | **25 / 168 (1.22)** | 139 / 168 (0.81) |

**Route quality:**
- Greedy was non-optimal in **162 / 168 cases (96.4%)**.
- Gap: **mean 21.4%**, median 17.9%, max 78.1%.
- A* matched UCS's cost in every case.

**Experiment 1: scalability (balanced_campus, median of 3 rounds)**

| n | Nodes U / A* / G | Time ms U / A* / G | Peak KB U / A* / G | Frontier U / A* / G | Mean gap |
|---|---|---|---|---|---|
| 50 | 48 / 24 / 13 | 0.21 / 0.45 / 0.14 | 8.1 / 6.3 / 4.7 | 13 / 14 / 12 | 25.1% |
| 200 | 200 / 178 / 29 | 0.81 / 2.26 / 0.30 | 30.0 / 31.9 / 10.6 | 24 / 37 / 33 | 22.5% |
| 800 | 798 / 592 / 59 | 3.46 / 8.05 / 0.56 | 115 / 83 / 19 | 53 / 94 / 63 | 33.9% |
| 3200 | 3200 / 2224 / 109 | 15.3 / 36.3 / 1.17 | 453 / 302 / 41 | 105 / 161 / 135 | 23.4% |
| 6400 | 6398 / 5334 / 149 | 32.2 / 79.6 / 1.67 | 1158 / 987 / 51 | 159 / 236 / 187 | 22.4% |

Log-log fit of the per-size medians (fitted exponent k in metric ≈ c·n^k):

| Metric | UCS | A* | Greedy |
|---|---|---|---|
| Nodes | 1.01 | 1.07 | 0.51 |
| Time | 1.04 | 1.05 | 0.51 |
| Memory | 0.99 | 0.99 | 0.50 |
| Frontier | 0.51 | 0.56 | 0.55 |

- UCS and A* grow roughly linearly with n: start and goal sit at opposite corners, so UCS expands almost the whole map.
- Greedy grows roughly with √n, i.e. with the length of the route rather than the size of the map.
- The route-cost gap does not grow with n; it stays around 20–25%.

**Experiment 2: presets (median over 8 sizes × 3 rounds, 24 cases each)**

| Preset | Nodes U / A* / G | Non-optimal | Mean gap | Max gap |
|---|---|---|---|---|
| dense_web | 600 / 326 / 27 | 24/24 | 14.4% | 29.5% |
| open_quad | 600 / 334 / 40 | 23/24 | 13.3% | 29.9% |
| accessibility | 598 / 414 / 49 | 23/24 | 19.7% | 42.8% |
| balanced_campus | 598 / 402 / 52 | 24/24 | 23.2% | 52.9% |
| sparse_corridors | 584 / 490 / 95 | 21/24 | 12.8% | 48.7% |
| stair_heavy | 598 / 550 / 45 | 23/24 | **42.9%** | **78.1%** |

- **Best for search effort:** dense_web, where many edges lead roughly toward the goal.
- **Worst for search effort:** sparse_corridors, which forces detours. It is also where Greedy lost on time once (1 of 24 cases slower than UCS).
- **Best route quality:** sparse_corridors and open_quad, where few alternatives exist or straight lines work.
- **Worst route quality:** stair_heavy. Stairs carry high cost multipliers, but the straight-line heuristic cannot see edge cost, so Greedy walks straight onto expensive stairs.

## 5. Accessibility constraints [Preliminary]

**Stairs-free (round 1, 56 cases):**
- A route exists in only 25 cases: accessibility 8/8, open_quad 8/8, dense_web 7/8, balanced_campus 1/8, and 0/8 for both sparse_corridors and stair_heavy.
- **When a route exists:** Greedy's behaviour barely changes. Node count ratio vs unconstrained is 1.00, and the mean gap goes from 16.5% to 16.6% on the same 25 cases.
- **When no route exists:** all three algorithms exhaust the same reachable region (identical node counts), so Greedy has no advantage. It was not faster than UCS in any of those 31 cases.

**Indoor-only (56 cases):** no route in any case. The cause is in the generator's design, not the search (`python -m experiments.accessibility_runs diagnose`):
- Indoor nodes are generated as building clusters of 4–12 nodes, and an edge is indoor only if both endpoints are.
- At n = 3200 a map has 27–93 separate indoor islands, depending on the preset.
- Start and goal are fixed at opposite map corners and were never in the same indoor island (0 / 48 maps).

Indoor-only and combined routing are therefore validated with endpoints chosen inside one building (§2), not through the experiment's fixed endpoints.

## 6. Strengths, limitations and failure cases

**Strengths (measured):**
- Explores a small fraction of the map: 8% of UCS's nodes and 12% of A*'s (median).
- Faster and lighter at every size.
- Its effort scales with about √n instead of n, so the advantage widens on larger maps (19× faster than UCS at n = 6400).

**Limitations (measured):**
- Not optimal: 96% of routes cost more than the optimum, by 21% on average and up to 78%.
- Its max frontier is usually *larger* than UCS's (1.2×), because it opens many branches toward the goal without settling them.

**Failure cases:**
- **Stair-heavy maps:** the heuristic ignores costly edge types.
- **No route exists:** Greedy has to explore everything, the same as UCS, and loses its speed advantage.
- **Dead ends (sparse corridors):** these force backtracking.

The straight-line heuristic never accounts for accessibility costs.

**Measurement caveats:**
- A*'s timed region includes `calculate_safe_scale`, a full pass over the graph that took about 7.7 ms of A*'s ~37 ms at n = 6400 locally. Part of Greedy's speed advantage over A* is therefore A*'s setup cost rather than search work.
- Timings come from one Windows machine; do not mix them with the preliminary Linux timings.

**Theoretical expectations, not measured here:**
- On adversarial graphs Greedy can explore more nodes than A*.
- Without the visited set, Greedy can loop.

## 7. Presentation-ready findings

1. **Greedy is the fastest option.** On all 168 official cases it explored fewer locations than UCS and A*, and it was faster in 167/168 vs UCS and 168/168 vs A*.
2. **It pays for that in route quality.** 96% of its routes were longer than the optimum, by about 21% on average and up to 78% on stair-heavy campuses.
3. **It scales better.** UCS and A* work grows roughly linearly with campus size; Greedy's grows roughly with √n. At 6,400 locations Greedy expanded 149 nodes, against 6,398 for UCS.
4. **Accessibility settings expose its blind spot.** The heuristic sees only straight-line distance, so stairs and impassable areas mislead it. When no accessible route exists, it is no faster than UCS.
5. **Recommended use:** a quick preview of the route. For final accessible directions use A* (optimal, fewer nodes than UCS) or UCS.

## 8. Reproduce

From `campus-routing/`:

```
python -m pip install -r requirements.txt
python -m unittest discover -s tests
python -m experiments.greedy_analysis --results results --out results_local/greedy_analysis_official
python -m experiments.accessibility_runs diagnose
python -m experiments.accessibility_runs run --mode stairs_free   # ~2 min, writes results_local/ only
```
