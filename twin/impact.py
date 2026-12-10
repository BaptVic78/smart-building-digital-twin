"""Comparaison locale des impacts d'une vague de chaleur avec et sans adaptation."""

import argparse
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from .simulation import thermal

ROOT = Path(__file__).resolve().parents[1]
COMFORT_MIN_C = 19.0
COMFORT_MAX_C = 23.0


def _simulate_thermal_profile(
    timestamps,
    outdoor_temperature,
    occupants,
    parameters,
    initial_temperature_c,
    action_start,
    adapted_cooling_c,
):
    indoor = []
    hvac_thermal = []
    current_temperature = float(initial_temperature_c)
    for timestamp, outdoor, count in zip(
        timestamps, outdoor_temperature, occupants
    ):
        step_parameters = {
            **parameters,
            "initial_c": current_temperature,
        }
        if action_start is not None and timestamp >= action_start:
            step_parameters["cooling_c"] = adapted_cooling_c
        states, energy = thermal(
            np.asarray([outdoor], dtype=float),
            np.asarray([count], dtype=float),
            step_parameters,
        )
        current_temperature = float(states[0])
        indoor.append(current_temperature)
        hvac_thermal.append(float(energy[0]))
    return np.asarray(indoor), np.asarray(hvac_thermal)


def _profile_metrics(indoor, hvac_thermal, evaluation_mask, cop, tariff):
    temperatures = indoor[evaluation_mask]
    thermal_energy = np.abs(hvac_thermal[evaluation_mask])
    outside_comfort = (
        (temperatures < COMFORT_MIN_C) | (temperatures > COMFORT_MAX_C)
    )
    degree_hours = (
        np.maximum(COMFORT_MIN_C - temperatures, 0)
        + np.maximum(temperatures - COMFORT_MAX_C, 0)
    )
    thermal_kwh = float(thermal_energy.sum())
    electricity_kwh = thermal_kwh / cop
    return {
        "hours_outside_comfort_19_23_c": int(outside_comfort.sum()),
        "comfort_degree_hours": float(degree_hours.sum()),
        "indoor_temperature_min_c": float(temperatures.min()),
        "indoor_temperature_max_c": float(temperatures.max()),
        "hvac_thermal_energy_kwh": thermal_kwh,
        "estimated_electricity_kwh": electricity_kwh,
        "estimated_cost": electricity_kwh * tariff,
    }


