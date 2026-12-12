import unittest

import numpy as np
import pandas as pd

from twin.dataset import FEATURE_COLUMNS
from twin.replay import replay, scenario_metrics


class ConstantForecast:
    feature_names_in_ = np.array(FEATURE_COLUMNS)

    def __init__(self):
        self.inputs = []

    def predict(self, features):
        self.inputs.append(features.iloc[0].copy())
        return np.array([100.0])


class ResidualIsolationForest:
    def score_samples(self, features):
        return -features["residual_kwh"].abs().to_numpy()


def replay_dataset():
    times = pd.date_range("2017-06-23 00:00:00", "2017-07-01 04:00:00", freq="h")
    return pd.DataFrame({
        "timestamp_local": times,
        "consumption_kwh": 100.0,
        "outdoor_temperature_processed_c": 25.0,
        "indoor_temperature_c": 21.0,
        "occupants": 25,
        "hvac_thermal_energy_kwh": 0.0,
        "context_is_simulated": True,
        "electricity_row_present": True,
        "dst_time_issue": False,
        "training_split": np.where(times < "2017-07-01", "validation", "test"),
    })


RULE = {
    "rules": {
        "underconsumption": {"threshold_kwh": -5.0},
        "overconsumption": {"threshold_kwh": 5.0},
    }
}


class ReplayTests(unittest.TestCase):
    def test_injection_is_copied_and_revealed_only_after_prediction(self):
        dataset = replay_dataset()
        model = ConstantForecast()
        alert_rule = {
            **RULE,
            "isolation_forest": {"score_threshold": -5.0},
        }
        results = replay(
            dataset,
            model,
            alert_rule,
            {
                "name": "hvac_overconsumption",
                "start": "2017-07-01 00:00:00",
                "end": "2017-07-01 01:00:00",
                "additional_kwh": 10,
            },
            "2017-07-01 00:00:00",
            "2017-07-01 03:00:00",
            ResidualIsolationForest(),
        )

        self.assertEqual(dataset.loc[dataset.timestamp_local.eq("2017-07-01 00:00:00"), "consumption_kwh"].iloc[0], 100)
        self.assertEqual(results["actual_kwh"].iloc[:3].tolist(), [110, 110, 100])
        self.assertEqual(model.inputs[0]["consumption_lag_1h_kwh"], 100)
        self.assertEqual(model.inputs[1]["consumption_lag_1h_kwh"], 110)
        self.assertIsNone(results["alert_type"].iloc[0])
        self.assertEqual(results["alert_type"].iloc[1], "overconsumption")
        self.assertFalse(results["isolation_anomaly"].iloc[0])
        self.assertTrue(results["isolation_anomaly"].iloc[1])
        self.assertIn("Vérifier la consigne", results["recommendation_action"].iloc[1])
        self.assertEqual(
            results["recommendation_confidence"].iloc[1], "modérée"
        )
        self.assertTrue(results["context_is_simulated"].iloc[1])
        metrics = scenario_metrics(results)
        self.assertEqual(metrics["detection_delay_hours"], 1)
        self.assertEqual(metrics["injected_energy_kwh"], 20)
        self.assertEqual(metrics["isolation_forest"]["detection_delay_hours"], 1)

    def test_future_injection_does_not_change_earlier_predictions(self):
        dataset = replay_dataset()
        before_event_model = ConstantForecast()
        before_event = replay(
            dataset,
            before_event_model,
            RULE,
            {
                "name": "hvac_overconsumption",
                "start": "2017-07-01 02:00:00",
                "end": "2017-07-01 03:00:00",
                "additional_kwh": 10,
            },
            "2017-07-01 00:00:00",
            "2017-07-01 03:00:00",
        )
        no_early_event_model = ConstantForecast()
        no_early_event = replay(
            dataset,
            no_early_event_model,
            RULE,
            {
                "name": "hvac_overconsumption",
                "start": "2017-07-01 02:00:00",
                "end": "2017-07-01 03:00:00",
                "additional_kwh": 1,
            },
            "2017-07-01 00:00:00",
            "2017-07-01 03:00:00",
        )

        pd.testing.assert_series_equal(
            before_event["predicted_kwh"].iloc[:2],
            no_early_event["predicted_kwh"].iloc[:2],
        )

    def test_missing_hour_suspends_prediction_and_alert_sequence(self):
        dataset = replay_dataset()
        dataset = dataset.loc[
            ~dataset.timestamp_local.eq(pd.Timestamp("2017-07-01 01:00:00"))
        ]
        results = replay(
            dataset,
            ConstantForecast(),
            RULE,
            {
                "name": "hvac_overconsumption",
                "start": "2017-07-01 00:00:00",
                "end": "2017-07-01 02:00:00",
                "additional_kwh": 10,
            },
            "2017-07-01 00:00:00",
            "2017-07-01 03:00:00",
        )

        self.assertTrue(np.isnan(results["predicted_kwh"].loc["2017-07-01 01:00:00"]))
        self.assertTrue(np.isnan(results["predicted_kwh"].loc["2017-07-01 02:00:00"]))
        self.assertFalse(results["alert_type"].notna().any())

    def test_observed_temperature_is_visible_only_from_the_following_hour(self):
        model = ConstantForecast()
        dataset = replay_dataset()
        dataset.loc[dataset.timestamp_local.eq("2017-07-01 00:00"), "outdoor_temperature_processed_c"] = 33
        replay(
            dataset,
            model,
            RULE,
            {
                "name": "hvac_overconsumption",
                "start": "2017-07-01 00:00:00",
                "end": "2017-07-01 01:00:00",
                "additional_kwh": 4,
            },
            "2017-07-01 00:00:00",
            "2017-07-01 03:00:00",
        )

        self.assertEqual(model.inputs[0]["outdoor_temperature_lag_1h_c"], 25)
        self.assertEqual(model.inputs[1]["outdoor_temperature_lag_1h_c"], 33)



if __name__ == "__main__":
    unittest.main()
