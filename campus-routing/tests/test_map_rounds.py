import hashlib
import json
import os
import unittest

from graphs.map_generator import generate_map
from graphs.map_presets import make_spec
from graphs.map_rounds import generate_round_map, round_recipe
from graphs.map_stats import validate_map


class TestMapRounds(unittest.TestCase):

    def test_golden_legacy_output(self):
        map_dict = generate_map("dense_web", 200, 42)
        fingerprint = hashlib.sha256(
            json.dumps(map_dict, sort_keys=True).encode("utf-8")
        ).hexdigest()
        self.assertEqual(
            fingerprint,
            "95718dad92d263af39982a7a1a3ac9df65a2c95b222c42d5963cc148f6140f9a",
        )

    def test_round_recipe_is_deterministic_and_varied(self):
        for preset in round_recipe(1):
            first = round_recipe(1)[preset]
            self.assertEqual(first, round_recipe(1)[preset])
        recipes = [round_recipe(round_index) for round_index in range(1, 6)]
        for preset in recipes[0]:
            mixes = {(recipe[preset].stairs_pct, recipe[preset].ramps_pct,
                      recipe[preset].elevators_pct, recipe[preset].flat_pct)
                     for recipe in recipes}
            self.assertGreaterEqual(len(mixes), 2)

    def test_shared_layout_and_validation(self):
        presets = ("balanced_campus", "open_quad", "stair_heavy",
                   "accessibility", "sparse_corridors", "dense_web")
        maps = [generate_round_map(preset, 50, 1, 42) for preset in presets]
        self.assertEqual(len({m["meta"]["layout_seed"] for m in maps}), 1)
        self.assertEqual(len({m["meta"]["start"] for m in maps}), 1)
        self.assertEqual(len({m["meta"]["goal"] for m in maps}), 1)
        for map_dict in maps:
            self.assertEqual(validate_map(map_dict), [])

    def test_largest_round_map_validates(self):
        map_dict = generate_round_map("balanced_campus", 6400, 1, 42)
        self.assertEqual(validate_map(map_dict), [])
        self.assertEqual(map_dict["meta"]["n"], 6400)

    def test_recipe_attributes_are_stable_across_sizes(self):
        recipe = round_recipe(2, 42)["balanced_campus"]
        for size in (50, 100, 200, 400):
            map_dict = generate_round_map("balanced_campus", size, 2, 42)
            stats = map_dict["meta"]["stats"]
            self.assertAlmostEqual(stats["avg_degree"], 2 * map_dict["meta"]["spec"]["n_edges"] / size, places=8)
            self.assertTrue(stats["is_connected"])


if __name__ == "__main__":
    unittest.main()