def compare_heatwave_impact(
    dataset,
    scenario_start,
    duration_hours,
    temperature_delta_c,
    thermal_parameters,
    cop=3.0,
    tariff_per_kwh=0.20,
    recovery_hours=24,
    adaptation_delay_hours=2,
    adapted_cooling_c=23.0,
):
    """Comparer un même épisode météo avec régulation nominale et action opérateur."""
    required = {
        "timestamp_local",
        "outdoor_temperature_processed_c",
        "occupants",
        "indoor_temperature_c",
        "training_split",
    }
    if missing := required.difference(dataset.columns):
        raise ValueError(f"Colonnes absentes pour la simulation d'impact: {sorted(missing)}")
    scenario_start = pd.Timestamp(scenario_start)
    temperature_delta_c = float(temperature_delta_c)
    cop = float(cop)
    tariff_per_kwh = float(tariff_per_kwh)
    if (
        pd.isna(scenario_start)
        or scenario_start.tzinfo is not None
        or scenario_start != scenario_start.floor("h")
        or not isinstance(duration_hours, int)
        or duration_hours <= 0
        or not isinstance(recovery_hours, int)
        or recovery_hours < 0
        or not isinstance(adaptation_delay_hours, int)
        or adaptation_delay_hours < 0
        or not math.isfinite(temperature_delta_c)
        or temperature_delta_c <= 0
        or not math.isfinite(cop)
        or cop <= 0
        or not math.isfinite(tariff_per_kwh)
        or tariff_per_kwh < 0
    ):
        raise ValueError("Paramètres de scénario ou de calcul invalides")

    nominal_cooling_c = float(thermal_parameters["cooling_c"])
    adapted_cooling_c = float(adapted_cooling_c)
    if (
        not math.isfinite(adapted_cooling_c)
        or not COMFORT_MIN_C <= adapted_cooling_c <= COMFORT_MAX_C
        or adapted_cooling_c >= nominal_cooling_c
    ):
        raise ValueError(
            "La consigne adaptée doit être comprise entre 19 et 23 °C "
            "et inférieure à la consigne nominale"
        )

    frame = dataset.copy()
    frame["timestamp_local"] = pd.to_datetime(
        frame["timestamp_local"], errors="raise"
    )
    if frame["timestamp_local"].duplicated().any():
        raise ValueError("Horodatages dupliqués pour la simulation d'impact")
    frame = frame.set_index("timestamp_local").sort_index()
    if frame.index.tz is not None:
        raise ValueError("La simulation attend des heures locales sans fuseau")

    scenario_end = scenario_start + pd.Timedelta(hours=duration_hours - 1)
    action_start = scenario_start + pd.Timedelta(hours=adaptation_delay_hours)
    evaluation_end = scenario_end + pd.Timedelta(hours=recovery_hours)
    simulation_start = scenario_start - pd.Timedelta(hours=24)
    timestamps = pd.date_range(simulation_start, evaluation_end, freq="h")
    if not timestamps.isin(frame.index).all():
        raise ValueError("Données horaires absentes dans la fenêtre de simulation")
    if not frame.loc[timestamps, "training_split"].eq("test").all():
        raise ValueError("La comparaison d'impact doit rester dans la partition test")

    segment = frame.loc[timestamps]
    outdoor = pd.to_numeric(
        segment["outdoor_temperature_processed_c"], errors="coerce"
    ).to_numpy(dtype=float)
    occupants = pd.to_numeric(segment["occupants"], errors="coerce").to_numpy(
        dtype=float
    )
    if not np.isfinite(outdoor).all() or not np.isfinite(occupants).all():
        raise ValueError("Météo ou occupation simulée incomplète dans la fenêtre")
    initial_temperature = float(
        frame.loc[simulation_start - pd.Timedelta(hours=1), "indoor_temperature_c"]
    )
    if not math.isfinite(initial_temperature):
        raise ValueError("Température initiale simulée indisponible")

    event_mask = (timestamps >= scenario_start) & (timestamps <= scenario_end)
    evaluation_mask = (timestamps >= scenario_start) & (
        timestamps <= evaluation_end
    )
    heatwave_outdoor = outdoor.copy()
    heatwave_outdoor[event_mask] += temperature_delta_c
    action_times = timestamps >= action_start

    normal_without_action, normal_energy_without_action = _simulate_thermal_profile(
        timestamps,
        outdoor,
        occupants,
        thermal_parameters,
        initial_temperature,
        None,
        adapted_cooling_c,
    )
    normal_with_action, normal_energy_with_action = _simulate_thermal_profile(
        timestamps,
        outdoor,
        occupants,
        thermal_parameters,
        initial_temperature,
        action_start,
        adapted_cooling_c,
    )
    heat_without_action, energy_without_action = _simulate_thermal_profile(
        timestamps,
        heatwave_outdoor,
        occupants,
        thermal_parameters,
        initial_temperature,
        None,
        adapted_cooling_c,
    )
    heat_with_action, energy_with_action = _simulate_thermal_profile(
        timestamps,
        heatwave_outdoor,
        occupants,
        thermal_parameters,
        initial_temperature,
        action_start,
        adapted_cooling_c,
    )

    normal_metrics = _profile_metrics(
        normal_without_action,
        normal_energy_without_action,
        evaluation_mask,
        cop,
        tariff_per_kwh,
    )
    no_action_metrics = _profile_metrics(
        heat_without_action,
        energy_without_action,
        evaluation_mask,
        cop,
        tariff_per_kwh,
    )
    with_action_metrics = _profile_metrics(
        heat_with_action,
        energy_with_action,
        evaluation_mask,
        cop,
        tariff_per_kwh,
    )
    normal_action_metrics = _profile_metrics(
        normal_with_action,
        normal_energy_with_action,
        evaluation_mask,
        cop,
        tariff_per_kwh,
    )

    rows = pd.DataFrame({
        "outdoor_temperature_normal_c": outdoor,
        "outdoor_temperature_heatwave_c": heatwave_outdoor,
        "occupants_simulated": occupants,
        "indoor_temperature_no_adaptation_c": heat_without_action,
        "indoor_temperature_with_adaptation_c": heat_with_action,
        "hvac_thermal_energy_no_adaptation_kwh": energy_without_action,
        "hvac_thermal_energy_with_adaptation_kwh": energy_with_action,
        "adaptation_active": action_times,
        "heatwave_active": event_mask,
        "comfort_violation_no_adaptation": (
            (heat_without_action < COMFORT_MIN_C)
            | (heat_without_action > COMFORT_MAX_C)
        ),
        "comfort_violation_with_adaptation": (
            (heat_with_action < COMFORT_MIN_C)
            | (heat_with_action > COMFORT_MAX_C)
        ),
    }, index=timestamps)

    return rows, {
        "scenario": {
            "name": "heatwave",
            "start": str(scenario_start),
            "end": str(scenario_end),
            "temperature_delta_c": float(temperature_delta_c),
            "recovery_hours": recovery_hours,
        },
        "comparison_window": {
            "start": str(scenario_start),
            "end": str(evaluation_end),
            "duration_hours": int(evaluation_mask.sum()),
        },
        "adaptation": {
            "action": "Après vérification par l'exploitant, régler la consigne "
            "de refroidissement à 23 °C.",
            "action_assumed_at": str(action_start),
            "delay_after_scenario_start_hours": adaptation_delay_hours,
            "trigger": (
                "Hypothèse de scénario, pas une alerte automatique : le détecteur "
                "n'a pas détecté la vague de chaleur testée."
            ),
        },
        "without_adaptation": no_action_metrics,
        "with_adaptation": with_action_metrics,
        "normal_weather_reference": normal_metrics,
        "normal_weather_with_same_action_timing": normal_action_metrics,
        "comparison_with_adaptation": {
            "comfort_hours_reduced": (
                no_action_metrics["hours_outside_comfort_19_23_c"]
                - with_action_metrics["hours_outside_comfort_19_23_c"]
            ),
            "comfort_degree_hours_reduced": (
                no_action_metrics["comfort_degree_hours"]
                - with_action_metrics["comfort_degree_hours"]
            ),
            "additional_hvac_thermal_energy_kwh": (
                with_action_metrics["hvac_thermal_energy_kwh"]
                - no_action_metrics["hvac_thermal_energy_kwh"]
            ),
            "additional_estimated_electricity_kwh": (
                with_action_metrics["estimated_electricity_kwh"]
                - no_action_metrics["estimated_electricity_kwh"]
            ),
            "additional_estimated_cost": (
                with_action_metrics["estimated_cost"]
                - no_action_metrics["estimated_cost"]
            ),
            "heatwave_excess_hvac_thermal_energy_without_adaptation_kwh": (
                no_action_metrics["hvac_thermal_energy_kwh"]
                - normal_metrics["hvac_thermal_energy_kwh"]
            ),
            "heatwave_excess_hvac_thermal_energy_with_adaptation_kwh": (
                with_action_metrics["hvac_thermal_energy_kwh"]
                - normal_action_metrics["hvac_thermal_energy_kwh"]
            ),
            "heatwave_excess_estimated_electricity_without_adaptation_kwh": (
                no_action_metrics["estimated_electricity_kwh"]
                - normal_metrics["estimated_electricity_kwh"]
            ),
            "heatwave_excess_estimated_electricity_with_adaptation_kwh": (
                with_action_metrics["estimated_electricity_kwh"]
                - normal_action_metrics["estimated_electricity_kwh"]
            ),
        },
        "assumptions": {
            "thermal_model": "one-zone RC prototype from twin.simulation.thermal",
            "thermal_parameters": dict(thermal_parameters),
            "hvac_capacity_kw_thermal": float(thermal_parameters["hvac_kw"]),
            "nominal_cooling_setpoint_c": nominal_cooling_c,
            "adapted_cooling_setpoint_c": adapted_cooling_c,
            "initial_indoor_temperature_c": initial_temperature,
            "initial_temperature_source": "simulated dataset value one hour before warm-up",
            "pre_event_warmup_hours": 24,
            "comfort_range_c": [COMFORT_MIN_C, COMFORT_MAX_C],
            "cop_assumption": float(cop),
            "electricity_tariff_per_kwh": float(tariff_per_kwh),
            "occupancy_source": "simulated dataset",
            "weather_scenario": "outdoor temperature increased only during the event",
            "electricity_and_cost_are_estimates": True,
            "physical_parameters_validated_on_real_building": False,
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=ROOT / "outputs/dataset/measurements.csv")
    parser.add_argument("--config", type=Path, default=ROOT / "config.json")
    parser.add_argument("--output", type=Path, default=ROOT / "outputs/replays/heatwave_impact")
    parser.add_argument("--scenario-start", default="2017-08-15 08:00:00")
    parser.add_argument("--duration-hours", type=int, default=24)
    parser.add_argument("--temperature-delta-c", type=float, default=8.0)
    parser.add_argument("--recovery-hours", type=int, default=24)
    parser.add_argument("--adaptation-delay-hours", type=int, default=2)
    parser.add_argument("--adapted-cooling-c", type=float, default=23.0)
    parser.add_argument("--cop", type=float, default=3.0)
    parser.add_argument("--tariff-per-kwh", type=float, default=0.20)
    args = parser.parse_args()

    dataset = pd.read_csv(args.dataset)
    config = json.loads(args.config.read_text(encoding="utf-8"))
    hourly, metrics = compare_heatwave_impact(
        dataset,
        args.scenario_start,
        args.duration_hours,
        args.temperature_delta_c,
        config["thermal"],
        args.cop,
        args.tariff_per_kwh,
        args.recovery_hours,
        args.adaptation_delay_hours,
        args.adapted_cooling_c,
    )
    metrics_path = args.output.with_suffix(".json")
    metrics_path.parent.mkdir(parents=True, exist_ok=True)
    hourly.to_csv(args.output.with_suffix(".csv"))
    metrics_path.write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(metrics, ensure_ascii=False, indent=2))
    print(f"Résultats sauvegardés : {args.output.with_suffix('.csv')} et {metrics_path}")


if __name__ == "__main__":
    main()
