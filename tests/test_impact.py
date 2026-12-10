import unittest

import numpy as np
import pandas as pd

from twin.impact import compare_heatwave_impact


THERMAL_PARAMETERS = {
    "resistance_k_per_kw": 2.0,
    "capacity_kwh_per_k": 40.0,
    "initial_c": 21.0,
    "heating_c": 20.0,
    "cooling_c": 25.0,
    "hvac_kw": 30.0,
    "person_kw": 0.1,
    "base_gain_kw": 2.0,
}


class ImpactTests(unittest.TestCase):
    def test_heatwave_comparison_reports_comfort_energy_and_action_assumptions(self):
        event_start = pd.Timestamp("2017-07-02 08:00:00")
        times = pd.date_range(
            event_start - pd.Timedelta(hours=25),
            event_start + pd.Timedelta(hours=48),
            freq="h",
        )
        dataset = pd.DataFrame({
            "timestamp_local": times,
            "outdoor_temperature_processed_c": 30.0,
            "occupants": 10,
            "indoor_temperature_c": 21.0,
            "training_split": "test",
        })

        hourly, metrics = compare_heatwave_impact(
            dataset,
            event_start,
            duration_hours=24,
            temperature_delta_c=8.0,
            thermal_parameters=THERMAL_PARAMETERS,
        )

        self.assertEqual(int(hourly["heatwave_active"].sum()), 24)
        self.assertEqual(
            metrics["adaptation"]["action_assumed_at"],
            str(event_start + pd.Timedelta(hours=2)),
        )
        self.assertGreater(
            metrics["comparison_with_adaptation"]["comfort_degree_hours_reduced"],
            0,
        )
        self.assertGreater(
            metrics["comparison_with_adaptation"]["additional_estimated_cost"],
            0,
        )
        self.assertEqual(metrics["assumptions"]["cop_assumption"], 3.0)
        self.assertFalse(metrics["assumptions"]["physical_parameters_validated_on_real_building"])
        self.assertEqual(
            dataset["outdoor_temperature_processed_c"].iloc[0],
            30.0,
        )

    def test_rejects_missing_weather_or_occupancy(self):
        event_start = pd.Timestamp("2017-07-02 08:00:00")
        times = pd.date_range(
            event_start - pd.Timedelta(hours=25),
            event_start + pd.Timedelta(hours=24),
            freq="h",
        )
        data = pd.DataFrame({
            "timestamp_local": times,
            "outdoor_temperature_processed_c": 30.0,
            "occupants": 10,
            "indoor_temperature_c": 21.0,
            "training_split": "test",
        })
        data.loc[
            data["timestamp_local"].eq(event_start),
            "outdoor_temperature_processed_c",
        ] = np.nan

        with self.assertRaises(ValueError):
            compare_heatwave_impact(
                data,
                event_start,
                duration_hours=1,
                temperature_delta_c=8.0,
                thermal_parameters=THERMAL_PARAMETERS,
                recovery_hours=0,
            )


if __name__ == "__main__":
    unittest.main()
