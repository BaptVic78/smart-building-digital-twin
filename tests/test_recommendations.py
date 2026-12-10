import unittest

import pandas as pd

from twin.recommendations import add_recommendations


class RecommendationTests(unittest.TestCase):
    def test_alert_recommendation_includes_simulated_context_and_limits(self):
        timestamp = pd.Timestamp("2017-07-01 01:00:00")
        measurements = pd.DataFrame([{
            "timestamp_local": timestamp,
            "outdoor_temperature_processed_c": 31.5,
            "indoor_temperature_c": 25.0,
            "occupants": 60,
            "hvac_thermal_energy_kwh": -12.0,
            "context_is_simulated": True,
        }])
        replay_results = pd.DataFrame(
            [{
                "alert_type": "overconsumption",
                "residual_kwh": 7.0,
                "isolation_anomaly": False,
            }],
            index=pd.DatetimeIndex([timestamp], name="timestamp_local"),
        )
        rule = {
            "rules": {
                "overconsumption": {"threshold_kwh": 4.0},
                "underconsumption": {"threshold_kwh": -4.0},
            }
        }

        result = add_recommendations(measurements, replay_results, rule).iloc[0]

        self.assertIn("Vérifier la consigne", result["recommendation_action"])
        self.assertIn("31.5 °C", result["recommendation_reason"])
        self.assertIn("25.0 °C", result["recommendation_reason"])
        self.assertIn("60 personnes", result["recommendation_reason"])
        self.assertEqual(result["recommendation_confidence"], "modérée")
        self.assertIn("pas une probabilité", result["recommendation_limit"])
        self.assertTrue(result["context_is_simulated"])

    def test_no_recommendation_is_emitted_without_an_alert(self):
        timestamp = pd.Timestamp("2017-07-01 01:00:00")
        measurements = pd.DataFrame([{"timestamp_local": timestamp}])
        replay_results = pd.DataFrame(
            [{"alert_type": None, "residual_kwh": 0.0}],
            index=pd.DatetimeIndex([timestamp], name="timestamp_local"),
        )

        result = add_recommendations(measurements, replay_results, {}).iloc[0]

        self.assertIsNone(result["recommendation_action"])
        self.assertIsNone(result["recommendation_reason"])

    def test_isolation_forest_alert_gets_a_general_non_diagnostic_action(self):
        timestamp = pd.Timestamp("2017-07-01 01:00:00")
        measurements = pd.DataFrame([{"timestamp_local": timestamp}])
        replay_results = pd.DataFrame(
            [{
                "alert_type": None,
                "residual_kwh": 9.0,
                "isolation_anomaly": True,
                "isolation_score": -0.7,
            }],
            index=pd.DatetimeIndex([timestamp], name="timestamp_local"),
        )
        rule = {"isolation_forest": {"score_threshold": -0.5}}

        result = add_recommendations(measurements, replay_results, rule).iloc[0]

        self.assertIn("Examiner la courbe", result["recommendation_action"])
        self.assertIn("Isolation Forest", result["recommendation_reason"])
        self.assertIn("Aucune commande automatique", result["recommendation_limit"])


if __name__ == "__main__":
    unittest.main()
