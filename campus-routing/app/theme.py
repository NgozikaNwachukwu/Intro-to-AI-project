"""Accessible visual tokens shared by all Plotly map figures."""

from dataclasses import dataclass


MAP_BACKGROUND = "#F8FAFC"
MAP_BACKGROUND_ALT = "#EEF4F6"
PANEL_BACKGROUND = "#FFFFFF"
UI_BORDER = "#D7E0E5"
ROUTE = "#D55E00"
FLAT = "#4B5563"
RAMP = "#007A5E"
ELEVATOR = "#0072B2"
STAIRS = "#9B1C5B"
START = "#1B7F3B"
GOAL = "#B3261E"
EXPLORED = "#7B5EA7"
BLOCKED = "#B3261E"
BODY_TEXT = "#1F2937"
MUTED_TEXT = "#5B6472"
WAITING = "#0072B2"
BUILDING_FILL = "rgba(0, 114, 178, 0.08)"
BUILDING_LINE = "rgba(0, 114, 178, 0.35)"
EDGE_COLORS = {
    "flat": FLAT,
    "stairs": STAIRS,
    "ramp": RAMP,
    "elevator": ELEVATOR,
}
EDGE_DASHES = {
    "flat": "solid",
    "stairs": "dot",
    "ramp": "dash",
    "elevator": "dashdot",
}
EDGE_LABELS = {
    "flat": "Flat / outdoor path",
    "stairs": "Stairs, not step-free",
    "ramp": "Ramp",
    "elevator": "Elevator",
}


def _linear_channel(value):
    value = value / 255
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def _luminance(color):
    color = color.lstrip("#")
    channels = [int(color[index:index + 2], 16) for index in (0, 2, 4)]
    red, green, blue = (_linear_channel(channel) for channel in channels)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast_ratio(first, second):
    light, dark = sorted((_luminance(first), _luminance(second)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


GRAPHIC_COLORS = (ROUTE, FLAT, RAMP, ELEVATOR, STAIRS, START, GOAL, EXPLORED, BLOCKED)
TEXT_COLORS = (BODY_TEXT, MUTED_TEXT)
