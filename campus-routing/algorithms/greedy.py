
import heapq
import itertools
import time
import tracemalloc

from algorithms.astar import heuristic as straight_line


def greedy_best_first(graph, start, goal, coordinates,
                      avoid_stairs=False, indoor_only=False,
                      heuristic=None):
    """
    Greedy Best-First Search (Quick Preview mode).

    Expands the frontier node with the smallest h(n) only. The actual
    path cost is tracked for reporting but never used as the priority,
    so the route found is not guaranteed to be the cheapest.
    Returns results in the same format as UCS and A*.
    """
    if start not in graph or goal not in graph:
        raise ValueError(
            f"Unknown location: start={start!r}, goal={goal!r}"
        )

    h = heuristic or straight_line

    tracemalloc.start()
    start_time = time.perf_counter()

    try:
        # Counter breaks ties in h(n) by insertion order (FIFO)
        counter = itertools.count()
        frontier = [(h(start, goal, coordinates), next(counter), start)]

        parent = {start: None}
        path_cost = {start: 0}

        visited = set()
        expansion_order = []
        nodes_explored = 0
        max_frontier_size = 1

        while frontier:
            # Pick the node that looks closest to the goal
            _, _, current = heapq.heappop(frontier)

            if current in visited:
                continue

            visited.add(current)
            expansion_order.append(current)
            nodes_explored += 1

            if current == goal:
                break

            for edge in graph.get(current, []):
                neighbor = edge["to"]
                edge_cost = edge["cost"]
                edge_type = edge["type"]

                if edge_cost < 0:
                    raise ValueError(
                        "Greedy search requires non-negative edge costs."
                    )

                # Accessibility restrictions (same rules as UCS and A*)
                if avoid_stairs and edge_type == "stairs":
                    continue

                if indoor_only and edge.get("environment") != "indoor":
                    continue

                new_cost = path_cost[current] + edge_cost

                # h(n) is fixed, so a reached node is never re-opened.
                # The one exception: a parallel edge from this same node
                # (e.g. stairs and elevator between two buildings), where
                # we report the cheaper permitted edge. Priority is unchanged.
                if neighbor in parent:
                    if (parent[neighbor] == current
                            and new_cost < path_cost[neighbor]):
                        path_cost[neighbor] = new_cost
                    continue

                parent[neighbor] = current
                path_cost[neighbor] = new_cost

                heapq.heappush(
                    frontier,
                    (h(neighbor, goal, coordinates), next(counter), neighbor)
                )

            max_frontier_size = max(max_frontier_size, len(frontier))

        solution_found = goal in visited

        path = []
        solution_cost = None

        if solution_found:
            node = goal

            while node is not None:
                path.append(node)
                node = parent[node]

            path.reverse()
            solution_cost = path_cost[goal]

        execution_time = time.perf_counter() - start_time
        _, peak_memory = tracemalloc.get_traced_memory()
    finally:
        # Always stop tracing, even if the search raised an error
        tracemalloc.stop()

    return {
        "path": path,
        "solution_cost": solution_cost,
        "solution_found": solution_found,
        "nodes_explored": nodes_explored,
        "max_frontier_size": max_frontier_size,
        "execution_time": execution_time,
        "max_memory": peak_memory,
        # Extra key (not in UCS/A*): nodes in the order they were expanded
        "expansion_order": expansion_order
    }


if __name__ == "__main__":
    # Run from campus-routing/ with: python3 -m algorithms.greedy
    from graphs.sample_graph import graph, coordinates

    result = greedy_best_first(graph, "S", "G", coordinates)

    print("Greedy Best-First Search Results")
    print("Path:", result["path"])
    print("Total Distance:", result["solution_cost"], "metres")
    print("Nodes Explored:", result["nodes_explored"])
    print("Execution Time:", result["execution_time"])
