from pathlib import Path
import sys
import unittest
from types import SimpleNamespace

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from graphs.map_generator import generate_map
from app.panels import comparison_sentences
from navigation import Conditions
from navigation.reachability import reachable_from


APP_PATH = ROOT / "app" / "streamlit_app.py"


class TestStreamlitApp(unittest.TestCase):

    def test_app_starts_without_exceptions(self):
        app = AppTest.from_file(str(APP_PATH)).run()
        self.assertEqual(len(app.exception), 0)
        self.assertTrue(any("Campus Navigator" in item.value for item in app.title))

    def test_mode_change_selects_greedy_and_shows_caveat(self):
        app = AppTest.from_file(str(APP_PATH)).run()
        app.radio(key="route_mode").set_value("Quick Preview").run()
        self.assertEqual(len(app.exception), 0)
        self.assertTrue(any("first guess" in item.value.lower() for item in app.warning))

    def test_poor_weather_explains_no_route(self):
        app = AppTest.from_file(str(APP_PATH)).run()
        app.checkbox(key="indoor_only").set_value(True).run()
        self.assertEqual(len(app.exception), 0)
        self.assertTrue(any("No route with these needs" in item.value for item in app.error))
        self.assertTrue(any("indoors" in item.value for item in app.warning))

    def test_random_pair_is_reachable(self):
        app = AppTest.from_file(str(APP_PATH)).run()
        random_button = next(button for button in app.button if button.label == "Random pair")
        random_button.click().run()
        start = app.selectbox(key="route_start").value
        goal = app.selectbox(key="route_goal").value
        map_dict = generate_map("balanced_campus", 40, 42)
        self.assertIn(goal, reachable_from(map_dict, start, Conditions()))

    def test_new_random_campus_changes_seed(self):
        app = AppTest.from_file(str(APP_PATH)).run()
        random_button = next(button for button in app.form_submit_button if button.label == "New random campus")
        random_button.click().run()
        self.assertNotEqual(app.session_state["campus_seed"], 42)
        self.assertEqual(app.session_state["map_data"]["meta"]["base_seed"], app.session_state["campus_seed"])

    def test_comparison_sentences_use_actual_metrics(self):
        results = {
            "Verified Accessible": SimpleNamespace(cost=100.0, nodes_explored=100, found=True, path=["S", "G"]),
            "Get Directions": SimpleNamespace(cost=100.0, nodes_explored=40, found=True, path=["S", "G"]),
            "Quick Preview": SimpleNamespace(cost=125.0, nodes_explored=20, found=True, path=["S", "A", "G"]),
        }
        sentences = comparison_sentences(results)
        self.assertIn("A* searched 60% fewer locations than UCS for the same cost.", sentences)
        self.assertIn("Greedy searched the fewest locations; its route costs 25% more than UCS.", sentences)

    def test_comparison_sentences_are_honest_when_no_mode_finds_a_route(self):
        no_route = SimpleNamespace(cost=None, nodes_explored=21, found=False, path=[])
        results = {
            "Verified Accessible": no_route,
            "Get Directions": no_route,
            "Quick Preview": no_route,
        }
        sentences = comparison_sentences(results)
        self.assertEqual(len(sentences), 1)
        self.assertIn("block the selected destination", sentences[0])

    def test_start_equals_destination_says_already_there(self):
        app = AppTest.from_file(str(APP_PATH)).run()
        start = app.selectbox(key="route_start").value
        app.selectbox(key="route_goal").set_value(start).run()
        self.assertTrue(any("You are already there." in item.value for item in app.info))

    def test_ui_can_generate_ten_location_map(self):
        app = AppTest.from_file(str(APP_PATH)).run()
        app.slider(key="campus_size").set_value(10)
        submit = next(button for button in app.form_submit_button if button.label == "Generate campus")
        submit.click().run()
        self.assertEqual(app.session_state["map_data"]["meta"]["n"], 10)
        self.assertEqual(len(app.session_state["map_data"]["graph"]), 10)
        self.assertEqual(len(app.exception), 0)


if __name__ == "__main__":
    unittest.main()