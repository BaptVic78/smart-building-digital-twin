# Architecture technique du prototype

État : 12 décembre 2026. Le dépôt décrit un prototype Streamlit local, pas une
architecture IoT, GTB ou cloud de production. Les mesures historiques et les
hypothèses simulées sont distinguées dans l'interface et dans les données.

## Chaîne de traitement

```text
BDG2 (CSV) ou dump PostgreSQL fourni
              │
              ▼
       python -m twin prepare
              │
              ▼
      exports locaux ignorés par Git
         ┌────┴───────────────┐
         ▼                    ▼
 twin.training           twin.reference
benchmark prévision      surveillance opérateur
XGBoost retenu           LightGBM calendrier/météo H-1
(validation)             train + seuil validation
         └─────────┬──────────┘
                   ▼
       app.py / dashboard.operator
                   │
    tic : prévoir → révéler → évaluer
                   │
      alerte prudente et graphe local
```

La préparation et les chemins d'entrée sont décrits dans le [README](../README.md).
Les contrats de données et les règles temporelles sont dans
[methodologie.md](methodologie.md).

## Données et causalité

- Source : historiques horaires BDG2 de 2016-2017, préparés en table locale
  `measurements`. Les CSV et exports sont locaux et non versionnés.
- Les variables calendaires décrivent l'heure cible. Le benchmark adaptatif peut
  utiliser les lags et moyennes de consommation strictement antérieurs.
- La référence de surveillance indépendante utilise le calendrier et la météo
  H-1 disponible avant la cible; elle n'utilise ni lags de consommation, ni
  l'injection simulée, ni une valeur future.
- À chaque tic du rejeu, la référence est calculée avant de révéler la mesure.
  L'injection HVAC éventuelle s'applique ensuite à la copie en mémoire, puis
  le résidu et le moniteur sont actualisés.
- Les trous et les heures DST ambiguës affectent les variables et interrompent
  les séquences d'alerte; aucune valeur future ne sert à compléter l'heure.
- L'occupation et les variables thermiques calculées sont des simulations, pas
  des mesures réelles du bâtiment. `anomaly_label` est inconnu (NULL).

## Modèles et surveillance

`twin.training` compare des baselines, Ridge, LightGBM et XGBoost avec des
partitions temporelles : train 2016, validation janvier-juin 2017, test
juillet-décembre 2017. Le modèle de benchmark est choisi selon la validation;
les résultats XGBoost rapportés dans les documents sont des métriques de ce
benchmark indépendant.

`twin.reference` ajuste une référence LightGBM non adaptative sur train avec
calendrier et température extérieure H-1, puis calibre le seuil positif sur
les résidus de validation. Le test reste réservé à l'évaluation. Le moniteur
exige deux heures consécutives au-dessus du seuil; une lacune casse la séquence.
Calibration ou données absentes rendent la surveillance indisponible ou
insuffisante, jamais « normale ». Une alerte demande une vérification humaine;
elle ne pose pas de diagnostic et ne déclenche aucune commande.

Les règles complètes et les résultats de rejeu figurent dans
[surveillance_operateur.md](surveillance_operateur.md). Les résultats historiques
du benchmark antérieur sont gardés dans le [rapport de test](rapport_de_test.md)
et identifiés comme tels.

## Rejeu et périmètre fonctionnel

La vue Pilotage rejoue les exports horaires locaux et affiche la consommation
révélée, la référence attendue, leur écart, la température extérieure et le
statut du moniteur. L'horizon graphique est 24 h, 7, 30 ou 90 jours; la borne
est l'heure effectivement rejouée. Le changement de fenêtre ne déplace pas le
curseur. Le rafraîchissement de l'horloge s'effectue dans un fragment Streamlit.

La seule injection de la vue est **Surconsommation HVAC** : ajout simulé de
1 à 10 kWh à la consommation électrique totale par heure, 8 par défaut, pendant
24 heures au plus. Le taux peut changer pour l'heure suivante non traitée et
la séquence peut être arrêtée séparément du rejeu. Les données sources restent
intactes; aucune sous-mesure CVC ni action sur l'installation n'est simulée.

`twin.impact` conserve des calculs thermiques génériques et leurs résultats
historiques, mais ce parcours n'est pas proposé comme scénario du dashboard ni
comme diagnostic opérationnel.

## Dépendances et exécution

Les exports et modèles sont générés sous `outputs/`, ignoré par Git. Après
préparation des CSV ou du dump, les commandes reproductibles sont :

```bash
python -m twin prepare
python -m twin load --dry-run
python -m twin.training
python -m twin.reference
python -m unittest discover -s tests -v
python -m streamlit run app.py
```

Aucun service MQTT, capteur live, écriture Supabase, BIM 3D ou déploiement cloud
n'est fourni. Le schéma SQL décrit un contrat futur, pas une connexion active.