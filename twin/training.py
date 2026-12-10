"""Entraînement et calibration : python -m twin.training.

Les calculs sont ceux du notebook 03, avec les mêmes partitions et paramètres.
Les fonctions retournent des dictionnaires pour garder les résultats accessibles.
"""

import argparse
import json
from pathlib import Path

import joblib
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.metrics import mean_absolute_error, root_mean_squared_error
from sklearn.ensemble import IsolationForest
from lightgbm import LGBMRegressor
from xgboost import XGBRegressor

from .dataset import FEATURE_COLUMNS

ROOT = Path(__file__).resolve().parents[1]


def prepare_data(dataset_path):
    """Lire les partitions et les variables historiques déjà exportées."""
    df = pd.read_csv(dataset_path)
    df["timestamp_local"] = pd.to_datetime(df["timestamp_local"])
    df = df.sort_values("timestamp_local").reset_index(drop=True)

    training_features = FEATURE_COLUMNS.copy()
    model_df = df.loc[df["is_training_ready"].eq(True)].dropna(
        subset=training_features + ["consumption_kwh"]
    ).copy()

    X_train = model_df.loc[model_df["training_split"] == "train", training_features].copy()
    X_val = model_df.loc[model_df["training_split"] == "validation", training_features].copy()
    X_test = model_df.loc[model_df["training_split"] == "test", training_features].copy()
    y_train = model_df.loc[X_train.index, "consumption_kwh"].copy()
    y_val = model_df.loc[X_val.index, "consumption_kwh"].copy()
    y_test = model_df.loc[X_test.index, "consumption_kwh"].copy()
    return {
        "model_df": model_df,
        "training_features": training_features,
        "base_features": training_features.copy(),
        "X_train": X_train,
        "X_val": X_val,
        "X_test": X_test,
        "y_train": y_train,
        "y_val": y_val,
        "y_test": y_test,
    }


def baseline_predictions(features):
    """Calculer des prévisions naïves depuis l'historique disponible avant la cible."""
    return {
        "Persistance (t-1)": features["consumption_lag_1h_kwh"],
        "Persistance (t-24)": features["consumption_lag_24h_kwh"],
        "Moyenne mobile (24 h)": features["consumption_mean_24h_kwh"],
        "Moyenne mobile (168 h)": features["consumption_mean_168h_kwh"],
    }


def _metric_rows(target, predictions):
    return [
        {
            "modèle": name,
            "MAE (kWh)": mean_absolute_error(target, prediction),
            "RMSE (kWh)": root_mean_squared_error(target, prediction),
        }
        for name, prediction in predictions.items()
    ]


def train_models(data):
    """Entraîner sur train et comparer uniquement sur validation."""
    X_train, y_train = data["X_train"], data["y_train"]
    X_val, y_val = data["X_val"], data["y_val"]
    ridge_model = make_pipeline(
        StandardScaler(),
        Ridge(alpha=1.0),
    )
    ridge_model.fit(X_train, y_train)
    lightgbm_model = LGBMRegressor(
        n_estimators=300,
        max_depth=3,
        learning_rate=0.05,
        num_leaves=7,
        random_state=42,
        n_jobs=2,
        verbosity=-1,
    )
    lightgbm_model.fit(X_train, y_train)
    xgb_model = XGBRegressor(
        n_estimators=300,
        max_depth=3,
        learning_rate=0.05,
        subsample=0.8,
        colsample_bytree=0.8,
        objective="reg:squarederror",
        tree_method="hist",
        random_state=42,
        n_jobs=2,
    )
    xgb_model.fit(X_train, y_train)
    models = {
        "Ridge": ridge_model,
        "LightGBM": lightgbm_model,
        "XGBoost": xgb_model,
    }
    validation_predictions = baseline_predictions(X_val)
    validation_predictions.update({
        name: model.predict(X_val) for name, model in models.items()
    })
    validation_results = pd.DataFrame(
        _metric_rows(y_val, validation_predictions)
    ).set_index("modèle").sort_values("MAE (kWh)")
    selected_model_name = validation_results.loc[list(models), "MAE (kWh)"].idxmin()
    selected_model = models[selected_model_name]
    train_residuals = pd.DataFrame({
        "residual_kwh": y_train.to_numpy() - selected_model.predict(X_train)
    })
    isolation_forest = IsolationForest(
        n_estimators=200,
        contamination="auto",
        random_state=42,
    )
    isolation_forest.fit(train_residuals)
    return {
        "ridge_model": ridge_model,
        "lightgbm_model": lightgbm_model,
        "xgb_model": xgb_model,
        "models": models,
        "selected_model_name": selected_model_name,
        "selected_model": selected_model,
        "validation_results": validation_results,
        "isolation_forest": isolation_forest,
    }


