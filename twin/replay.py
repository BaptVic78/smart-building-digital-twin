"""Rejeu local, chronologique et causal des scénarios énergétiques."""

import argparse
import json
import math
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from .dataset import FEATURE_COLUMNS
from .recommendations import add_recommendations

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_START = pd.Timestamp("2017-07-01 00:00:00")
DEFAULT_END = pd.Timestamp("2017-12-31 23:00:00")


def _scenario_parameters(scenario):
    name = scenario.get("name")
    start = pd.Timestamp(scenario.get("start"))
    end = pd.Timestamp(scenario.get("end"))
    if (
        name not in {"hvac_overconsumption", "heatwave"}
        or pd.isna(start)
        or pd.isna(end)
        or start.tzinfo is not None
        or end.tzinfo is not None
        or start != start.floor("h")
        or end != end.floor("h")
        or start > end
    ):
        raise ValueError("Scénario ou période d'injection invalide")

    additional_kwh = float(scenario.get("additional_kwh", 0))
    if not math.isfinite(additional_kwh) or additional_kwh <= 0:
        raise ValueError("additional_kwh doit être strictement positif")

    temperature_delta_c = 0.0
    if name == "heatwave":
        temperature_delta_c = float(scenario.get("temperature_delta_c", 0))
        if not math.isfinite(temperature_delta_c) or temperature_delta_c <= 0:
            raise ValueError("temperature_delta_c doit être strictement positif")
    return name, start, end, additional_kwh, temperature_delta_c


