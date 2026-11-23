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
