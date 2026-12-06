"""JSON persistence for generated campus maps."""

import json
from pathlib import Path


SCHEMA_VERSION = 1


def save_map(map_dict, path):
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8", newline="\n") as output:
        json.dump(map_dict, output, indent=2, sort_keys=True, allow_nan=False)
        output.write("\n")


def load_map(path):
    with Path(path).open("r", encoding="utf-8") as source:
        map_dict = json.load(source)
    version = map_dict.get("meta", {}).get("schema_version")
    if version != SCHEMA_VERSION:
        raise ValueError(f"Unsupported map schema version: {version!r}")
    map_dict["coordinates"] = {
        node: tuple(point) for node, point in map_dict.get("coordinates", {}).items()
    }
    return map_dict