def replay(
    dataset,
    forecast_model,
    alert_rule,
    scenario,
    start,
    end,
    isolation_forest=None,
):
    """Rejouer les cibles une à une, prédire avant révélation, puis évaluer."""
    required = {
        "timestamp_local",
        "consumption_kwh",
        "outdoor_temperature_processed_c",
        "electricity_row_present",
        "dst_time_issue",
        "training_split",
    }
    if missing := required.difference(dataset.columns):
        raise ValueError(f"Colonnes absentes du dataset: {sorted(missing)}")
    if list(getattr(forecast_model, "feature_names_in_", FEATURE_COLUMNS)) != FEATURE_COLUMNS:
        raise ValueError("Le modèle doit utiliser les dix variables contractuelles")

    frame = dataset.copy()
    frame["timestamp_local"] = pd.to_datetime(frame["timestamp_local"], errors="raise")
    if frame["timestamp_local"].dt.tz is not None:
        raise ValueError("Le rejeu attend des horodatages locaux sans fuseau")
    if frame["timestamp_local"].duplicated().any():
        raise ValueError("Horodatages dupliqués dans le dataset")
    frame = frame.set_index("timestamp_local").sort_index()
    if not frame.index.equals(frame.index.floor("h")):
        raise ValueError("Le rejeu attend des horodatages à l'heure exacte")

    start, end = pd.Timestamp(start), pd.Timestamp(end)
    if (
        start.tzinfo is not None
        or end.tzinfo is not None
        or start != start.floor("h")
        or end != end.floor("h")
        or start > end
    ):
        raise ValueError("Période de rejeu invalide")
    if start not in frame.index or end not in frame.index:
        raise ValueError("Les bornes du rejeu doivent être présentes dans le dataset")

    timeline = pd.date_range(frame.index.min(), frame.index.max(), freq="h")
    frame = frame.reindex(timeline)
    replay_times = pd.date_range(start, end, freq="h")
    replay_splits = frame.loc[replay_times, "training_split"].dropna()
    if replay_splits.empty or not replay_splits.eq("test").all():
        raise ValueError("Le rejeu d'évaluation doit rester dans la partition test")

    name, injection_start, injection_end, additional_kwh, temperature_delta_c = (
        _scenario_parameters(scenario)
    )
    if injection_start < start or injection_end > end:
        raise ValueError("La période d'injection doit être incluse dans le rejeu")
    injected = replay_times.to_series(index=replay_times).between(
        injection_start, injection_end
    )
    work = frame.copy()
    if name == "heatwave":
        weather = pd.to_numeric(
            work["outdoor_temperature_processed_c"], errors="coerce"
        )
        work["outdoor_temperature_processed_c"] = weather.where(
            ~work.index.isin(replay_times[injected.to_numpy()]),
            weather + temperature_delta_c,
        )

    source_energy = pd.to_numeric(work["consumption_kwh"], errors="coerce")
    valid_energy = (
        source_energy.notna()
        & np.isfinite(source_energy)
        & source_energy.ge(0)
        & work["electricity_row_present"].astype("boolean").fillna(False)
        & ~work["dst_time_issue"].astype("boolean").fillna(True)
    )
    injected_kwh = pd.Series(0.0, index=timeline)
    event_times = replay_times[injected.to_numpy()]
    injected_kwh.loc[event_times] = additional_kwh
    scenario_energy = (source_energy + injected_kwh).where(valid_energy)
    visible_energy = source_energy.where(valid_energy).copy()
    visible_energy.loc[start:] = np.nan
    weather = pd.to_numeric(
        work["outdoor_temperature_processed_c"], errors="coerce"
    )

    lower = float(alert_rule["rules"]["underconsumption"]["threshold_kwh"])
    upper = float(alert_rule["rules"]["overconsumption"]["threshold_kwh"])
    if not math.isfinite(lower) or not math.isfinite(upper) or lower >= upper:
        raise ValueError("Seuils d'alerte invalides")
    isolation_rule = alert_rule.get("isolation_forest")
    if (isolation_rule is None) != (isolation_forest is None):
        raise ValueError("Le modèle Isolation Forest et sa règle doivent être fournis ensemble")
    isolation_threshold = None
    if isolation_rule is not None:
        isolation_threshold = float(isolation_rule["score_threshold"])
        if not math.isfinite(isolation_threshold):
            raise ValueError("Seuil Isolation Forest invalide")

    records = []
    previous_exceeded = None
    previous_prediction_time = None
    for timestamp in replay_times:
        row = {
            "hour": timestamp.hour,
            "dayofweek": timestamp.dayofweek,
            "month": timestamp.month,
            "is_weekend": timestamp.dayofweek >= 5,
        }
        for hours in (1, 24, 168):
            row[f"consumption_lag_{hours}h_kwh"] = visible_energy.get(
                timestamp - pd.Timedelta(hours=hours), np.nan
            )
        for hours in (24, 168):
            last_hour = timestamp - pd.Timedelta(hours=1)
            history = visible_energy.loc[
                last_hour - pd.Timedelta(hours=hours - 1):last_hour
            ]
            row[f"consumption_mean_{hours}h_kwh"] = (
                float(history.mean())
                if len(history) == hours and history.notna().all()
                else np.nan
            )
        previous_hour = timestamp - pd.Timedelta(hours=1)
        row["outdoor_temperature_lag_1h_c"] = weather.get(previous_hour, np.nan)

        model_features = pd.DataFrame([row], columns=FEATURE_COLUMNS)
        current_dst_value = work.at[timestamp, "dst_time_issue"]
        current_dst_issue = pd.isna(current_dst_value) or bool(current_dst_value)
        if current_dst_issue or not np.isfinite(model_features.to_numpy(dtype=float)).all():
            predicted = np.nan
            actual = scenario_energy.get(timestamp, np.nan)
            residual = np.nan
            alert_type = None
            isolation_score = np.nan
            isolation_anomaly = False
            previous_exceeded = None
            previous_prediction_time = None
            if pd.notna(actual):
                visible_energy.at[timestamp] = actual
        else:
            predicted = float(forecast_model.predict(model_features)[0])
            actual = scenario_energy.get(timestamp, np.nan)
            residual = float(actual - predicted) if pd.notna(actual) else np.nan
            consecutive = (
                previous_prediction_time == timestamp - pd.Timedelta(hours=1)
            )
            above = pd.notna(residual) and residual > upper
            below = pd.notna(residual) and residual < lower
            alert_type = None
            if consecutive and above and previous_exceeded == "overconsumption":
                alert_type = "overconsumption"
            elif consecutive and below and previous_exceeded == "underconsumption":
                alert_type = "underconsumption"
            isolation_score = np.nan
            isolation_anomaly = False

            if pd.notna(actual):
                visible_energy.at[timestamp] = actual
            previous_exceeded = (
                "overconsumption" if above else
                "underconsumption" if below else None
            )
            previous_prediction_time = timestamp

        records.append({
            "timestamp_local": timestamp,
            "predicted_kwh": predicted,
            "actual_kwh": actual,
            "residual_kwh": residual,
            "scenario_injected": timestamp in event_times,
            "injected_kwh": float(injected_kwh.at[timestamp]),
            "injected_temperature_delta_c": (
                temperature_delta_c if timestamp in event_times else 0.0
            ),
            "alert_type": alert_type,
            "isolation_score": isolation_score,
            "isolation_anomaly": isolation_anomaly,
        })

    results = pd.DataFrame.from_records(records).set_index("timestamp_local")
    if isolation_forest is not None:
        score_input = pd.DataFrame({
            "residual_kwh": results["residual_kwh"].fillna(0)
        })
        results["isolation_score"] = pd.Series(
            isolation_forest.score_samples(score_input),
            index=results.index,
        ).where(results["residual_kwh"].notna())
        isolation_exceeded = (
            results["isolation_score"].notna()
            & (results["isolation_score"] < isolation_threshold)
        )
        results["isolation_anomaly"] = (
            isolation_exceeded & isolation_exceeded.shift(1, fill_value=False)
        )
    work.index.name = "timestamp_local"
    return add_recommendations(work, results, alert_rule)


