"""Plotly campus map figures with grouped traces and text-rich hover."""

from collections import defaultdict, deque
import math

import plotly.graph_objects as go

from graphs.map_presets import UNIT_M
from navigation.conditions import Conditions, edge_allowed
from navigation.geometry import convex_hull
from app import theme


def _edges(map_dict):
    graph = map_dict["graph"]
    emitted = set()
    for source, outgoing in graph.items():
        for edge in outgoing:
            target = edge["to"]
            reverse = any(
                candidate.get("to") == source
                and all(candidate.get(key) == edge.get(key) for key in ("type", "cost", "environment"))
                for candidate in graph.get(target, [])
            )
            pair = tuple(sorted((source, target))) if reverse else (source, target)
            identity = (pair, edge.get("type", "flat"), edge.get("environment", "outdoor"), edge.get("cost"))
            if identity in emitted:
                continue
            emitted.add(identity)
            yield source, target, edge, not reverse


def _indoor_hulls(map_dict):
    graph = map_dict["graph"]
    coordinates = map_dict["coordinates"]
    adjacency = defaultdict(set)
    indoor_nodes = set(map_dict.get("meta", {}).get("indoor_nodes", []))
    for source, target, edge, _ in _edges(map_dict):
        if edge.get("environment") == "indoor":
            adjacency[source].add(target)
            adjacency[target].add(source)
            indoor_nodes.update((source, target))
    components = []
    remaining = set(indoor_nodes)
    while remaining:
        start = remaining.pop()
        component = {start}
        pending = deque([start])
        while pending:
            current = pending.popleft()
            for neighbor in adjacency[current] & remaining:
                remaining.remove(neighbor)
                component.add(neighbor)
                pending.append(neighbor)
        if len(component) >= 3:
            hull = convex_hull([coordinates[node] for node in component])
            if len(hull) >= 3:
                components.append(hull)
    return components


def _line_coordinates(map_dict, steps):
    xs, ys = [], []
    for step in steps:
        x1, y1 = map_dict["coordinates"][step.source]
        x2, y2 = map_dict["coordinates"][step.target]
        xs.extend((x1, x2, None))
        ys.extend((y1, y2, None))
    return xs, ys


def _path_coordinates(map_dict, path):
    xs, ys = [], []
    for node in path:
        x, y = map_dict["coordinates"][node]
        xs.append(x)
        ys.append(y)
    return xs, ys


