"""Exécution et lecture des scénarios de démonstration locaux."""

import json
from pathlib import Path

import joblib
import pandas as pd

from dashboard.data import DashboardData, ROOT
from twin.impact import compare_heatwave_impact
from twin.replay import DEFAULT_END, DEFAULT_START, replay, scenario_metrics

SCENARIO_START = pd.Timestamp("2017-08-15 08:00:00")
SCENARIO_DURATION_HOURS = 24


def _scenario_definition(name):
    scenario_end = SCENARIO_START + pd.Timedelta(
        hours=SCENARIO_DURATION_HOURS - 1
    )
    if name == "hvac_overconsumption":
        return {
            "name": name,
            "start": str(SCENARIO_START),
            "end": str(scenario_end),
            "additional_kwh": 8.0,
        }
    if name == "heatwave":
        return {
            "name": name,
            "start": str(SCENARIO_START),
            "end": str(scenario_end),
            "additional_kwh": 4.0,
            "temperature_delta_c": 8.0,
        }
    raise ValueError(f"Scénario de démonstration inconnu : {name}")


def run_demo_scenario(data: DashboardData, name, project_root=ROOT):
    """Calculer puis enregistrer un scénario reproductible sans accès distant."""
    project_root = Path(project_root)
    model_path = project_root / "outputs/models/forecast_model.joblib"
    rule_path = project_root / "outputs/models/alert_rule.json"
    if not model_path.is_file() or not rule_path.is_file():
        raise FileNotFoundError(
            "Modèle absent. Exécuter `python -m twin.training` avant la démonstration."
        )

    artifact = joblib.load(model_path)
    alert_rule = json.loads(rule_path.read_text(encoding="utf-8"))
    isolation_forest = None
    isolation_rule = alert_rule.get("isolation_forest")
    if isolation_rule is not None:
        isolation_path = model_path.with_name(isolation_rule["model_file"])
        isolation_forest = joblib.load(isolation_path)

    scenario = _scenario_definition(name)
    results = replay(
        data.measurements,
        artifact["model"],
        alert_rule,
        scenario,
        DEFAULT_START,
        DEFAULT_END,
        isolation_forest,
    )
    metrics = scenario_metrics(results)
    output = project_root / "outputs/replays"
    output.mkdir(parents=True, exist_ok=True)
    results.to_csv(output / f"{name}_predictions.csv")
    (output / f"{name}_metrics.json").write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    if name == "heatwave":
        thermal_parameters = data.metadata["simulation"]["parameters"]["config"][
            "thermal"
        ]
        impact_hourly, impact_metrics = compare_heatwave_impact(
            data.measurements,
            SCENARIO_START,
            SCENARIO_DURATION_HOURS,
            scenario["temperature_delta_c"],
            thermal_parameters,
        )
        impact_hourly.to_csv(output / "heatwave_impact.csv")
        (output / "heatwave_impact.json").write_text(
            json.dumps(impact_metrics, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    return results, metrics


def load_saved_scenario(name, project_root=ROOT):
    """Lire les traces locales du scénario; signaler les sorties incomplètes."""
    output = Path(project_root) / "outputs/replays"
    predictions_path = output / f"{name}_predictions.csv"
    metrics_path = output / f"{name}_metrics.json"
    required = [predictions_path, metrics_path]
    if name == "heatwave":
        required.extend([
            output / "heatwave_impact.csv",
            output / "heatwave_impact.json",
        ])
    if not any(path.exists() for path in required):
        return None
    missing = [path for path in required if not path.is_file()]
    if missing:
        raise FileNotFoundError(
            "Sorties de scénario incomplètes : "
            + ", ".join(str(path) for path in missing)
        )

    predictions = pd.read_csv(predictions_path, parse_dates=["timestamp_local"])
    predictions = predictions.set_index("timestamp_local")
    required_prediction_columns = {
        "predicted_kwh",
        "actual_kwh",
        "residual_kwh",
        "alert_type",
        "isolation_anomaly",
        "recommendation_action",
        "recommendation_reason",
        "recommendation_confidence",
        "recommendation_limit",
    }
    missing_columns = required_prediction_columns.difference(predictions.columns)
    if missing_columns:
        raise ValueError(
            "Résultats de rejeu obsolètes ou incomplets; relancer le scénario. "
            "Colonnes absentes : " + ", ".join(sorted(missing_columns))
        )
    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    impact = None
    if name == "heatwave":
        impact_hourly = pd.read_csv(
            output / "heatwave_impact.csv", index_col=0, parse_dates=[0]
        )
        impact_hourly.index.name = "timestamp_local"
        impact = {
            "hourly": impact_hourly,
            "metrics": json.loads(
                (output / "heatwave_impact.json").read_text(encoding="utf-8")
            ),
        }
    return {"predictions": predictions, "metrics": metrics, "impact": impact}
