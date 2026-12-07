"""Streamlit shell for the accessibility-aware campus navigator."""

import random
import inspect
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import streamlit as st

from app import theme
from app.figures import compare_figures, map_figure
from app.panels import comparison_frame, comparison_sentences, map_summary, render_route_details
from graphs.map_generator import generate_map
from graphs.map_presets import PRESETS
from graphs.map_stats import measure_map
from navigation import Conditions, MODES, plan_route
from navigation.compare import accessibility_detour, compare_modes
from navigation.reachability import reachable_from
from navigation.sample_map import sample_map
from navigation.trace import trace_search


PURPOSES = {
    "balanced_campus": "Balanced network for the baseline experiment.",
    "open_quad": "Mostly open paths with very low route-cost variation.",
    "stair_heavy": "A multi-level campus where stairs are common.",
    "accessibility": "Step-free options with ramps and elevators.",
    "sparse_corridors": "Indoor-heavy, sparse connected walkways.",
    "dense_web": "A dense network with many route choices.",
}


def _stretch_options(function):
    return {"width": "stretch"} if "width" in inspect.signature(function).parameters else {"use_container_width": True}


def _show_plot(container, figure, key):
    options = _stretch_options(st.plotly_chart)
    container.plotly_chart(
        figure,
        config={"displayModeBar": False},
        key=key,
        **options,
    )


@st.cache_data(show_spinner=False)
def _generated_map(preset, size, seed):
    if size >= 20:
        return generate_map(preset, size, seed)
    base = generate_map(preset, 20, seed)
    selected = []
    seen = set()
    pending = [base["meta"]["start"]]
    while pending and len(selected) < size:
        node = pending.pop(0)
        if node in seen:
            continue
        seen.add(node)
        selected.append(node)
        pending.extend(edge["to"] for edge in base["graph"].get(node, []))
    selected_set = set(selected)
    result = {
        "graph": {
            node: [edge.copy() for edge in base["graph"][node] if edge["to"] in selected_set]
            for node in selected
        },
        "coordinates": {node: base["coordinates"][node] for node in selected},
        "location_names": {node: base["location_names"][node] for node in selected},
        "meta": dict(base["meta"]),
    }
    start = base["meta"]["start"]
    goal = max(
        (node for node in selected if node != start),
        key=lambda node: (
            (result["coordinates"][node][0] - result["coordinates"][start][0]) ** 2
            + (result["coordinates"][node][1] - result["coordinates"][start][1]) ** 2
        ),
    )
    result["location_names"][goal] = "Gym"
    result["meta"].update({"n": len(selected), "start": start, "goal": goal})
    result["meta"].pop("spec", None)
    result["meta"]["indoor_nodes"] = [
        node for node in base["meta"]["indoor_nodes"] if node in selected_set
    ]
    result["meta"]["stats"] = measure_map(result)
    return result


@st.cache_data(show_spinner=False)
def _proposal_map():
    return sample_map()


def _new_random_seed():
    st.session_state["campus_seed"] = random.SystemRandom().randint(0, 999999)
    st.session_state["map_source"] = "Generated campus"


def _swap_pair():
    first = st.session_state.get("route_start")
    second = st.session_state.get("route_goal")
    if first is not None and second is not None:
        st.session_state["route_start"], st.session_state["route_goal"] = second, first


def _random_pair(map_dict, conditions):
    graph = map_dict["graph"]
    pairs = [
        (start, goal)
        for start in graph
        for goal in reachable_from(map_dict, start, conditions)
        if start != goal
    ]
    if pairs:
        return random.SystemRandom().choice(pairs)
    node = next(iter(graph))
    return node, node


def _progress_strip(stage):
    labels = ("Build campus", "Generated map", "Start and destination", "Search", "Route")
    bits = []
    for index, label in enumerate(labels):
        state = "complete" if index < stage else "current" if index == stage else "pending"
        bits.append(f'<span class="nav-step {state}">{index + 1}. {label}</span>')
    st.markdown('<div class="nav-progress">' + "<span class='nav-separator'>›</span>".join(bits) + "</div>", unsafe_allow_html=True)


