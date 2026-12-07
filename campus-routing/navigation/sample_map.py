"""The proposal's original seven-location campus graph."""

from copy import deepcopy

from graphs import sample_graph
from graphs.map_stats import measure_map


def sample_map():
    result = {
        "graph": deepcopy(sample_graph.graph),
        "coordinates": deepcopy(sample_graph.coordinates),
        "location_names": deepcopy(sample_graph.location_names),
        "meta": {
            "schema_version": 1,
            "preset": "proposal_example",
            "preset_id": 0,
            "n": len(sample_graph.graph),
            "base_seed": 42,
            "start": "S",
            "goal": "G",
            "indoor_nodes": [],
            "environment_metadata": False,
        },
    }
    result["meta"]["stats"] = measure_map(result)
    return result