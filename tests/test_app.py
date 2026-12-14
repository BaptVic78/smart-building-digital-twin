import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

import pandas as pd

from tests.fixtures import dataset_fixture
from twin.export import write_dataset


@unittest.skipUnless(importlib.util.find_spec("streamlit"), "Streamlit non installé")
class AppTests(unittest.TestCase):
    def _obsolete_test_pilotage_and_optional_hvac_demo(self):
        from streamlit.testing.v1 import AppTest

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "config.json").write_text(json.dumps({"output": "outputs"}))
            write_dataset(root / "outputs", *dataset_fixture())
            app = AppTest.from_string(
                f"from pathlib import Path\nimport app\napp.ROOT = Path({str(root)!r})\napp.main()\n",
                default_timeout=30,
            ).run()
            self.assertFalse(app.exception)
            self.assertEqual(len(app.metric), 4)
            self.assertTrue(app.metric[0].label.startswith("Consommation sur"))
            self.assertTrue(app.metric[1].label.startswith("Référence attendue"))
            self.assertEqual(app.metric[3].label, "Température extérieure")
            self.assertEqual(app.metric[3].value, "—")
            self.assertEqual(app.sidebar.selectbox[0].label, "Secondes par heure simulée")
            self.assertEqual(app.sidebar.selectbox[1].value, 8)
            self.assertEqual(app.sidebar.button[0].label, "Ajouter le scénario")
            rendered_text = "\n".join(item.value for item in app.markdown)
            self.assertIn("Surveillance indisponible", rendered_text)
            self.assertNotIn("Données historiques", rendered_text)
            self.assertNotIn("exports actualisés", rendered_text)
            self.assertFalse(app.tabs)
            self.assertFalse(app.expander)
            self.assertFalse(any("Prévision adaptative" in item.value for item in app.markdown))
            app.sidebar.button[0].click().run()
            self.assertFalse(app.exception)
            self.assertTrue(app.session_state["hvac_pending"])
            self.assertTrue(app.sidebar.button[0].disabled)
            self.assertFalse(app.error)
            self.assertFalse((root / "outputs/replays").exists())

    def test_pilotage_and_optional_hvac_demo(self):
        from streamlit.testing.v1 import AppTest

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "config.json").write_text(json.dumps({"output": "outputs"}))
            write_dataset(root / "outputs", *dataset_fixture())
            app = AppTest.from_string(
                f"from pathlib import Path\nimport app\napp.ROOT = Path({str(root)!r})\napp.main()\n",
                default_timeout=30,
            ).run()
            self.assertFalse(app.exception)
            self.assertEqual(len(app.metric), 4)
            self.assertTrue(app.metric[0].label.startswith("Consommation sur"))
            self.assertTrue(app.metric[1].label.startswith("Référence attendue"))
            self.assertEqual(app.metric[3].label, "Température extérieure")
            self.assertEqual(app.metric[3].value, "-")
            self.assertEqual(app.sidebar.selectbox[0].label, "Secondes par heure simulée")
            self.assertEqual(app.sidebar.selectbox[1].value, 8)
            self.assertEqual(app.sidebar.button[0].label, "Ajouter le scénario")
            rendered_text = "\n".join(item.value for item in app.markdown)
            self.assertIn("Surveillance indisponible", rendered_text)
            self.assertNotIn("Données historiques", rendered_text)
            self.assertNotIn("exports actualisés", rendered_text)
            self.assertFalse(app.tabs)
            self.assertFalse(app.expander)
            app.sidebar.button[0].click().run()
            self.assertFalse(app.exception)
            self.assertTrue(app.session_state["hvac_pending"])
            self.assertTrue(app.sidebar.button[0].disabled)
            self.assertFalse(app.error)
            self.assertFalse((root / "outputs/replays").exists())

    def test_normal_and_watch_are_compact_text_badges(self):
        from streamlit.testing.v1 import AppTest
        from dashboard.operator import Playback, ResidualMonitor

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "config.json").write_text(json.dumps({"output": "outputs"}))
            write_dataset(root / "outputs", *dataset_fixture())
            app = AppTest.from_string(
                f"from pathlib import Path\nimport app\napp.ROOT = Path({str(root)!r})\napp.main()\n",
                default_timeout=30,
            ).run()
            at = pd.Timestamp(dataset_fixture()[0].timestamp_local.iloc[-3])
            monitor = ResidualMonitor(5.0)
            monitor.update(at, 100.0, 100.0)
            play = Playback(at + pd.Timedelta(hours=1), pd.Timestamp(dataset_fixture()[0].timestamp_local.iloc[-1]),
                            0, paused=True, monitor=monitor,
                            records={at: {"actual_kwh": 100.0, "reference_kwh": 100.0,
                                          "reference_residual_kwh": 0.0, "outdoor_temperature_processed_c": 12.0}})
            app.session_state["playback"] = play
            app.run()
            text = "\n".join(item.value for item in app.markdown)
            self.assertIn("Normal", text)
            self.assertNotIn("Normal pour cette heure", text)
            self.assertFalse(app.success)
            monitor.update(at + pd.Timedelta(hours=1), 106.0, 100.0)
            play.records[at + pd.Timedelta(hours=1)] = {
                "actual_kwh": 106.0, "reference_kwh": 100.0,
                "reference_residual_kwh": 6.0, "outdoor_temperature_processed_c": 12.0,
            }
            app.run()
            text = "\n".join(item.value for item in app.markdown)
            self.assertIn("À surveiller", text)
            self.assertNotIn("Une heure observée", text)
            self.assertFalse(app.warning)

    def test_operator_shows_persistent_alarm_and_hvac_button_does_not_create_it(self):
        from streamlit.testing.v1 import AppTest
        from dashboard.operator import Playback, ResidualMonitor

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "config.json").write_text(json.dumps({"output": "outputs"}))
            write_dataset(root / "outputs", *dataset_fixture())
            app = AppTest.from_string(
                f"from pathlib import Path\nimport app\napp.ROOT = Path({str(root)!r})\napp.main()\n",
                default_timeout=30,
            ).run()
            times = dataset_fixture()[0].timestamp_local
            at = pd.Timestamp(times.iloc[-40])
            monitor = ResidualMonitor(5.0)
            monitor.update(at, 110, 100)
            monitor.update(at + pd.Timedelta(hours=1), 112, 100)
            play = Playback(at + pd.Timedelta(hours=2), pd.Timestamp(times.iloc[-1]), 0,
                            paused=True, monitor=monitor,
                            records={at + pd.Timedelta(hours=1): {
                                "actual_kwh": 112.0, "predicted_kwh": 100.0,
                                "residual_kwh": 12.0, "reference_kwh": 100.0,
                                "reference_residual_kwh": 12.0,
                            }})
            app.session_state["playback"] = play
            app.run()
            self.assertFalse(app.exception)
            self.assertFalse(app.error)
            rendered_text = "\n".join(item.value for item in app.markdown)
            self.assertIn("Surconsommation", rendered_text)
            self.assertIn("ⓘ Pourquoi ?", rendered_text)
            self.assertNotIn("Surconsommation à vérifier", rendered_text)
            self.assertTrue(app.expander)
            app.sidebar.button[0].click().run()
            self.assertFalse(app.exception)
            self.assertFalse(app.error)
            self.assertIn("Surconsommation", "\n".join(item.value for item in app.markdown))
            self.assertEqual(len(monitor.episodes), 1)
            self.assertEqual(play.cursor, at + pd.Timedelta(hours=2))
            increment = next(widget for widget in app.sidebar.selectbox
                             if widget.label == "Injection configuree (kWh/h)")
            increment.select(2).run()
            self.assertEqual(play.scenario_increment_kwh, 2)
            increment = next(widget for widget in app.sidebar.selectbox
                             if widget.label == "Injection configuree (kWh/h)")
            increment.select(7).run()
            self.assertEqual(play.scenario_increment_kwh, 7)
            self.assertEqual(play.cursor, at + pd.Timedelta(hours=2))
            self.assertTrue(play.paused)
            sidebar_text = "\n".join(item.value for item in app.sidebar.markdown)
            self.assertIn("Réglage +7 kWh/h", sidebar_text)
            self.assertIn("En pause", sidebar_text)
            play.due = 1e20
            play.paused = False
            play.scenario_hours_played = 4
            app.run()
            increment = next(widget for widget in app.sidebar.selectbox
                             if widget.label == "Injection configuree (kWh/h)")
            increment.select(4).run()
            sidebar_text = "\n".join(item.value for item in app.sidebar.markdown)
            self.assertIn("Réglage +4 kWh/h", sidebar_text)
            self.assertIn(f"Actif \u00b7 {play.scenario_hours_played}/24 h", sidebar_text)
            self.assertEqual(sum('class="hvac-chip' in item.value for item in app.sidebar.markdown), 1)
            increment = next(widget for widget in app.sidebar.selectbox
                             if widget.label == "Injection configuree (kWh/h)")
            increment.select(6).run()
            sidebar_text = "\n".join(item.value for item in app.sidebar.markdown)
            self.assertIn("Réglage +6 kWh/h", sidebar_text)
            self.assertIn(f"Actif \u00b7 {play.scenario_hours_played}/24 h", sidebar_text)
            self.assertEqual(sum('class="hvac-chip' in item.value for item in app.sidebar.markdown), 1)
            self.assertTrue(any(item.label.startswith("Référence attendue") for item in app.metric))
            self.assertFalse(any("Prévision adaptative" in item.value for item in app.markdown))
            play.paused = True
            app.run()
            stop_scenario = next(widget for widget in app.sidebar.button
                                 if widget.label == "Arrêter le scénario")
            add_scenario = next(widget for widget in app.sidebar.button
                                if widget.label == "Ajouter le scénario")
            self.assertFalse(stop_scenario.disabled)
            self.assertTrue(add_scenario.disabled)
            stop_scenario.click().run()
            self.assertFalse(app.exception)
            self.assertIn("Arrêté", "\n".join(item.value for item in app.sidebar.markdown))
            increment = next(widget for widget in app.sidebar.selectbox
                             if widget.label == "Injection configuree (kWh/h)")
            increment.select(6).run()
            self.assertIn("Arrêté", "\n".join(item.value for item in app.sidebar.markdown))
            stop_scenario = next(widget for widget in app.sidebar.button
                                 if widget.label == "Arrêter le scénario")
            add_scenario = next(widget for widget in app.sidebar.button
                                if widget.label == "Ajouter le scénario")
            self.assertTrue(stop_scenario.disabled)
            self.assertFalse(add_scenario.disabled)
            add_scenario.click().run()
            self.assertFalse(app.exception)
            self.assertEqual(play.scenario_hours_played, 0)
            stop_scenario = next(widget for widget in app.sidebar.button
                                 if widget.label == "Arrêter le scénario")
            add_scenario = next(widget for widget in app.sidebar.button
                                if widget.label == "Ajouter le scénario")
            self.assertFalse(stop_scenario.disabled)
            self.assertTrue(add_scenario.disabled)
            stop_scenario.click().run()
            self.assertFalse(app.exception)
            stop_scenario = next(widget for widget in app.sidebar.button
                                 if widget.label == "Arrêter le scénario")
            add_scenario = next(widget for widget in app.sidebar.button
                                if widget.label == "Ajouter le scénario")
            self.assertTrue(stop_scenario.disabled)
            self.assertFalse(add_scenario.disabled)
            chart_window = next(widget for widget in app.selectbox
                                if widget.label == "Fenêtre du graphique")
            chart_window.select("90 jours").run()
            self.assertFalse(app.exception)
            self.assertEqual(play.cursor, at + pd.Timedelta(hours=2))
            self.assertTrue(play.paused)
            play.scenario_stopped = False
            play.scenario_start = play.cursor - pd.Timedelta(hours=3)
            play.scenario_end = play.cursor + pd.Timedelta(hours=20)
            play.scenario_hours_played = 24
            play.scenario_end = play.cursor + pd.Timedelta(hours=24)
            play.cursor = play.scenario_end + pd.Timedelta(hours=1)
            app.run()
            self.assertFalse(app.exception)
            increment = next(widget for widget in app.sidebar.selectbox
                             if widget.label == "Injection configuree (kWh/h)")
            increment.select(6).run()
            self.assertTrue(any("Terminé \u00b7 24/24 h" in item.value for item in app.sidebar.markdown))
            self.assertEqual(sum('class="hvac-chip' in item.value for item in app.sidebar.markdown), 1)
            stop_scenario = next(widget for widget in app.sidebar.button
                                 if widget.label == "Arrêter le scénario")
            add_scenario = next(widget for widget in app.sidebar.button
                                if widget.label == "Ajouter le scénario")
            self.assertTrue(stop_scenario.disabled)
            self.assertFalse(add_scenario.disabled)


if __name__ == "__main__":
    unittest.main()