def _apply_style():
    st.markdown(
        f"""<style>
        :root {{ --map-bg: {theme.MAP_BACKGROUND}; --body: {theme.BODY_TEXT}; --route: {theme.ROUTE}; --muted: {theme.MUTED_TEXT}; --border: {theme.UI_BORDER}; --primary-color: {theme.ROUTE}; }}
        .stApp {{ background: linear-gradient(180deg, {theme.MAP_BACKGROUND} 0%, {theme.MAP_BACKGROUND_ALT} 48%, {theme.MAP_BACKGROUND} 100%); color: var(--body); }}
        [data-testid="stSidebar"] {{ background: {theme.PANEL_BACKGROUND}; border-right: 1px solid var(--border); }}
        .nav-progress {{ display:flex; flex-wrap:wrap; gap:.35rem; align-items:center; padding:.7rem 0 1.1rem; color:var(--muted); }}
        .nav-step {{ padding:.35rem .55rem; border-bottom:2px solid var(--border); }}
        .nav-step.complete {{ color:{theme.START}; border-color:{theme.START}; }}
        .nav-step.current {{ color:var(--body); border-color:var(--route); font-weight:650; }}
        .nav-separator {{ color:var(--muted); }}
        .app-eyebrow {{ color:{theme.RAMP}; font-weight:650; text-transform:uppercase; font-size:.8rem; }}
        input[type="checkbox"], input[type="radio"], input[type="range"] {{ accent-color:var(--route); }}
        div[data-testid="stMetric"] {{ background:{theme.PANEL_BACKGROUND}; border-left:3px solid {theme.ELEVATOR}; padding:.65rem .8rem; }}
        </style>""",
        unsafe_allow_html=True,
    )


def _sidebar(map_dict):
    st.sidebar.markdown("### Step 1 · Build the campus")
    with st.sidebar.form("campus_form"):
        map_source = st.radio(
            "Map source", ("Generated campus", "Proposal example map"),
            key="map_source",
        )
        preset = st.selectbox(
            "Campus preset", tuple(PRESETS),
            format_func=lambda key: key.replace("_", " ").title(),
            key="campus_preset",
            disabled=map_source == "Proposal example map",
        )
        st.caption(PURPOSES[preset])
        size = st.slider("Number of locations", 10, 400, 40, step=10, key="campus_size", disabled=map_source == "Proposal example map")
        seed = st.number_input("Map seed", min_value=0, max_value=999999, value=42, step=1, key="campus_seed", disabled=map_source == "Proposal example map")
        if size > 200:
            st.caption("Labels are hidden on maps with more than 200 locations.")
        generate_clicked = st.form_submit_button("Generate campus", type="primary")
        random_clicked = st.form_submit_button("New random campus", on_click=_new_random_seed)
    if generate_clicked or random_clicked:
        selected_source = st.session_state.get("map_source", map_source)
        if selected_source == "Proposal example map":
            st.session_state["map_data"] = _proposal_map()
        else:
            st.session_state["map_data"] = _generated_map(
                st.session_state.get("campus_preset", preset),
                int(st.session_state.get("campus_size", size)),
                int(st.session_state.get("campus_seed", seed)),
            )
    if map_dict["meta"].get("environment_metadata") is False:
        st.sidebar.info("This proposal map has no indoor/outdoor data; its paths are treated as outdoor.")
    st.sidebar.caption(map_summary(map_dict))

    st.sidebar.markdown("### Step 2 · Plan your route")
    avoid_stairs = st.sidebar.checkbox("Step-free (no stairs)", key="avoid_stairs")
    indoor_only = st.sidebar.checkbox("Poor weather (indoor routes only)", key="indoor_only")
    conditions = Conditions(avoid_stairs=avoid_stairs, indoor_only=indoor_only)
    mode = st.sidebar.radio(
        "Mode", tuple(MODES), index=1, key="route_mode",
        format_func=lambda label: f"{label} — {MODES[label].description}",
    )

    nodes = list(map_dict["graph"])
    if st.session_state.get("route_start") not in nodes:
        st.session_state["route_start"] = map_dict["meta"]["start"]
    if st.session_state.get("route_goal") not in nodes:
        st.session_state["route_goal"] = map_dict["meta"]["goal"]
    button_columns = st.sidebar.columns(2)
    button_columns[0].button("Swap start and destination", on_click=_swap_pair, **_stretch_options(button_columns[0].button))
    if button_columns[1].button("Random pair", **_stretch_options(button_columns[1].button)):
        first, second = _random_pair(map_dict, conditions)
        st.session_state["route_start"] = first
        st.session_state["route_goal"] = second

    reachable = reachable_from(map_dict, st.session_state["route_start"], conditions)
    def format_node(node):
        label = map_dict["location_names"].get(node, node)
        if node not in reachable:
            return f"{label} (not reachable with your needs)"
        return label

    start = st.sidebar.selectbox(
        "Start", nodes, key="route_start",
        format_func=lambda node: map_dict["location_names"].get(node, node),
    )
    reachable = reachable_from(map_dict, start, conditions)
    goal = st.sidebar.selectbox("Destination", nodes, key="route_goal", format_func=format_node)
    st.sidebar.caption(MODES[mode].description)
    if size > 200 and map_dict["meta"]["preset"] != "proposal_example":
        st.sidebar.caption("Large map: location labels are hidden to keep the map readable.")
    return start, goal, mode, conditions, reachable


