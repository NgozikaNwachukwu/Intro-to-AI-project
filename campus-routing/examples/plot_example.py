"""Plot the Experiment 1 node-expansion smoke-test chart."""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
data = pd.read_csv(ROOT / "results" / "summary.csv")
data = data[(data["experiment"] == 1) & (data["preset"] == "balanced_campus") & (data["round"] == 1)]

figure, axis = plt.subplots()
for algorithm in ("ucs", "greedy", "astar"):
    series = data[data["algorithm"] == algorithm].sort_values("map_size_n")
    axis.plot(series["map_size_n"], series["nodes_explored"], marker="o", label=algorithm)

axis.set_title("Nodes explored vs map size")
axis.set_xlabel("Map size (nodes)")
axis.set_ylabel("Nodes explored")
axis.legend()
figure.tight_layout()
figure.savefig(ROOT / "results" / "example_nodes_vs_n.png", dpi=150)