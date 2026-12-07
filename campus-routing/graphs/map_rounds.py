"""Deterministic experiment round recipes and round maps."""

from dataclasses import dataclass
import hashlib
import random

from graphs.map_presets import (
    PRESET_IDS,
    PRESETS,
    count_spec,
    valid_type_mixes,
)


@dataclass(frozen=True)
class RoundAttributes:
    preset: str
    preset_id: int
    target_avg_degree: float
    stairs_pct: int
    ramps_pct: int
    elevators_pct: int
    flat_pct: int
    indoor_pct: float


def halton(index, base):
    if index < 1:
        raise ValueError("Halton index must be at least 1")
    fraction = 1.0
    result = 0.0
    while index:
        fraction /= base
        index, remainder = divmod(index, base)
        result += fraction * remainder
    return result


def _integer_shift(base_seed, preset_key, salt):
    digest = hashlib.sha256(f"{base_seed}:{preset_key}:{salt}".encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big")


def _sample_float(low, high, halton_value, shift):
    shifted = (halton_value + (shift % 1009) / 1009.0) % 1.0
    return low + (high - low) * shifted


def round_recipe(round_index, base_seed=42):
    if not isinstance(round_index, int) or isinstance(round_index, bool) or round_index < 1:
        raise ValueError("round_index must be a positive integer")
    if not isinstance(base_seed, int) or isinstance(base_seed, bool):
        raise ValueError("base_seed must be an integer")

    recipes = {}
    for preset_key, preset in PRESETS.items():
        mixes = valid_type_mixes(preset)
        mix_index = int(halton(round_index, 2) * len(mixes))
        mix_index = min(mix_index, len(mixes) - 1)
        mix = mixes[mix_index]

        shift = _integer_shift(base_seed, preset_key, f"round:{round_index}:degree")
        degree = _sample_float(preset.avg_degree[0], preset.avg_degree[1], halton(round_index, 3), shift)
        shift = _integer_shift(base_seed, preset_key, f"round:{round_index}:indoor")
        indoor = _sample_float(preset.indoor_pct[0], preset.indoor_pct[1], halton(round_index, 5), shift)

        recipes[preset_key] = RoundAttributes(
            preset=preset_key,
            preset_id=PRESET_IDS[preset_key],
            target_avg_degree=degree,
            stairs_pct=mix["stairs"],
            ramps_pct=mix["ramps"],
            elevators_pct=mix["elevators"],
            flat_pct=mix["flat"],
            indoor_pct=indoor,
        )
    return recipes


def round_seed(round_index, base_seed=42):
    digest = hashlib.sha256(f"{base_seed}:round:{round_index}".encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big")


def layout_seed(round_index, base_seed=42, n=None):
    digest = hashlib.sha256(
        f"{base_seed}:round:{round_index}:layout:n:{n}".encode("utf-8")
    ).digest()
    return int.from_bytes(digest[:8], "big")


def generate_round_map(preset, n, round_index, base_seed=42):
    if not isinstance(n, int) or isinstance(n, bool) or n < 20:
        raise ValueError("n must be an integer of at least 20")

    selected = PRESETS[preset]
    recipe = round_recipe(round_index, base_seed)[preset]
    percentages = {
        "flat": recipe.flat_pct,
        "stairs": recipe.stairs_pct,
        "ramps": recipe.ramps_pct,
        "elevators": recipe.elevators_pct,
    }
    n_edges, edge_counts, indoor_nodes = count_spec(
        n,
        recipe.target_avg_degree,
        percentages,
        recipe.indoor_pct,
    )

    graph_seed_digest = hashlib.sha256(
        f"{base_seed}:round:{round_index}:n:{n}:preset:{preset}".encode("utf-8")
    ).digest()
    graph_seed = int.from_bytes(graph_seed_digest[:8], "big")

    from graphs.map_presets import MapSpec
    spec = MapSpec(
        preset=preset,
        preset_id=recipe.preset_id,
        n=n,
        base_seed=base_seed,
        graph_seed=graph_seed,
        n_edges=n_edges,
        edge_counts=edge_counts,
        indoor_nodes=indoor_nodes,
        target_avg_degree=recipe.target_avg_degree,
    )

    from graphs.map_generator import generate_map_from_spec
    map_dict = generate_map_from_spec(spec, selected, layout_seed(round_index, base_seed, n))
    meta = map_dict["meta"]
    meta["round"] = round_index
    meta["round_seed"] = round_seed(round_index, base_seed)
    meta["layout_seed"] = layout_seed(round_index, base_seed, n)
    meta["start_goal_distance_m"] = __import__("math").hypot(
        map_dict["coordinates"][meta["start"]][0] - map_dict["coordinates"][meta["goal"]][0],
        map_dict["coordinates"][meta["start"]][1] - map_dict["coordinates"][meta["goal"]][1],
    ) * 15
    meta["attributes"] = {
        "target_avg_degree": recipe.target_avg_degree,
        "stairs_pct": recipe.stairs_pct,
        "ramps_pct": recipe.ramps_pct,
        "elevators_pct": recipe.elevators_pct,
        "flat_pct": recipe.flat_pct,
        "indoor_pct": recipe.indoor_pct,
    }
    meta["schema_version"] = 2
    return map_dict
