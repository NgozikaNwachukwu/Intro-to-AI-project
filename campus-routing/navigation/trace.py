"""Non-invasive expansion tracing by temporarily recording heap operations."""

import importlib
import math

from navigation.conditions import Conditions
from navigation.models import Trace
from navigation.modes import get_mode
from navigation.routing import _call_algorithm


MODULES = {
    "ucs": importlib.import_module("algorithms.ucs"),
    "greedy": importlib.import_module("algorithms.greedy"),
    "astar": importlib.import_module("algorithms.astar"),
}


class _RecordingHeap:
    def __init__(self, original, algorithm):
        self.original = original
        self.algorithm = algorithm
        self.expanded = []
        self._expanded = set()
        self._discovered = set()
        self._pending_snapshot = False
        self.waiting_after = []
        self.g_costs = {}
        self.best_g = {}

    @staticmethod
    def _node(item):
        return item[-1]

    def _record_g_cost(self, item):
        node = self._node(item)
        if self.algorithm == "ucs":
            cost = item[0]
        elif self.algorithm == "astar":
            cost = item[1]
        else:
            return
        self.best_g[node] = min(self.best_g.get(node, math.inf), cost)

    def _flush_waiting(self):
        if self._pending_snapshot:
            self.waiting_after.append(self._discovered - self._expanded)
            self._pending_snapshot = False

    def heappush(self, heap, item):
        self._discovered.add(self._node(item))
        self._record_g_cost(item)
        self.original.heappush(heap, item)

    def heappop(self, heap):
        self._flush_waiting()
        item = self.original.heappop(heap)
        node = self._node(item)
        self._discovered.add(node)
        if self.algorithm == "astar" and item[1] > self.best_g.get(node, math.inf):
            return item
        if node not in self._expanded:
            self._expanded.add(node)
            self.expanded.append(node)
            if self.algorithm in {"ucs", "astar"}:
                self.g_costs[node] = item[0] if self.algorithm == "ucs" else item[1]
            else:
                self.g_costs[node] = None
            self._pending_snapshot = True
        return item

    def finish(self, result):
        self._flush_waiting()
        return Trace(
            expanded=list(self.expanded),
            waiting_after=[set(nodes) for nodes in self.waiting_after],
            g_costs=dict(self.g_costs),
            found=result["solution_found"],
            path=list(result["path"]),
            cost=result["solution_cost"],
        )


def trace_search(map_dict, start, goal, mode="Get Directions", conditions=None):
    conditions = conditions or Conditions()
    mode = get_mode(mode)
    module = MODULES[mode.algorithm]
    original_heapq = module.heapq
    recorder = _RecordingHeap(original_heapq, mode.algorithm)
    module.heapq = recorder
    try:
        result = _call_algorithm(map_dict, start, goal, mode, conditions)
        trace = recorder.finish(result)
    finally:
        module.heapq = original_heapq
    if len(trace.expanded) != result["nodes_explored"]:
        raise RuntimeError(
            f"trace recorded {len(trace.expanded)} expansions; "
            f"algorithm reported {result['nodes_explored']}"
        )
    return trace