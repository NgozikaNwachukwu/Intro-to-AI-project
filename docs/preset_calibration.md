# Preset Weight Calibration

The weight model uses the edge cost ratio `cost / (15 * Euclidean distance)`. `mean_ratio` describes heuristic looseness; `cv` is the population standard deviation divided by the mean. Values below are measured averages from seeds 0 through 4 using the current per-preset overrides in `graphs/map_presets.py`.

| Preset | Expected band | n=200 mean ratio / CV | n=1000 mean ratio / CV |
|---|---|---|---|
| `balanced_campus` | moderate | 1.3368 / 0.3081 | 1.3464 / 0.3081 |
| `open_quad` | very low | 1.0729 / 0.0213 | 1.0732 / 0.0224 |
| `stair_heavy` | high | 2.2249 / 0.4865 | 2.2381 / 0.4919 |
| `accessibility` | moderate-high | 1.2742 / 0.1986 | 1.2878 / 0.2020 |
| `sparse_corridors` | moderate | 1.2649 / 0.3097 | 1.3047 / 0.3275 |
| `dense_web` | low | 1.1257 / 0.1121 | 1.1302 / 0.1180 |

Each value is the arithmetic mean of the five per-map statistics. All six means fall within their expected bands at both sizes, and the ordering is `open_quad < dense_web < accessibility < sparse_corridors/balanced_campus < stair_heavy`. Dense Web at n=1000 is near the `low` band's 0.12 upper boundary. Run `python -m unittest discover -s tests` from `campus-routing/`; `test_weight_variance_bands_across_seeds` checks the five-seed n=200 averages. To reproduce the table, run:

```python
from graphs.map_generator import generate_map
from graphs.map_presets import PRESETS

for size in (200, 1000):
    for preset in PRESETS:
        values = [generate_map(preset, size, seed)["meta"]["stats"]["cv"] for seed in range(5)]
        print(preset, size, sum(values) / len(values))
```

Any future tuning should remain in `map_presets.py` and be reflected in the test bands and this table.