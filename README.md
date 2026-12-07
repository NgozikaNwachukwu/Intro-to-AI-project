# Intro-to-AI-project

University Accessibility Navigator for SOFE 3720. It finds campus routes using UCS, A* and Greedy Best-First Search (Quick Preview), all on the same map.

## Running it

You only need Python 3. Run everything from `campus-routing/`:

```bash
cd campus-routing
python3 -m algorithms.greedy               # demo on the sample campus
python3 -m unittest discover -s tests -v   # run all tests
```

Use `python3 -m ...` and not `python3 algorithms/greedy.py`, or you'll get an import error.

## Notes

- The sample map is in `graphs/sample_graph.py`. Costs are in metres, and 1 coordinate unit = 15 m.
- Options: `avoid_stairs=True` skips stairs. `indoor_only=True` only allows edges marked `"environment": "indoor"`, and the sample map has none, so it won't find a route there.
- Greedy is fast but doesn't always find the cheapest route. That's expected.

## Map generator

From `campus-routing/`, generate a deterministic map and optionally save it as JSON:

```powershell
python -m graphs.map_generator --preset balanced_campus --n 200 --seed 42 --out maps/balanced-200.json
```

The six preset keys are `balanced_campus`, `open_quad`, `stair_heavy`, `accessibility`, `sparse_corridors`, and `dense_web`. In Python, call `generate_map(preset, n, base_seed=42)` from `graphs.map_generator`; the result contains `graph`, `coordinates`, `location_names`, and `meta`. Use `meta.start` and `meta.goal` for the same endpoints across algorithms. `generate_suite(sizes, presets, base_seed)` yields maps for experiment batches. JSON persistence and validation are available from `graphs.map_io` and `graphs.map_stats`.

Generated edges are bidirectional, include `type` and `environment`, and satisfy `cost >= 15 * Euclidean distance` in coordinate units. The `environment` value is `indoor` only when both endpoint nodes are indoor; this is required for the existing indoor-only filters. Greedy Best-First Search accepts the same graph format and reports route cost, but does not guarantee the cheapest route.

## Experiments

From `campus-routing/`, the engine runs without installing third-party packages:

```powershell
python -m experiments run --quick
python -m experiments run --experiment all --rounds 3
python -m experiments run --experiment all --round 4
python -m experiments run --experiment all --next-round
python -m experiments export
python -m experiments status --rounds 3
```

The default full run uses sizes 50, 100, 200, 400, 800, 1600, 3200, and 6400; seed 42; 600 measured repeats after one warm-up; and 5 rounds. This is estimated at approximately 4.4 hours. Each round has a fixed preset recipe, and n changes only the map size. The six presets share layout, start, and goal within each `(round, n)` case. It writes `results/raw_runs.csv`, `results/summary.csv`, six rubric tables under `results/tables/`, `results/aggregate.csv`, `results/round_attributes.csv`, and `results/run_manifest.json`. Re-run safely to resume, or pass `--force --round N` to replace only round N.

Legacy v1 results produced with attributes re-sampled at every size are retained under `results/legacy_v1/` and must not be mixed with schema v2 rows. The experiment engine and `navigation/` core need no third-party packages; `requirements.txt` supplies the Streamlit/Plotly app and plotting tools.

## Run the app

From `campus-routing/`, install the app and visualization dependencies, then start the navigator:

```powershell
python -m pip install -r requirements.txt
streamlit run app/streamlit_app.py
```

1. Build a generated campus or load the proposal example map.
2. Choose your start, destination, needs, and one of the three route modes; use the directions and accessibility check to navigate.
3. Replay the search or compare UCS, A*, and Greedy on the same map and conditions.

The selectable lists work without a mouse. The map is a visual aid, with a text search log and downloadable directions alongside it.