def map_figure(
    map_dict,
    route=None,
    explored=None,
    replay_step=None,
    detour=None,
    conditions=None,
    trace=None,
    show_explored=True,
    unreachable=None,
):
    conditions = conditions or Conditions()
    graph = map_dict["graph"]
    coordinates = map_dict["coordinates"]
    names = map_dict.get("location_names", {})
    meta = map_dict.get("meta", {})
    nodes = list(graph)
    selected_start = route.start if route else meta.get("start", nodes[0])
    selected_goal = route.goal if route else meta.get("goal", nodes[-1])
    target = selected_goal
    expanded = list(explored if explored is not None else (trace.expanded if trace else []))
    edge_groups = {
        (edge_type, environment): {"x": [], "y": []}
        for edge_type in theme.EDGE_COLORS
        for environment in ("indoor", "outdoor")
    }
    hover_x, hover_y, hover_text = [], [], []
    blocked_x, blocked_y = [], []
    annotations = []

    fig = go.Figure()
    for hull in _indoor_hulls(map_dict):
        closed = hull + [hull[0]]
        fig.add_shape(
            type="path",
            path="M " + " L ".join(f"{x},{y}" for x, y in closed) + " Z",
            fillcolor=theme.BUILDING_FILL,
            line={"color": theme.BUILDING_LINE, "width": 1},
            layer="below",
        )

    for source, target_node, edge, one_way in _edges(map_dict):
        edge_type = edge.get("type", "flat")
        if edge_type not in edge_groups:
            edge_type = "flat"
        x1, y1 = coordinates[source]
        x2, y2 = coordinates[target_node]
        blocked = not edge_allowed(edge, conditions)
        environment = edge.get("environment", "outdoor")
        if environment not in {"indoor", "outdoor"}:
            environment = "outdoor"
        group = edge_groups[(edge_type, environment)]
        group["x"].extend((x1, x2, None))
        group["y"].extend((y1, y2, None))
        midpoint_x, midpoint_y = (x1 + x2) / 2, (y1 + y2) / 2
        distance_m = math.hypot(x2 - x1, y2 - y1) * UNIT_M
        hover_x.append(midpoint_x)
        hover_y.append(midpoint_y)
        hover_text.append(
            f"{theme.EDGE_LABELS[edge_type]}<br>{environment.title()}"
            f"<br>Walking distance: {distance_m:.1f} m"
            f"<br>Route cost: {edge['cost']:.1f} m"
        )
        if blocked:
            blocked_x.append(midpoint_x)
            blocked_y.append(midpoint_y)
        if one_way:
            annotations.append({
                "x": x2, "y": y2, "ax": x1, "ay": y1,
                "xref": "x", "yref": "y", "axref": "x", "ayref": "y",
                "showarrow": True, "arrowhead": 2, "arrowsize": 1,
                "arrowwidth": 1, "arrowcolor": theme.MUTED_TEXT,
            })

    for edge_type in ("stairs", "ramp", "elevator", "flat"):
        for environment in ("indoor", "outdoor"):
            group = edge_groups[(edge_type, environment)]
            forbidden = (
                conditions.avoid_stairs and edge_type == "stairs"
            ) or (conditions.indoor_only and environment == "outdoor")
            dash = (
                "dot" if conditions.indoor_only and environment == "outdoor"
                else theme.EDGE_DASHES[edge_type]
            )
            fig.add_trace(go.Scatter(
                x=group["x"], y=group["y"], mode="lines",
                name=theme.EDGE_LABELS[edge_type],
                legendgroup=edge_type,
                meta={"environment": environment},
                showlegend=environment == "outdoor",
                line={"color": theme.EDGE_COLORS[edge_type], "width": 1.5, "dash": dash},
                opacity=0.16 if forbidden else 0.72,
                hoverinfo="skip",
            ))

    fig.add_trace(go.Scatter(
        x=hover_x, y=hover_y, mode="markers", name="Path details",
        marker={"size": 13, "color": "rgba(0,0,0,0.01)"},
        text=hover_text, hovertemplate="%{text}<extra></extra>", showlegend=False,
    ))

    order = {node: index + 1 for index, node in enumerate(expanded)}
    trace_costs = trace.g_costs if trace else {}
    include_g_cost = route is not None and route.algorithm in {"ucs", "astar"}
    node_x, node_y, node_text, node_custom = [], [], [], []
    for node in nodes:
        x, y = coordinates[node]
        node_x.append(x)
        node_y.append(y)
        heuristic = math.hypot(x - coordinates[target][0], y - coordinates[target][1]) * UNIT_M
        g_value = trace_costs.get(node)
        node_text.append(names.get(node, node))
        node_custom.append((names.get(node, node), order.get(node), heuristic, g_value))
    labels = [names.get(node, node) if len(nodes) <= 40 else "" for node in nodes]
    fig.add_trace(go.Scatter(
        x=node_x, y=node_y, mode="markers+text" if len(nodes) <= 200 else "markers",
        text=labels, textposition="top center", name="Campus locations",
        marker={"size": 9, "color": theme.FLAT, "line": {"color": theme.PANEL_BACKGROUND, "width": 1}},
        customdata=node_custom,
        hovertemplate=(
            "<b>%{customdata[0]}</b><br>Search order: %{customdata[1]}"
            "<br>h(n): %{customdata[2]:.1f} m"
            + ("<br>g(n): %{customdata[3]:.1f} m" if include_g_cost else "")
            + "<extra></extra>"
        ),
    ))

    for node, color, symbol, label in (
        (selected_start, theme.START, "circle", "S · Start"),
        (selected_goal, theme.GOAL, "star", "G · Destination"),
    ):
        x, y = coordinates[node]
        fig.add_trace(go.Scatter(
            x=[x], y=[y], mode="markers+text", text=[label if len(nodes) <= 200 else ""],
            textposition="bottom center", name=label,
            marker={"size": 15, "color": color, "symbol": symbol, "line": {"color": theme.PANEL_BACKGROUND, "width": 2}},
            hovertext=names.get(node, node), hovertemplate="%{hovertext}<extra></extra>",
        ))

    visible_explored = expanded if show_explored else []
    fig.add_trace(_node_set_trace(map_dict, visible_explored, "Explored locations", theme.EXPLORED, "circle"))
    if replay_step is not None and trace:
        step = max(0, min(int(replay_step), len(trace.expanded)))
        current_nodes = trace.expanded[:step]
        waiting = {trace.expanded[0]} if step == 0 and trace.expanded else set(trace.waiting_after[step - 1]) if step else set()
        current = trace.expanded[step - 1] if step else None
        fig.data[-1].visible = False
        expanded_trace = _node_set_trace(
            map_dict, current_nodes if show_explored else [], "Expanded so far",
            theme.EXPLORED, "circle",
        )
        waiting_trace = _node_set_trace(
            map_dict, sorted(waiting), "Waiting locations", theme.WAITING, "circle-open",
        )
        current_trace = _node_set_trace(
            map_dict, [current] if current else [], "Current location", theme.GOAL,
            "circle", size=17,
        )
        if current:
            index = step
            annotations.append({"x": coordinates[current][0], "y": coordinates[current][1], "text": f"Step {index}: {names.get(current, current)}", "showarrow": True, "arrowhead": 2, "ax": 0, "ay": -28, "font": {"color": theme.BODY_TEXT}})
    else:
        expanded_trace = _node_set_trace(
            map_dict, [], "Expanded so far", theme.EXPLORED, "circle",
        )
        expanded_trace.visible = False
        waiting_trace = _node_set_trace(
            map_dict, [], "Waiting locations", theme.WAITING, "circle-open",
        )
        current_trace = _node_set_trace(
            map_dict, [], "Current location", theme.GOAL, "circle", size=17,
        )
    fig.add_trace(expanded_trace)
    fig.add_trace(waiting_trace)
    fig.add_trace(current_trace)

    blocked_names = []
    if detour and detour.unrestricted.found:
        x_values, y_values = _line_coordinates(map_dict, detour.unrestricted.steps)
        fig.add_trace(go.Scatter(
            x=x_values, y=y_values, mode="lines", name="Unrestricted route",
            line={"color": theme.MUTED_TEXT, "width": 5, "dash": "dash"},
            hoverinfo="skip",
        ))
        blocked_names = [step for step in detour.avoided]
        blocked_x.extend((coordinates[step.source][0] + coordinates[step.target][0]) / 2 for step in blocked_names)
        blocked_y.extend((coordinates[step.source][1] + coordinates[step.target][1]) / 2 for step in blocked_names)
    fig.add_trace(go.Scatter(
        x=blocked_x, y=blocked_y, mode="markers", name="Blocked by your needs",
        marker={"symbol": "x", "size": 11, "color": theme.BLOCKED, "line": {"width": 2}},
        hovertemplate="Unavailable with these needs<extra></extra>",
    ))

    route_steps = route.steps if route and route.found else []
    route_x, route_y = _line_coordinates(map_dict, route_steps)
    fig.add_trace(go.Scatter(
        x=route_x, y=route_y, mode="lines", name="Route outline",
        line={"color": theme.BODY_TEXT, "width": 10}, hoverinfo="skip",
    ))
    fig.add_trace(go.Scatter(
        x=route_x, y=route_y, mode="lines", name="Chosen route",
        line={"color": theme.ROUTE, "width": 6}, hoverinfo="skip",
    ))
    route_label_x, route_label_y, route_labels = [], [], []
    if len(nodes) <= 30:
        for index, step in enumerate(route_steps, 1):
            route_label_x.append((coordinates[step.source][0] + coordinates[step.target][0]) / 2)
            route_label_y.append((coordinates[step.source][1] + coordinates[step.target][1]) / 2)
            route_labels.append(f"{index} · {step.length_m:.0f} m")
    fig.add_trace(go.Scatter(
        x=route_label_x, y=route_label_y, mode="markers+text", name="Route distances",
        marker={"size": 7, "color": theme.ROUTE}, text=route_labels,
        textposition="top center", hoverinfo="skip", showlegend=False,
    ))
    unreachable = list(unreachable or [])
    fig.add_trace(_node_set_trace(map_dict, unreachable, "Unreachable with these needs", theme.MUTED_TEXT, "x", size=10))

    fig.update_layout(
        template="plotly_white",
        paper_bgcolor=theme.MAP_BACKGROUND,
        plot_bgcolor=theme.MAP_BACKGROUND,
        font={"color": theme.BODY_TEXT},
        margin={"l": 8, "r": 8, "t": 32, "b": 8},
        legend={"orientation": "h", "yanchor": "bottom", "y": 1.02, "x": 0},
        hovermode="closest",
        annotations=annotations,
        xaxis={"visible": False, "scaleanchor": "y", "scaleratio": 1, "showgrid": False, "zeroline": False},
        yaxis={"visible": False, "showgrid": False, "zeroline": False},
        showlegend=True,
    )
    return fig


def _node_set_trace(map_dict, nodes, name, color, symbol, size=11):
    nodes = [node for node in nodes if node in map_dict["coordinates"]]
    return go.Scatter(
        x=[map_dict["coordinates"][node][0] for node in nodes],
        y=[map_dict["coordinates"][node][1] for node in nodes],
        mode="markers", name=name,
        marker={"size": size, "color": color, "symbol": symbol, "line": {"color": theme.PANEL_BACKGROUND, "width": 1}},
        text=[map_dict.get("location_names", {}).get(node, node) for node in nodes],
        hovertemplate="%{text}<extra></extra>",
    )


def compare_figures(map_dict, results, traces=None, conditions=None):
    traces = traces or {}
    return {
        mode: map_figure(
            map_dict,
            route=route,
            trace=traces.get(mode),
            conditions=conditions,
        )
        for mode, route in results.items()
    }