def _reason_no_route(map_dict, start, goal, conditions):
    reachable = reachable_from(map_dict, start, conditions)
    if conditions.indoor_only:
        indoor_pct = map_dict["meta"]["stats"]["indoor_pct"]
        return (
            f"Only {indoor_pct:.0f}% of this campus is marked indoors, and the selected "
            f"locations may not share an indoor connection. You can reach "
            f"{len(reachable)} of {len(map_dict['graph'])} locations with these needs. "
            "Try turning off ‘Poor weather’ or choose a destination in the reachable set."
        )
    return (
        f"You can reach {len(reachable)} of {len(map_dict['graph'])} locations from the "
        f"selected start with these needs. Try another destination or relax a restriction."
    )


def _comparison_tab(map_dict, start, goal, conditions):
    results = compare_modes(map_dict, start, goal, conditions)
    traces = {label: trace_search(map_dict, start, goal, label, conditions) for label in MODES}
    figures = compare_figures(map_dict, results, traces, conditions)
    columns = st.columns(3)
    for column, label in zip(columns, MODES):
        route = results[label]
        title_cost = f"{route.cost:.1f} m" if route.cost is not None else "No route"
        column.markdown(f"**{label}: {title_cost}, {route.nodes_explored} searched**")
        _show_plot(column, figures[label], f"compare-{label}")
    st.dataframe(comparison_frame(results), hide_index=True, **_stretch_options(st.dataframe))
    for sentence in comparison_sentences(results):
        st.write(sentence)
    results_link = Path(__file__).resolve().parents[1] / "results" / "summary.csv"
    if results_link.exists():
        st.caption(f"Full experiment results: {results_link}")


def _how_it_searched():
    descriptions = {
        "Quick Preview": "Greedy chooses the next location with the smallest h(n). It is fast, but does not guarantee the cheapest route.",
        "Get Directions": "A* chooses the lowest f(n) = g(n) + h(n). With the straight-line heuristic, it finds a cheapest route.",
        "Verified Accessible": "UCS chooses the lowest accumulated g(n). With non-negative edge costs, it finds the cheapest allowed route.",
    }
    for label, description in descriptions.items():
        st.markdown(f"**{label}**  \n{description}")
    st.latex(r"h(n) = 15\sqrt{(x_g-x_n)^2 + (y_g-y_n)^2}\;\text{metres}")
    st.caption("One coordinate unit represents 15 metres. A* includes its safe-scale edge scan in the measured runtime.")


