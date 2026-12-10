"""Recommandations prudentes associées aux alertes du rejeu."""

import pandas as pd


CONTEXT_COLUMNS = {
    "outdoor_temperature_processed_c": "outdoor_temperature_c",
    "indoor_temperature_c": "indoor_temperature_simulated_c",
    "occupants": "occupants_simulated",
    "hvac_thermal_energy_kwh": "hvac_thermal_energy_simulated_kwh",
    "context_is_simulated": "context_is_simulated",
    "temperature_imputed": "weather_temperature_imputed",
}


def add_recommendations(measurements, results, alert_rule):
    """Joindre le contexte et produire une vérification prudente par alerte."""
    if "alert_type" not in results or "residual_kwh" not in results:
        raise ValueError("Le rejeu doit fournir le type d'alerte et le résidu")

    frame = measurements.copy()
    if "timestamp_local" not in frame and frame.index.name == "timestamp_local":
        frame = frame.reset_index()
    if "timestamp_local" not in frame:
        raise ValueError("Colonne de contexte absente: timestamp_local")
    frame["timestamp_local"] = pd.to_datetime(frame["timestamp_local"], errors="raise")
    if frame["timestamp_local"].duplicated().any():
        raise ValueError("Horodatages dupliqués dans le contexte des recommandations")
    context = frame.set_index("timestamp_local").reindex(results.index)
    enriched = results.copy()
    for source, destination in CONTEXT_COLUMNS.items():
        if source in context:
            enriched[destination] = context[source]

    actions = []
    reasons = []
    confidence = []
    limitations = []
    for timestamp, row in enriched.iterrows():
        alert_type = row["alert_type"]
        isolation_alert = bool(row.get("isolation_anomaly", False))
        if pd.isna(alert_type) and not isolation_alert:
            actions.append(None)
            reasons.append(None)
            confidence.append(None)
            limitations.append(None)
            continue

        if alert_type == "overconsumption":
            threshold = float(
                alert_rule["rules"]["overconsumption"]["threshold_kwh"]
            )
            residual = float(row["residual_kwh"])
            reason = (
                f"Surconsommation potentielle persistante : résidu "
                f"{residual:+.2f} kWh au-dessus du seuil {threshold:+.2f} kWh."
            )
            action = (
                "Vérifier la consigne, les horaires HVAC et la cohérence de la "
                "sonde; si l'écart persiste, demander une inspection technique."
            )
        elif alert_type == "underconsumption":
            threshold = float(
                alert_rule["rules"]["underconsumption"]["threshold_kwh"]
            )
            residual = float(row["residual_kwh"])
            reason = (
                f"Sous-consommation potentielle persistante : résidu "
                f"{residual:+.2f} kWh sous le seuil {threshold:+.2f} kWh."
            )
            action = (
                "Vérifier la qualité du compteur et les horaires de fonctionnement; "
                "faire contrôler l'équipement si le signal se confirme."
            )
        else:
            isolation_rule = alert_rule["isolation_forest"]
            score = float(row["isolation_score"])
            reason = (
                f"Résidu atypique pendant deux heures : score Isolation Forest "
                f"{score:.4f}, inférieur au seuil de validation "
                f"{isolation_rule['score_threshold']:.4f}."
            )
            action = (
                "Examiner la courbe de consommation et vérifier les mesures, "
                "la météo et les horaires avant toute inspection technique."
            )

        outdoor = row.get("outdoor_temperature_c")
        if pd.notna(outdoor):
            weather_context = (
                f" Température extérieure de contexte : {float(outdoor):.1f} °C."
            )
        else:
            weather_context = " Température extérieure de contexte indisponible."
        indoor = row.get("indoor_temperature_simulated_c")
        if pd.notna(indoor):
            weather_context += (
                f" Température intérieure simulée : {float(indoor):.1f} °C."
            )
        occupancy = row.get("occupants_simulated")
        if pd.notna(occupancy):
            weather_context += f" Occupation simulée : {int(occupancy)} personnes."
        imputed = row.get("weather_temperature_imputed", False)
        if pd.notna(imputed) and bool(imputed):
            weather_context += " La température extérieure a été imputée."
        temperature_delta = row.get("injected_temperature_delta_c", 0.0)
        if pd.notna(temperature_delta) and float(temperature_delta) != 0:
            weather_context += (
                f" Injection de scénario : +{float(temperature_delta):.1f} °C."
            )

        actions.append(action)
        reasons.append(reason + weather_context)
        confidence.append("modérée")
        limitations.append(
            "Niveau du signal, pas une probabilité de panne. La température "
            "intérieure et l'occupation sont simulées; la météo extérieure est "
            "traitée et peut être imputée ou injectée dans un scénario. La cause "
            "doit être confirmée par un exploitant. Aucune commande automatique "
            "n'est envoyée."
        )

    enriched["recommendation_action"] = actions
    enriched["recommendation_reason"] = reasons
    enriched["recommendation_confidence"] = confidence
    enriched["recommendation_limit"] = limitations
    return enriched
