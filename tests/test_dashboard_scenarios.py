import json
from pathlib import Path
import tempfile
import unittest

import pandas as pd

from dashboard.scenarios import load_saved_scenario


class DashboardScenarioTests(unittest.TestCase):
    def test_load_saved_heatwave_includes_impact_series(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "outputs" / "replays"
            output.mkdir(parents=True)
            timestamp = pd.Timestamp("2017-08-15 08:00:00")
            predictions = pd.DataFrame(
                {
                    "actual_kwh": [12.0],
                    "predicted_kwh": [10.0],
                    "residual_kwh": [2.0],
                    "alert_type": [None],
                    "isolation_anomaly": [False],
                    "recommendation_action": [None],
                    "recommendation_reason": [None],
                    "recommendation_confidence": [None],
                    "recommendation_limit": [None],
                },
                index=pd.DatetimeIndex([timestamp], name="timestamp_local"),
            )
            predictions.to_csv(output / "heatwave_predictions.csv")
            (output / "heatwave_metrics.json").write_text(
                json.dumps({"recall": 0.5}), encoding="utf-8"
            )
            impact = pd.DataFrame(
                {"indoor_temperature_no_adaptation_c": [24.0]},
                index=pd.DatetimeIndex([timestamp], name="timestamp_local"),
            )
            impact.to_csv(output / "heatwave_impact.csv")
            (output / "heatwave_impact.json").write_text(
                json.dumps({"assumptions": {}}), encoding="utf-8"
            )

            saved = load_saved_scenario("heatwave", directory)

            self.assertEqual(saved["predictions"].index[0], timestamp)
            self.assertEqual(saved["impact"]["hourly"].index[0], timestamp)
            self.assertEqual(saved["metrics"]["recall"], 0.5)

    def test_incomplete_saved_scenario_is_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "outputs" / "replays"
            output.mkdir(parents=True)
            (output / "heatwave_metrics.json").write_text("{}", encoding="utf-8")

            with self.assertRaisesRegex(FileNotFoundError, "incomplètes"):
                load_saved_scenario("heatwave", directory)

    def test_outdated_prediction_schema_requests_scenario_rerun(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "outputs" / "replays"
            output.mkdir(parents=True)
            timestamp = pd.Timestamp("2017-08-15 08:00:00")
            predictions = pd.DataFrame(
                {"predicted_kwh": [10.0]},
                index=pd.DatetimeIndex([timestamp], name="timestamp_local"),
            )
            predictions.to_csv(output / "hvac_overconsumption_predictions.csv")
            (output / "hvac_overconsumption_metrics.json").write_text(
                "{}", encoding="utf-8"
            )

            with self.assertRaisesRegex(ValueError, "relancer le scénario"):
                load_saved_scenario("hvac_overconsumption", directory)


if __name__ == "__main__":
    unittest.main()
