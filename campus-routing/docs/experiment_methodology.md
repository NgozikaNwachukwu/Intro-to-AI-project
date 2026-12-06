# Experiment Methodology

- Time and memory are measured inside each algorithm with `time.perf_counter` and `tracemalloc`. Tracing slows every algorithm, but applies to all three; absolute times are higher than un-traced execution.
- A* includes an O(E) preprocessing scan in its timed region (`calculate_safe_scale`). It can take longer than UCS despite exploring fewer nodes.
- Greedy's memory measurement includes its `expansion_order` list.
- UCS expands nearly every node because the destination is at the far corner of the generated map.
- Each reported time is the median of 15 measured runs after one discarded warm-up. Minimum and maximum run times are retained in `summary.csv`.
- Algorithms run sequentially on one machine. The run manifest records OS, Python version, CPU count, and source commit.
- Defaults use seed 42, so results describe one family of maps. Additional seeds can be supplied with `--seeds`; the CSV schema already includes the seed.
- All algorithms receive the same generated graph and start/goal pair for each case. The map is generated once and cached across experiment 1 and experiment 2 within a process.
- Memory values are `tracemalloc` peaks in bytes, not total process resident memory. Greedy's extra list makes its memory figures slightly different in kind from the other two algorithms.