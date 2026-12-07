"""Text-first panels for route metrics, directions, and comparisons."""

from collections import Counter

import pandas as pd

from navigation.directions import build_directions


def map_summary(map_dict):
    stats = map_dict["meta"]["stats"]
    counts = {
        edge_type: round(stats["n_edges"] * percentage / 100)
        for edge_type, percentage in stats["type_pct"].items()
    }
    type_text = ", ".join(
        f"{counts.get(edge_type, 0)} {edge_type}"
        for edge_type in ("flat", "stairs", "ramp", "elevator")
    )
    return (
        f"{stats['n_nodes']} locations, {stats['n_edges']} walkways: {type_text}. "
        f"{stats['indoor_pct']:.0f}% indoors."
    )


def render_route_metrics(st, route):
    rows = [st.columns(2) for _ in range(3)]
    values = (
        ("Cost", f"{route.cost:.1f} m" if route.cost is not None else "—"),
        ("Walking distance", f"{route.walking_distance_m:.1f} m" if route.walking_distance_m is not None else "—"),
        ("Locations searched", str(route.nodes_explored)),
        ("Time", f"{route.time_ms:.3f} ms"),
        ("Max queue size", str(route.max_queue_size)),
        ("Memory", f"{route.memory_kib:.2f} KiB"),
    )
    for column, (label, value) in zip(
        [column for row in rows for column in row], values,
    ):
        column.metric(label, value)
    st.caption("Cost includes accessibility effort; it is never less than physical walking distance.")


def render_route_details(st, map_dict, route, cheapest_reference=None):
    if route.start == route.goal:
        st.info("You are already there.")
    elif route.found:
        step_count = len(build_directions(map_dict, route)) - 2
        qualifier = "step-free" if route.conditions.avoid_stairs else "with your selected needs"
        st.success(f"Route found: {step_count} steps, cost {route.cost:.1f} m, {qualifier}.")
    else:
        st.error("No route with these needs.")

    render_route_metrics(st, route)
    if route.check.passed:
        st.success("Accessibility check: meets your needs.")
    else:
        detail = "; ".join(route.check.violations)
        st.error(f"Accessibility check: does not meet your needs. {detail}")

    if route.algorithm == "greedy" and route.found:
        st.warning(route_mode_caveat(route, cheapest_reference))

    if route.found:
        directions = build_directions(map_dict, route)
        counts = Counter(step.edge_type for step in route.steps)
        st.caption(
            "Route uses: "
            + ", ".join(f"{counts.get(kind, 0)} {kind}" for kind in ("elevator", "ramp", "stairs", "flat"))
        )
        st.markdown("#### Directions")
        for index, step in enumerate(directions, 1):
            st.markdown(f"{index}. {step.text}")
            if step.kind == "travel":
                st.caption(
                    f"Walking {step.length_m:.0f} m · cost {step.cost:.1f} m · "
                    f"running total {step.running_total:.1f} m"
                )
        text = "\n".join(step.text for step in directions)
        st.download_button(
            "Download directions (.txt)", text, file_name="campus-directions.txt",
            mime="text/plain",
        )


def route_mode_caveat(route, cheapest_reference=None):
    caveat = "Quick Preview is a fast first guess and is not guaranteed to find the cheapest route."
    if cheapest_reference and cheapest_reference.found and cheapest_reference.cost:
        percentage = max(0.0, 100 * (route.cost - cheapest_reference.cost) / cheapest_reference.cost)
        return f"{caveat} The cheapest route costs {cheapest_reference.cost:.1f} m (+{percentage:.1f}%)."
    return caveat


def comparison_frame(results):
    rows = []
    cheapest = results["Verified Accessible"].cost
    ucs_path = results["Verified Accessible"].path
    for label, route in results.items():
        cost_delta = (
            100 * (route.cost - cheapest) / cheapest
            if route.cost is not None and cheapest
            else 0.0 if route.found else None
        )
        rows.append({
            "Mode": label,
            "Algorithm": route.algorithm.upper(),
            "Cost (m)": route.cost,
            "Walking (m)": route.walking_distance_m,
            "Locations searched": route.nodes_explored,
            "Time (ms)": route.time_ms,
            "Max queue size": route.max_queue_size,
            "Memory (KiB)": route.memory_kib,
            "Cost vs cheapest (%)": cost_delta,
            "Same route as UCS?": (
                "Yes" if route.found and route.path == ucs_path
                else "No" if route.found or results["Verified Accessible"].found
                else "No route"
            ),
        })
    return pd.DataFrame(rows)


def comparison_sentences(results):
    ucs_route = results["Verified Accessible"]
    astar_route = results["Get Directions"]
    greedy_route = results["Quick Preview"]
    sentences = []
    if ucs_route.found and astar_route.found and ucs_route.nodes_explored:
        fewer = 100 * (ucs_route.nodes_explored - astar_route.nodes_explored) / ucs_route.nodes_explored
        if math_isclose(ucs_route.cost, astar_route.cost):
            sentences.append(f"A* searched {fewer:.0f}% fewer locations than UCS for the same cost.")
    if ucs_route.found and greedy_route.found and ucs_route.cost:
        cost_more = 100 * (greedy_route.cost - ucs_route.cost) / ucs_route.cost
        if greedy_route.nodes_explored <= min(ucs_route.nodes_explored, astar_route.nodes_explored):
            sentences.append(
                f"Greedy searched the fewest locations; its route costs {cost_more:.0f}% more than UCS."
            )
        else:
            sentences.append(f"Greedy's route costs {cost_more:.0f}% more than UCS.")
    if not any(route.found for route in results.values()):
        sentences.append(
            "These needs block the selected destination for all three modes; "
            "the search counts show how many locations each reached."
        )
    return sentences


def math_isclose(first, second):
    if first is None or second is None:
        return first is second
    return abs(first - second) <= 1e-9 * max(1.0, abs(first), abs(second))
