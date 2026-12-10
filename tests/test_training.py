import tempfile
import unittest
from pathlib import Path

import pandas as pd

from twin.dataset import FEATURE_COLUMNS
from twin.training import baseline_predictions, calibrate_alerts, prepare_data


class TrainingTests(unittest.TestCase):
    def test_prepare_data_uses_dataset_contract_without_simulated_context(self):
        rows = []
        for index in range(3):
            row = {
                "timestamp_local": f"2016-01-01 0{index}:00:00",
                "training_split": ["train", "validation", "test"][index],
                "is_training_ready": True,
                "consumption_kwh": float(index + 1),
            }
            row.update({feature: float(index + 2) for feature in FEATURE_COLUMNS})
            rows.append(row)

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "measurements.csv"
            pd.DataFrame(rows).to_csv(path, index=False)
            data = prepare_data(path)

        self.assertEqual(data["training_features"], FEATURE_COLUMNS)
        self.assertEqual(list(data["X_train"].columns), FEATURE_COLUMNS)
        self.assertEqual(len(data["X_train"]), 1)
        self.assertEqual(len(data["X_val"]), 1)
        self.assertEqual(len(data["X_test"]), 1)

    def test_baselines_use_only_precomputed_past_consumption(self):
        features = pd.DataFrame({
            "consumption_lag_1h_kwh": [10.0],
            "consumption_lag_24h_kwh": [20.0],
            "consumption_mean_24h_kwh": [15.0],
            "consumption_mean_168h_kwh": [12.0],
        })

        predictions = baseline_predictions(features)

        self.assertEqual(
            {name: float(values.iloc[0]) for name, values in predictions.items()},
            {
                "Persistance (t-1)": 10.0,
                "Persistance (t-24)": 20.0,
                "Moyenne mobile (24 h)": 15.0,
                "Moyenne mobile (168 h)": 12.0,
            },
        )

    def test_isolation_forest_threshold_uses_validation_and_requires_two_hours(self):
        class ResidualScoreModel:
            def score_samples(self, features):
                return -features["residual_kwh"].abs().to_numpy()

        residuals = pd.Series(0.0, index=pd.date_range(
            "2017-01-01", periods=500, freq="h"
        ))
        residuals.iloc[100:102] = 10.0
        residuals.iloc[0] = 100.0
        validation = pd.DataFrame({"residual_kwh": residuals})

        alerts, _, rule = calibrate_alerts(validation, ResidualScoreModel())

        self.assertEqual(
            rule["isolation_forest"]["calibration_split"], "validation"
        )
        self.assertEqual(
            int(alerts["isolation_outlier_2h"].sum()), 1
        )
        self.assertTrue(alerts["isolation_outlier_2h"].iloc[101])


if __name__ == "__main__":
    unittest.main()
