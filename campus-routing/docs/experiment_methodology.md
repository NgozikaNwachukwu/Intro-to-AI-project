# Experiment Methodology

- Time and memory are measured inside each algorithm with `time.perf_counter` and `tracemalloc`. Tracing slows every algorithm, but applies to all three; absolute times are higher than un-traced execution.
- A* includes an O(E) preprocessing scan in its timed region (`calculate_safe_scale`). It can take longer than UCS despite exploring fewer nodes.
- Greedy's memory measurement includes its `expansion_order` list.
- UCS expands nearly every node because the destination is at the far corner of the generated map.
- Each reported time is the median of 15 measured runs after one discarded warm-up. Minimum and maximum run times are retained in `summary.csv`.
- Algorithms run sequentially on one machine. The run manifest records OS, Python version, CPU count, and source commit.
- Defaults use seed 42 and round 1, with sizes through 6400. Additional seeds can be supplied with `--seeds`; each round is identified by its round and seed.
- All algorithms receive the same generated graph and start/goal pair for each case. The map is generated once and cached across experiment 1 and experiment 2 within a process.
- Within a round, each preset recipe fixes the edge mix, target average degree, and indoor share while size increases. Each size receives a fresh generated layout.
- At each `(round, n)`, Experiment 2 uses identical coordinates, start, and goal across all six presets. Only preset-defined attributes differ.
- Round attributes are sampled by a deterministic Halton sequence, with a per-preset seed-derived shift. `aggregate.csv` combines rounds for graphs; `summary.csv` retains one row per round.
- Old v1 results are archived in `results/legacy_v1/` because they re-sampled attributes at every size and use a different schema.
- Memory values are `tracemalloc` peaks in bytes, not total process resident memory. Greedy's extra list makes its memory figures slightly different in kind from the other two algorithms.