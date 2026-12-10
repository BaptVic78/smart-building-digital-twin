# Architecture technique du prototype

État : 10 décembre 2026. Cette architecture décrit le démonstrateur livré,
pas une architecture IoT ou cloud de production.
Responsables prévus dans la feuille de route : Kamil BENJELLOUN et Yvan Bonival
FEUGANG KATCHESSIPO.

## Vue d’ensemble

```text
BDG2 + configuration
        │
        ▼
twin.prepare ──► exports locaux + métadonnées + manifeste
        │
        ├──► twin.training ──► modèle + seuils + Isolation Forest
        │                           │
        └──► dashboard.data         ▼
                              twin.replay (heure par heure)
                                  │
                        prévision avant révélation
                                  │
                 résidu = observé − prédit, après révélation
                                  │
                    alerte persistante + recommandation
                                  │
                 traces locales ─► dashboard Streamlit

Vague de chaleur simulée ─► twin.impact ─► comparaison confort/énergie/coût
```

## Sources et dataset

- Source principale : données horaires BDG2 du bâtiment de bureaux
  `Hog_office_Miriam`, 2016–2017.
- Dataset final : table `measurements`, 17 544 lignes et 25 colonnes.
- Les exports sont générés sous `outputs/dataset/`. Un manifeste SHA-256
  contrôle l’intégrité des exports et métadonnées.
- Électricité et météo sont issues des historiques; occupation, température
  intérieure et énergie thermique HVAC sont simulées. `anomaly_label` reste NULL.
- Horodatages conservés en heure locale naïve US/Central; les événements DST
  affectés sont signalés et exclus des fenêtres de prédiction concernées.

La préparation et les règles de temps sont détaillées dans
[methodologie.md](methodologie.md).

## Prévision et détection

Le contrat d’entraînement utilise dix variables :

`hour`, `dayofweek`, `month`, `is_weekend`,
`consumption_lag_1h_kwh`, `consumption_lag_24h_kwh`,
`consumption_lag_168h_kwh`, `consumption_mean_24h_kwh`,
`consumption_mean_168h_kwh`, `outdoor_temperature_lag_1h_c`.

Les modèles Ridge, LightGBM et XGBoost sont comparés aux baselines de
persistance et de moyennes mobiles. Les partitions sont chronologiques :
train 2016, validation janvier–juin 2017, test juillet–décembre 2017.
Le modèle appris est sélectionné sur MAE de validation seulement.

Le résidu est `actual_kwh - predicted_kwh`. Les seuils de résidus sont calibrés
aux quantiles 1 % et 99 % sur validation, et requièrent deux heures
consécutives du même côté. Les trous horaires interrompent les alertes.
Isolation Forest est entraîné sur train et calibré sur validation.

## Rejeu et recommandations

`twin.replay` avance heure par heure : il construit les features disponibles,
produit la prévision, révèle ensuite la cible simulée/observée et met à jour
l’historique. Les injections portent sur une copie et sont limitées à la
partition test. Les scénarios sont la surconsommation HVAC et la vague de
chaleur.

`twin.recommendations` associe à une alerte persistante une action de
vérification, son motif, un niveau de signal et ses limites. Température
intérieure et occupation restent identifiées comme simulées. Aucune commande
automatique n’est envoyée.

`twin.impact` compare un scénario chaleur avec/sans changement hypothétique de
consigne, en utilisant le modèle thermique monozone. COP, tarif et paramètres
thermiques sont des hypothèses; énergie électrique et coût sont des estimations.
Le détecteur ne déclenche pas l’action de cette simulation.

Les schémas de persistance prévus et les limites sont décrits dans
[schema_rejeu.md](schema_rejeu.md); les traces locales ne sont pas écrites dans
les tables Supabase.

## Interface et exécution

`app.py` orchestre Streamlit; `dashboard.data` valide et charge les exports
locaux; `dashboard.scenarios` lit et produit les traces de démonstration.
L’interface inclut historique, simulation, qualité, prévision, alertes,
recommandations, scénarios et données d’entraînement. Le suivi opérationnel
affiche des historiques, pas un flux direct.

Commandes principales :

```bash
python -m twin prepare --from-dump data/imports/supabase/donnees.sql
python -m twin.training
python -m streamlit run app.py
```

La génération d’exports peut aussi utiliser les CSV BDG2 configurés. Les
résultats de modèles et de scénarios sont locaux et exclus de Git. Aucun service
MQTT, capteur live, BIM 3D ou déploiement cloud n’est implémenté dans ce MVP.

## Limites d’exploitation

- Pas de vérité terrain réelle pour des pannes ou anomalies.
- Un seul bâtiment et une période d’historique limitée.
- Aucune calibration des paramètres thermiques ou de l’occupation sur le site.
- Aucun connecteur temps réel, commande HVAC ou déploiement en production.
- La reproductibilité a été vérifiée dans l’environnement local Python 3.13.14;
  Python 3.12 reste à certifier.

Pour la traçabilité des résultats et les cas négatifs, consulter le
[rapport de test](rapport_de_test.md) et le
[registre des risques](registre_des_risques.md).
