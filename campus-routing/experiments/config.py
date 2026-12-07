"""Experiment definitions and command-line defaults."""

from dataclasses import dataclass

from graphs.map_presets import PRESETS


DEFAULT_SIZES = (50, 100, 200, 400, 800, 1600, 3200, 6400)
DEFAULT_ALGORITHMS = ("ucs", "greedy", "astar")


@dataclass(frozen=True)
class ExperimentConfig:
    experiment: int
    presets: tuple
    sizes: tuple = DEFAULT_SIZES
    seeds: tuple = (42,)
    algorithms: tuple = DEFAULT_ALGORITHMS
    repeats: int = 225
    warmup: int = 1
    avoid_stairs: bool = False
    indoor_only: bool = False
    round_index: int = 1

    def __post_init__(self):
        if self.experiment not in (1, 2):
            raise ValueError("experiment must be 1 or 2")
        if not self.presets or any(preset not in PRESETS for preset in self.presets):
            raise ValueError("presets must contain known preset keys")
        if not self.sizes or any(not isinstance(size, int) or size < 20 for size in self.sizes):
            raise ValueError("sizes must contain integers of at least 20")
        if any(right <= left for left, right in zip(self.sizes, self.sizes[1:])):
            raise ValueError("sizes must be strictly increasing")
        if not isinstance(self.round_index, int) or isinstance(self.round_index, bool) or self.round_index < 1:
            raise ValueError("round_index must be a positive integer")
        if not self.seeds or any(not isinstance(seed, int) for seed in self.seeds):
            raise ValueError("seeds must contain integers")
        if self.repeats < 1 or self.warmup < 0:
            raise ValueError("repeats must be positive and warmup cannot be negative")
        if not self.algorithms or any(name not in DEFAULT_ALGORITHMS for name in self.algorithms):
            raise ValueError("algorithms must be selected from ucs, greedy, and astar")


EXPERIMENT_1 = ExperimentConfig(experiment=1, presets=("balanced_campus",))
EXPERIMENT_2 = ExperimentConfig(experiment=2, presets=tuple(PRESETS))
QUICK = ExperimentConfig(
    experiment=1,
    presets=("balanced_campus",),
    sizes=(20, 50),
    repeats=3,
    warmup=1,
)


def build_configs(
    experiment="1",
    sizes=None,
    seeds=None,
    presets=None,
    repeats=None,
    quick=False,
    rounds=None,
    round_index=None,
):
    if quick:
        quick_configs = (
            ExperimentConfig(
                experiment=1,
                presets=("balanced_campus",),
                sizes=(20, 50),
                seeds=(42,),
                repeats=3,
                warmup=1,
            ),
            ExperimentConfig(
                experiment=2,
                presets=tuple(PRESETS),
                sizes=(20, 50),
                seeds=(42,),
                repeats=3,
                warmup=1,
            ),
        )
        if round_index is not None:
            return tuple(
                ExperimentConfig(
                    experiment=config.experiment,
                    presets=config.presets,
                    sizes=config.sizes,
                    seeds=config.seeds,
                    algorithms=config.algorithms,
                    repeats=config.repeats,
                    warmup=config.warmup,
                    avoid_stairs=config.avoid_stairs,
                    indoor_only=config.indoor_only,
                    round_index=round_index,
                )
                for config in quick_configs
            )
        return tuple(
            ExperimentConfig(
                experiment=config.experiment,
                presets=config.presets,
                sizes=config.sizes,
                seeds=config.seeds,
                algorithms=config.algorithms,
                repeats=config.repeats,
                warmup=config.warmup,
                avoid_stairs=config.avoid_stairs,
                indoor_only=config.indoor_only,
                round_index=selected_round,
            )
            for selected_round in range(1, (rounds or 1) + 1)
            for config in quick_configs
        )

    configs = {"1": EXPERIMENT_1, "2": EXPERIMENT_2}
    selected = tuple(configs.values()) if experiment == "all" else (configs[str(experiment)],)
    output = []
    for config in selected:
        selected_presets = tuple(presets) if presets else config.presets
        if config.experiment == 1 and not presets:
            selected_presets = config.presets
        selected_rounds = ((round_index,) if round_index is not None else tuple(range(1, (rounds or 1) + 1)))
        for selected_round in selected_rounds:
            output.append(
            ExperimentConfig(
                experiment=config.experiment,
                presets=selected_presets,
                sizes=tuple(sizes) if sizes else config.sizes,
                seeds=tuple(seeds) if seeds else config.seeds,
                algorithms=config.algorithms,
                repeats=repeats if repeats is not None else config.repeats,
                warmup=config.warmup,
                avoid_stairs=config.avoid_stairs,
                indoor_only=config.indoor_only,
                round_index=selected_round,
            )
            )
    return tuple(output)