def evaluate_test(data, trained):
    """Comparer sur test après sélection des modèles appris sur validation."""
    X_test, y_test = data["X_test"], data["y_test"]
    models = trained["models"]
    validation_results = trained["validation_results"]
    selected_model_name = trained["selected_model_name"]
    test_predictions = baseline_predictions(X_test)
    test_predictions.update({
        name: model.predict(X_test) for name, model in models.items()
    })
    test_results = pd.DataFrame(
        _metric_rows(y_test, test_predictions)
    ).set_index("modèle")
    test_results["amélioration vs t-1 (%)"] = (
        100
        * (
            test_results.loc["Persistance (t-1)", "MAE (kWh)"]
            - test_results["MAE (kWh)"]
        )
        / test_results.loc["Persistance (t-1)", "MAE (kWh)"]
    )
    test_results.attrs["modèle retenu sur validation"] = selected_model_name
    return test_results


def calculate_residuals(data, forecast_model):
    """Calculer les résidus et leurs statistiques sur validation."""
    model_df = data["model_df"]
    X_val, y_val = data["X_val"], data["y_val"]
    forecast_features = data["training_features"]
    validation_residuals = model_df.loc[X_val.index, ["timestamp_local"]].copy()
    validation_residuals["actual_kwh"] = y_val
    validation_residuals["predicted_kwh"] = forecast_model.predict(X_val[forecast_features])
    validation_residuals["residual_kwh"] = (
        validation_residuals["actual_kwh"] - validation_residuals["predicted_kwh"]
    )
    validation_residuals = validation_residuals.set_index("timestamp_local").sort_index()

    # Statistiques descriptives, sans choix de seuil.
    residual_summary = validation_residuals["residual_kwh"].describe(
        percentiles=[0.01, 0.05, 0.5, 0.95, 0.99]
    )
    return (validation_residuals, residual_summary)


