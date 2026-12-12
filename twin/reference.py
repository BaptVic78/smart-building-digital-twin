"""Train and calibrate the consumption-independent operator reference.

Run from the repository root with ``python -m twin.reference``. The model uses
calendar fields and the preceding hour's causal outdoor temperature only.
"""

import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from lightgbm import LGBMRegressor
from sklearn.metrics import mean_absolute_error

ROOT = Path(__file__).resolve().parents[1]
REFERENCE_FEATURE_COLUMNS = [
    "hour",
    "dayofweek",
    "month",
    "is_weekend",
    "outdoor_temperature_lag_1h_c",
]
REFERENCE_MODEL_FILE = "reference_model.joblib"
REFERENCE_RULE_FILE = "reference_alert_rule.json"
OVER_QUANTILE = 0.99
PERSISTENCE_HOURS = 2


def reference_features(dataset):
    """Select only known calendar and causal lagged-weather inputs."""
    missing = set(REFERENCE_FEATURE_COLUMNS).difference(dataset.columns)
    if missing:
        raise ValueError(f"Colonnes météo/calendrier absentes: {sorted(missing)}")
    return dataset[REFERENCE_FEATURE_COLUMNS].copy()


def eligible_mask(dataset):
    required = {"consumption_kwh", "electricity_row_present", "dst_time_issue", "training_split"}
    missing = required.difference(dataset.columns)
    if missing:
        raise ValueError(f"Colonnes de calibration absentes: {sorted(missing)}")
    target = pd.to_numeric(dataset["consumption_kwh"], errors="coerce")
    features = reference_features(dataset).apply(pd.to_numeric, errors="coerce")
    electricity = dataset["electricity_row_present"].astype("boolean").fillna(False)
    dst_ok = ~dataset["dst_time_issue"].astype("boolean").fillna(True)
    return (np.isfinite(target) & target.ge(0) & electricity & dst_ok
            & np.isfinite(features).all(axis=1))


def create_reference_artifacts(dataset_path, output_dir):
    """Fit on train; calibrate the positive residual threshold on validation."""
    dataset = pd.read_csv(dataset_path)
    dataset["timestamp_local"] = pd.to_datetime(dataset["timestamp_local"], errors="raise")
    if dataset["timestamp_local"].duplicated().any():
        raise ValueError("Horodatages dupliqués dans le dataset de référence")
    dataset = dataset.sort_values("timestamp_local").reset_index(drop=True)
    eligible = eligible_mask(dataset)
    train_mask = eligible & dataset["training_split"].eq("train")
    validation_mask = eligible & dataset["training_split"].eq("validation")
    if train_mask.sum() < 100 or validation_mask.sum() < 100:
        raise ValueError("Au moins 100 heures valides sont requises en train et validation")

    x = reference_features(dataset)
    y = pd.to_numeric(dataset["consumption_kwh"], errors="coerce")
    model = LGBMRegressor(
        n_estimators=300,
        max_depth=3,
        learning_rate=0.05,
        num_leaves=7,
        random_state=42,
        n_jobs=2,
        verbosity=-1,
    )
    model.fit(x.loc[train_mask], y.loc[train_mask])
    validation_prediction = pd.Series(
        model.predict(x.loc[validation_mask]), index=dataset.index[validation_mask]
    )
    validation_residual = y.loc[validation_mask] - validation_prediction
    threshold = float(validation_residual.quantile(OVER_QUANTILE))
    if not np.isfinite(threshold) or threshold <= 0:
        raise ValueError("Le quantile positif de validation ne permet pas de calibrer la surveillance")

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    train_times = dataset.loc[train_mask, "timestamp_local"]
    validation_times = dataset.loc[validation_mask, "timestamp_local"]
    model_path = output_dir / REFERENCE_MODEL_FILE
    rule_path = output_dir / REFERENCE_RULE_FILE
    joblib.dump({
        "model": model,
        "feature_columns": REFERENCE_FEATURE_COLUMNS.copy(),
        "target_column": "consumption_kwh",
        "training_split": "train",
        "training_start": str(train_times.min()),
        "training_end": str(train_times.max()),
        "reference_definition": "calendar and outdoor_temperature_lag_1h_c only",
    }, model_path)
    rule = {
        "reference_model_file": REFERENCE_MODEL_FILE,
        "reference_feature_columns": REFERENCE_FEATURE_COLUMNS,
        "reference_definition": "expected consumption from calendar and weather known before target hour; no consumption lags",
        "residual_definition": "actual_kwh - reference_kwh",
        "overconsumption": {
            "comparison": ">",
            "threshold_kwh": threshold,
            "quantile": OVER_QUANTILE,
        },
        "training_split": "train",
        "training_start": str(train_times.min()),
        "training_end": str(train_times.max()),
        "calibration_split": "validation",
        "calibration_start": str(validation_times.min()),
        "calibration_end": str(validation_times.max()),
        "calibration_observations": int(validation_mask.sum()),
        "consecutive_hours": PERSISTENCE_HOURS,
        "missing_hour_breaks_sequence": True,
        "validation_mae_kwh": float(mean_absolute_error(y.loc[validation_mask], validation_prediction)),
    }
    rule_path.write_text(json.dumps(rule, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return model_path, rule_path, rule


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=ROOT / "outputs/dataset/measurements.csv")
    parser.add_argument("--output", type=Path, default=ROOT / "outputs/models")
    args = parser.parse_args()
    model_path, rule_path, rule = create_reference_artifacts(args.dataset, args.output)
    print(json.dumps({
        "model": str(model_path), "rule": str(rule_path),
        "threshold_kwh": rule["overconsumption"]["threshold_kwh"],
        "validation_mae_kwh": rule["validation_mae_kwh"],
        "validation_hours": rule["calibration_observations"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
