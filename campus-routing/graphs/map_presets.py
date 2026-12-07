"""Preset definitions and deterministic map specifications."""

from dataclasses import asdict, dataclass, field
import hashlib
import itertools
import math
import random


UNIT_M = 15

PRESET_IDS = {
    "balanced_campus": 1,
    "open_quad": 2,
    "stair_heavy": 3,
    "accessibility": 4,
    "sparse_corridors": 5,
    "dense_web": 6,
}

TYPE_ORDER = ("flat", "stairs", "ramps", "elevators")

WEIGHT_MODEL = {
    "flat": {"mult": (1.04, 1.10), "noise": 0.015, "fee": (0.0, 0.0)},
    "stairs": {"mult": (2.0, 3.0), "noise": 0.10, "fee": (0.0, 0.0)},
    "ramp": {"mult": (1.25, 1.60), "noise": 0.06, "fee": (0.0, 0.0)},
    "elevator": {"mult": (1.70, 2.40), "noise": 0.08, "fee": (0.0, 0.0)},
}

CV_BANDS = {
    "very_low": (0.0, 0.06),
    "low": (0.06, 0.12),
    "moderate_high": (0.12, 0.22),
    "moderate": (0.22, 0.38),
    "high": (0.38, math.inf),
}


@dataclass(frozen=True)
class Preset:
    key: str
    type_pct: dict
    indoor_pct: tuple
    avg_degree: tuple
    expected_cv_band: str
    weight_overrides: dict = field(default_factory=dict)


PRESETS = {
    "balanced_campus": Preset(
        "balanced_campus",
        {"flat": (55, 65), "stairs": (15, 20), "ramps": (10, 15), "elevators": (5, 10)},
        (40, 60), (3.0, 4.0), "moderate",
        {
            "stairs": {"mult": (1.8, 2.4), "noise": 0.08},
            "ramps": {"mult": (1.2, 1.5), "noise": 0.05},
            "elevators": {"mult": (1.4, 1.9), "noise": 0.06},
        },
    ),
    "open_quad": Preset(
        "open_quad",
        {"flat": (90, 100), "stairs": (0, 3), "ramps": (0, 5), "elevators": (0, 0)},
        (0, 15), (3.0, 5.0), "very_low",
        {
            "stairs": {"mult": (1.12, 1.28), "noise": 0.015},
            "ramps": {"mult": (1.05, 1.15), "noise": 0.015},
        },
    ),
    "stair_heavy": Preset(
        "stair_heavy",
        {"flat": (35, 45), "stairs": (40, 55), "ramps": (0, 5), "elevators": (5, 10)},
        (60, 80), (3.0, 4.0), "high",
        {"stairs": {"mult": (2.5, 4.0), "noise": 0.12}},
    ),
    "accessibility": Preset(
        "accessibility",
        {"flat": (45, 55), "stairs": (0, 0), "ramps": (25, 35), "elevators": (15, 25)},
        (40, 60), (3.0, 4.0), "moderate_high",
        {
            "ramps": {"mult": (1.2, 1.5), "noise": 0.05},
            "elevators": {"mult": (1.45, 1.95), "noise": 0.07},
        },
    ),
    "sparse_corridors": Preset(
        "sparse_corridors",
        {"flat": (70, 80), "stairs": (10, 20), "ramps": (0, 5), "elevators": (5, 10)},
        (80, 100), (2.0, 2.5), "moderate",
        {
            "stairs": {"mult": (1.8, 2.5), "noise": 0.07},
            "elevators": {"mult": (1.45, 2.0), "noise": 0.06},
        },
    ),
    "dense_web": Preset(
        "dense_web",
        {"flat": (70, 80), "stairs": (5, 10), "ramps": (5, 10), "elevators": (0, 5)},
        (20, 40), (5.0, 7.0), "low",
        {
            "stairs": {"mult": (1.3, 1.6), "noise": 0.025},
            "ramps": {"mult": (1.1, 1.22), "noise": 0.02},
            "elevators": {"mult": (1.3, 1.55), "noise": 0.025},
        },
    ),
}


@dataclass(frozen=True)
class MapSpec:
    preset: str
    preset_id: int
    n: int
    base_seed: int
    graph_seed: int
    n_edges: int
    edge_counts: dict
    indoor_nodes: int
    target_avg_degree: float

    def to_dict(self):
        return asdict(self)


def _resolve_preset(preset):
    if isinstance(preset, Preset):
        return preset
    try:
        return PRESETS[preset]
    except (KeyError, TypeError):
        raise ValueError(f"Unknown map preset: {preset!r}") from None


def valid_type_mixes(selected):
    selected = _resolve_preset(selected)
    return [
        dict(zip(TYPE_ORDER, values))
        for values in itertools.product(*(
            range(selected.type_pct[key][0], selected.type_pct[key][1] + 1)
            for key in TYPE_ORDER
        ))
        if sum(values) == 100
    ]


def count_spec(n, target_avg_degree, percentages, indoor_pct):
    n_edges = max(n - 1, round(target_avg_degree * n / 2))
    exact_counts = {key: n_edges * percentages[key] / 100 for key in TYPE_ORDER}
    edge_counts = {key: math.floor(value) for key, value in exact_counts.items()}
    remainder = n_edges - sum(edge_counts.values())
    remainder_order = sorted(
        TYPE_ORDER,
        key=lambda key: exact_counts[key] - edge_counts[key],
        reverse=True,
    )
    for key in remainder_order[:remainder]:
        edge_counts[key] += 1
    return n_edges, edge_counts, round(n * indoor_pct / 100)


def make_spec(preset, n, base_seed=42):
    if not isinstance(n, int) or isinstance(n, bool) or n < 20:
        raise ValueError("n must be an integer of at least 20")
    if not isinstance(base_seed, int) or isinstance(base_seed, bool):
        raise ValueError("base_seed must be an integer")

    selected = _resolve_preset(preset)
    if selected.expected_cv_band not in CV_BANDS:
        raise ValueError("expected_cv_band must name a defined CV band")

    seed_material = f"{selected.key}:{base_seed}:{n}".encode("utf-8")
    graph_seed = int.from_bytes(hashlib.sha256(seed_material).digest()[:8], "big")
    rng = random.Random(f"{graph_seed}:spec")

    valid_mix = valid_type_mixes(selected)
    if not valid_mix:
        raise ValueError(f"Preset {selected.key!r} has no type mix totaling 100%")

    percentages = rng.choice(valid_mix)
    target_avg_degree = rng.uniform(*selected.avg_degree)
    indoor_pct = rng.uniform(*selected.indoor_pct)
    n_edges, edge_counts, indoor_nodes = count_spec(
        n, target_avg_degree, percentages, indoor_pct,
    )
    return MapSpec(
        preset=selected.key,
        preset_id=PRESET_IDS.get(selected.key, 0),
        n=n,
        base_seed=base_seed,
        graph_seed=graph_seed,
        n_edges=n_edges,
        edge_counts=edge_counts,
        indoor_nodes=indoor_nodes,
        target_avg_degree=target_avg_degree,
    )


if __name__ == "__main__":
    for preset_key in PRESETS:
        print(make_spec(preset_key, 200).to_dict())