def calibrate_alerts(validation_residuals, isolation_forest=None):
    """Calibrer les détecteurs sur validation et comparer leurs alertes persistantes."""
    lower_quantile = 0.01
    upper_quantile = 0.99
    lower_threshold_kwh = float(validation_residuals["residual_kwh"].quantile(lower_quantile))
    upper_threshold_kwh = float(validation_residuals["residual_kwh"].quantile(upper_quantile))

    # Grille horaire complète : les heures absentes cassent les séquences.
    validation_alerts = validation_residuals.asfreq("h").copy()
    validation_alerts["under_1h"] = validation_alerts["residual_kwh"] < lower_threshold_kwh
    validation_alerts["over_1h"] = validation_alerts["residual_kwh"] > upper_threshold_kwh

    alert_comparison = []
    for direction in ["under", "over"]:
        exceeded = validation_alerts[f"{direction}_1h"]
        validation_alerts[f"{direction}_2h"] = (
            exceeded & exceeded.shift(1, fill_value=False)
        )
        for duration in [1, 2]:
            column = f"{direction}_{duration}h"
            active = validation_alerts[column]
            starts = active & ~active.shift(1, fill_value=False)
            alert_comparison.append({
                "règle": column,
                "heures en alerte": int(active.sum()),
                "épisodes": int(starts.sum()),
                "% des heures observées": 100 * active.sum() / len(validation_residuals),
            })

    validation_alerts["alert_type"] = ""
    validation_alerts.loc[validation_alerts["under_2h"], "alert_type"] = "Sous-consommation potentielle"
    validation_alerts.loc[validation_alerts["over_2h"], "alert_type"] = "Surconsommation potentielle"

    alert_comparison = pd.DataFrame(alert_comparison).set_index("règle")
    isolation_rule = None
    if isolation_forest is not None:
        validation_scores = pd.Series(
            isolation_forest.score_samples(
                validation_alerts[["residual_kwh"]].fillna(0)
            ),
            index=validation_alerts.index,
        )
        validation_alerts["isolation_score"] = validation_scores.where(
            validation_alerts["residual_kwh"].notna()
        )
        isolation_quantile = 0.01
        isolation_threshold = float(
            validation_residuals.assign(
                isolation_score=isolation_forest.score_samples(
                    validation_residuals[["residual_kwh"]]
                )
            )["isolation_score"].quantile(isolation_quantile)
        )
        validation_alerts["isolation_outlier_1h"] = (
            validation_alerts["isolation_score"].notna()
            & (validation_alerts["isolation_score"] < isolation_threshold)
        )
        validation_alerts["isolation_outlier_2h"] = (
            validation_alerts["isolation_outlier_1h"]
            & validation_alerts["isolation_outlier_1h"].shift(1, fill_value=False)
        )
        starts = validation_alerts["isolation_outlier_2h"] & ~validation_alerts[
            "isolation_outlier_2h"
        ].shift(1, fill_value=False)
        alert_comparison.loc["Isolation Forest (2 h)"] = {
            "heures en alerte": int(validation_alerts["isolation_outlier_2h"].sum()),
            "épisodes": int(starts.sum()),
            "% des heures observées": (
                100 * validation_alerts["isolation_outlier_2h"].sum()
                / len(validation_residuals)
            ),
        }
        isolation_rule = {
            "model_file": "isolation_forest.joblib",
            "score_comparison": "<",
            "score_threshold": isolation_threshold,
            "quantile": isolation_quantile,
            "training_split": "train",
            "calibration_split": "validation",
            "consecutive_hours": 2,
        }
    alert_rule = {
        "residual_definition": "actual_kwh - predicted_kwh",
        "rules": {
            "underconsumption": {
                "label": "Sous-consommation potentielle",
                "comparison": "<",
                "threshold_kwh": lower_threshold_kwh,
                "quantile": lower_quantile,
            },
            "overconsumption": {
                "label": "Surconsommation potentielle",
                "comparison": ">",
                "threshold_kwh": upper_threshold_kwh,
                "quantile": upper_quantile,
            },
        },
        "consecutive_same_direction": True,
        "calibration_split": "validation",
        "calibration_start": str(validation_residuals.index.min()),
        "calibration_end": str(validation_residuals.index.max()),
        "calibration_observations": len(validation_residuals),
        "consecutive_hours": 2,
        "missing_hour_breaks_sequence": True,
        "forecast_model_file": "forecast_model.joblib",
        "isolation_forest": isolation_rule,
    }
    return (validation_alerts, alert_comparison, alert_rule)


def save_artifacts(data, forecast_model, alert_rule, output, isolation_forest=None):
    """Sauvegarder les modèles sélectionnés, le détecteur et les règles."""
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    train_times = data["model_df"].loc[data["X_train"].index, "timestamp_local"]
    model_path = output / "forecast_model.joblib"
    joblib.dump({
        "model": forecast_model,
        "feature_columns": data["training_features"].copy(),
        "target_column": "consumption_kwh",
        "training_split": "train",
        "training_start": str(train_times.min()),
        "training_end": str(train_times.max()),
        "context_is_simulated": False,
    }, model_path)
    rule_path = output / "alert_rule.json"
    rule_path.write_text(json.dumps(alert_rule, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    paths = [model_path, rule_path]
    if isolation_forest is not None:
        isolation_path = output / "isolation_forest.joblib"
        joblib.dump(isolation_forest, isolation_path)
        paths.append(isolation_path)
    return tuple(paths)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=ROOT / "outputs/dataset/measurements.csv")
    parser.add_argument("--output", type=Path, default=ROOT / "outputs/models")
    parser.add_argument("--evaluate-test", action="store_true", help="Afficher aussi l'évaluation finale, sans réglage sur test")
    args = parser.parse_args()

    data = prepare_data(args.dataset)
    trained = train_models(data)
    print("Comparaison sur validation :")
    print(trained["validation_results"])
    print(f"Modèle retenu sur validation : {trained['selected_model_name']}")
    residuals, summary = calculate_residuals(data, trained["selected_model"])
    alerts, comparison, rule = calibrate_alerts(
        residuals, trained["isolation_forest"]
    )
    print("Résidus de validation :")
    print(summary)
    print("Alertes de validation :")
    print(comparison)
    paths = save_artifacts(
        data,
        trained["selected_model"],
        rule,
        args.output,
        trained["isolation_forest"],
    )
    for path in paths:
        print(f"Sauvegarde : {path}")
    if args.evaluate_test:
        print("Évaluation finale :")
        print(evaluate_test(data, trained))


if __name__ == "__main__":
    main()
