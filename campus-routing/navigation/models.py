"""Shared navigation result types."""

from dataclasses import dataclass, field

from navigation.conditions import Conditions


@dataclass(frozen=True)
class EdgeStep:
    source: str
    target: str
    edge_type: str
    environment: str
    cost: float
    length_m: float


@dataclass(frozen=True)
class AccessibilityCheck:
    passed: bool
    violations: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class RouteResult:
    mode: str
    algorithm: str
    conditions: Conditions
    start: str
    goal: str
    found: bool
    path: list[str]
    steps: list[EdgeStep]
    cost: float | None
    walking_distance_m: float | None
    nodes_explored: int
    max_queue_size: int
    time_ms: float
    memory_kib: float
    check: AccessibilityCheck


@dataclass(frozen=True)
class Trace:
    expanded: list[str]
    waiting_after: list[set[str]]
    g_costs: dict[str, float] = field(default_factory=dict)
    found: bool = False
    path: list[str] = field(default_factory=list)
    cost: float | None = None


@dataclass(frozen=True)
class DirectionStep:
    kind: str
    text: str
    source: str | None = None
    target: str | None = None
    edge_type: str | None = None
    environment: str | None = None
    length_m: float = 0.0
    cost: float = 0.0
    running_total: float = 0.0


@dataclass(frozen=True)
class Detour:
    unrestricted: RouteResult
    restricted: RouteResult
    extra_cost: float | None
    extra_walking_distance_m: float | None
    percent_more: float | None
    avoided: list[EdgeStep] = field(default_factory=list)
    no_detour_needed: bool = False
    message: str = ""