def scenario_metrics(results):
    """Calculer les indicateurs contre la vérité terrain de l'injection connue."""
    evaluated = results["actual_kwh"].notna()
    injected = results["scenario_injected"] & evaluated
    alerted = results["alert_type"].notna() & evaluated
    true_positive = int((injected & alerted).sum())
    false_positive = int((~results["scenario_injected"] & alerted & evaluated).sum())
    false_negative = int((injected & ~alerted).sum())
    precision = true_positive / (true_positive + false_positive) if true_positive + false_positive else 0.0
    recall = true_positive / (true_positive + false_negative) if true_positive + false_negative else 0.0
    detected = results.loc[injected & alerted, "injected_kwh"].sum()
    injected_energy = results.loc[injected, "injected_kwh"].sum()
    first_event = results.index[injected].min() if injected.any() else None
    detected_times = results.index[injected & alerted]
    delay_hours = (
        int((detected_times.min() - first_event).total_seconds() // 3600)
        if len(detected_times)
        else None
    )
    metrics = {
        "evaluated_hours": int(evaluated.sum()),
        "injected_hours": int(injected.sum()),
        "alert_hours": int(alerted.sum()),
        "true_positive_hours": true_positive,
        "scenario_only_false_positive_hours": false_positive,
        "missed_injection_hours": false_negative,
        "precision": precision,
        "recall": recall,
        "detection_delay_hours": delay_hours,
        "injected_energy_kwh": float(injected_energy),
        "injected_energy_in_alert_hours_kwh": float(detected),
        "interpretation": (
            "Métriques sur une injection artificielle connue; elles ne certifient "
            "pas la détection de pannes ni l'absence d'anomalies réelles hors scénario."
        ),
    }
    if "isolation_anomaly" in results:
        isolation_alerted = results["isolation_anomaly"] & evaluated
        isolation_true_positive = int((injected & isolation_alerted).sum())
        isolation_false_positive = int(
            (~results["scenario_injected"] & isolation_alerted & evaluated).sum()
        )
        isolation_false_negative = int(
            (injected & ~isolation_alerted).sum()
        )
        isolation_event_alerts = results.index[injected & isolation_alerted]
        metrics["isolation_forest"] = {
            "alert_hours": int(isolation_alerted.sum()),
            "true_positive_hours": isolation_true_positive,
            "scenario_only_false_positive_hours": isolation_false_positive,
            "missed_injection_hours": isolation_false_negative,
            "precision": (
                isolation_true_positive
                / (isolation_true_positive + isolation_false_positive)
                if isolation_true_positive + isolation_false_positive
                else 0.0
            ),
            "recall": (
                isolation_true_positive
                / (isolation_true_positive + isolation_false_negative)
                if isolation_true_positive + isolation_false_negative
                else 0.0
            ),
            "detection_delay_hours": (
                int(
                    (
                        isolation_event_alerts.min() - first_event
                    ).total_seconds()
                    // 3600
                )
                if len(isolation_event_alerts)
                else None
            ),
        }
    return metrics


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=ROOT / "outputs/dataset/measurements.csv")
    parser.add_argument("--model", type=Path, default=ROOT / "outputs/models/forecast_model.joblib")
    parser.add_argument("--rule", type=Path, default=ROOT / "outputs/models/alert_rule.json")
    parser.add_argument("--output", type=Path, default=ROOT / "outputs/replays")
    parser.add_argument(
        "--scenario",
        choices=("hvac_overconsumption", "heatwave"),
        default="hvac_overconsumption",
    )
    parser.add_argument("--start", default=str(DEFAULT_START))
    parser.add_argument("--end", default=str(DEFAULT_END))
    parser.add_argument("--scenario-start", default="2017-08-15 08:00:00")
    parser.add_argument("--duration-hours", type=int, default=24)
    parser.add_argument("--additional-kwh", type=float)
    parser.add_argument("--temperature-delta-c", type=float, default=8.0)
    args = parser.parse_args()

    dataset = pd.read_csv(args.dataset)
    artifact = joblib.load(args.model)
    alert_rule = json.loads(args.rule.read_text(encoding="utf-8"))
    isolation_forest = None
    if alert_rule.get("isolation_forest") is not None:
        isolation_path = args.model.with_name(
            alert_rule["isolation_forest"]["model_file"]
        )
        isolation_forest = joblib.load(isolation_path)
    start, end = pd.Timestamp(args.start), pd.Timestamp(args.end)
    if args.duration_hours <= 0:
        parser.error("--duration-hours doit être supérieur à zéro")
    scenario_start = pd.Timestamp(args.scenario_start)
    scenario_end = scenario_start + pd.Timedelta(hours=args.duration_hours - 1)
    default_additional_kwh = (
        8.0 if args.scenario == "hvac_overconsumption" else 4.0
    )
    scenario = {
        "name": args.scenario,
        "start": str(scenario_start),
        "end": str(scenario_end),
        "additional_kwh": (
            args.additional_kwh
            if args.additional_kwh is not None
            else default_additional_kwh
        ),
    }
    if args.scenario == "heatwave":
        scenario["temperature_delta_c"] = args.temperature_delta_c

    results = replay(
        dataset,
        artifact["model"],
        alert_rule,
        scenario,
        start,
        end,
        isolation_forest,
    )
    metrics = scenario_metrics(results)
    args.output.mkdir(parents=True, exist_ok=True)
    predictions_path = args.output / f"{args.scenario}_predictions.csv"
    metrics_path = args.output / f"{args.scenario}_metrics.json"
    results.to_csv(predictions_path)
    metrics_path.write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(metrics, ensure_ascii=False, indent=2))
    print(f"Résultats sauvegardés : {predictions_path} et {metrics_path}")


if __name__ == "__main__":
    main()
