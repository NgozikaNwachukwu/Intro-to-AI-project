from algorithms.astar import astar
from algorithms.ucs import ucs
from graphs.sample_graph import graph, coordinates

scenarios = [
    ("Normal route", "S", "G", False, False),
    ("Avoid stairs", "S", "G", True, False),
    ("Library to Gym", "L", "G", False, False),
    ("Accessible Library route", "L", "G", True, False),
    ("Unreachable destination", "G", "S", False, False),
    ("Same start and goal", "S", "S", False, False)
]

for name, start, goal, stairs, indoor in scenarios:

    a = astar(
        graph, start, goal, coordinates,
        avoid_stairs=stairs,
        indoor_only=indoor
    )

    u = ucs(
        graph, start, goal,
        avoid_stairs=stairs,
        indoor_only=indoor
    )

    print("\n" + "=" * 60)
    print("Scenario:", name)
    print("=" * 60)

    print(f"{'Metric':<25}{'A*':<17}{'UCS':<17}")

    print("-" * 60)

    metrics = [
        "solution_found",
        "solution_cost",
        "nodes_explored",
        "max_frontier_size",
        "execution_time",
        "max_memory"
    ]

    for metric in metrics:

        av = a[metric]
        uv = u[metric]

        if metric == "execution_time":
            av = f"{av:.8f}"
            uv = f"{uv:.8f}"

        print(f"{metric:<25}{str(av):<17}{str(uv):<17}")

    print("\nA* Path:", a["path"])
    print("UCS Path:", u["path"])

    print(
        "Matching optimal cost:",
        a["solution_cost"] == u["solution_cost"]
    )

print("\nComparison completed.")