def main():
    st.set_page_config(page_title="Campus Navigator", page_icon="⌖", layout="wide")
    _apply_style()
    st.markdown('<div class="app-eyebrow">Accessibility-aware campus routing</div>', unsafe_allow_html=True)
    st.title("Campus Navigator")
    st.write("Choose a destination and get a route shaped around your needs.")

    if "map_data" not in st.session_state:
        st.session_state["map_data"] = _generated_map("balanced_campus", 40, 42)
    map_dict = st.session_state["map_data"]
    start, goal, mode, conditions, reachable = _sidebar(map_dict)
    _progress_strip(4)

    route = plan_route(map_dict, start, goal, mode, conditions)
    trace = trace_search(map_dict, start, goal, mode, conditions)
    cheapest_reference = (
        plan_route(map_dict, start, goal, "Verified Accessible", conditions)
        if route.algorithm == "greedy" and route.found
        else None
    )
    detour = accessibility_detour(map_dict, start, goal, conditions)
    tabs = st.tabs(("Route", "Compare algorithms", "How it searched"))
    with tabs[0]:
        if map_dict["meta"].get("environment_metadata") is False and conditions.indoor_only:
            st.info("This proposal map has no indoor/outdoor data, so indoor-only routing has no eligible paths.")
        if not route.found and start != goal:
            st.warning(_reason_no_route(map_dict, start, goal, conditions))
        max_step = len(trace.expanded)
        st.session_state["replay_max"] = max_step
        if "replay_step" not in st.session_state or st.session_state["replay_step"] > max_step:
            st.session_state["replay_step"] = max_step
        replay_step = st.session_state["replay_step"]
        show_explored = st.session_state.get("show_explored", True)
        left, right = st.columns((1.55, 1))
        with left:
            if len(map_dict["graph"]) > 200:
                st.caption("Labels are hidden on maps above 200 locations. Hover a location for its name and search details.")
            figure = map_figure(
                map_dict, route=route, trace=trace, conditions=conditions,
                unreachable=set(map_dict["graph"]) - reachable,
                replay_step=replay_step,
                show_explored=show_explored,
            )
            _show_plot(st, figure, "route-map")
            st.caption(map_summary(map_dict))
            st.toggle("Show explored locations", value=True, key="show_explored")
            previous, slider, next_button = st.columns((1, 5, 1))
            previous.button(
                "Previous", disabled=st.session_state["replay_step"] <= 0,
                on_click=lambda: st.session_state.update(replay_step=max(0, st.session_state["replay_step"] - 1)),
                **_stretch_options(previous.button),
            )
            next_button.button(
                "Next", disabled=st.session_state["replay_step"] >= max_step,
                on_click=lambda: st.session_state.update(replay_step=min(st.session_state["replay_max"], st.session_state["replay_step"] + 1)),
                **_stretch_options(next_button.button),
            )
            replay_step = slider.slider("Search step", 0, max_step, key="replay_step", format="%d")
            if replay_step:
                current = trace.expanded[replay_step - 1]
                g_cost = trace.g_costs.get(current)
                cost_text = f" Cost so far: {g_cost:.1f} m." if g_cost is not None else ""
                st.caption(f"Step {replay_step}: expanded {map_dict['location_names'].get(current, current)}.{cost_text}")
            with st.expander("Search log (text)"):
                for index, node in enumerate(trace.expanded, 1):
                    g_value = trace.g_costs.get(node)
                    g_text = f" · g(n) {g_value:.1f} m" if g_value is not None else ""
                    st.write(f"{index}. {map_dict['location_names'].get(node, node)}{g_text}")
        with right:
            render_route_details(st, map_dict, route, cheapest_reference)
            st.caption(detour.message)
            if not route.found and start != goal:
                st.caption("Pick another destination from the list; unreachable destinations are marked there and on the map.")
            with st.expander("What did my needs change?"):
                st.write(detour.message)
                if detour.restricted.found:
                    detour_trace = trace_search(map_dict, start, goal, "Verified Accessible", conditions)
                    _show_plot(
                        st,
                        map_figure(map_dict, route=detour.restricted, trace=detour_trace, detour=detour, conditions=conditions),
                        "detour-map",
                    )
                if detour.avoided:
                    counts = Counter(edge.edge_type for edge in detour.avoided)
                    st.caption("Avoided: " + ", ".join(f"{count} {kind}" for kind, count in counts.items()))
    with tabs[1]:
        _comparison_tab(map_dict, start, goal, conditions)
    with tabs[2]:
        _how_it_searched()


if __name__ == "__main__":
    main()