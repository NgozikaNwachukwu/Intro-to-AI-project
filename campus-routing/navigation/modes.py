"""User-facing navigation modes and their algorithm mapping."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Mode:
    label: str
    algorithm: str
    description: str
    caveat: str = ""


QUICK_PREVIEW = Mode(
    "Quick Preview",
    "greedy",
    "Fast first guess. May not be the cheapest route.",
    "This route is a quick guess, not a cheapest-route guarantee.",
)
GET_DIRECTIONS = Mode(
    "Get Directions",
    "astar",
    "Cheapest route, found efficiently.",
)
VERIFIED_ACCESSIBLE = Mode(
    "Verified Accessible",
    "ucs",
    "Cheapest route, checked against your accessibility needs.",
)

MODES = {
    mode.label: mode
    for mode in (QUICK_PREVIEW, GET_DIRECTIONS, VERIFIED_ACCESSIBLE)
}
MODE_BY_ALGORITHM = {mode.algorithm: mode for mode in MODES.values()}
DEFAULT_MODE = GET_DIRECTIONS.label


def get_mode(mode):
    if isinstance(mode, Mode):
        return mode
    if mode in MODES:
        return MODES[mode]
    if mode in MODE_BY_ALGORITHM:
        return MODE_BY_ALGORITHM[mode]
    raise ValueError(f"Unknown navigation mode: {mode!r}")