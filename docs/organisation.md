# Organisation du dépôt

## État du dépôt — 12 décembre 2026

La version courante ajoute la vue de rejeu dans `dashboard/operator.py`, les règles de surveillance dans `twin/reference.py`, les tests associés et le thème sombre `.streamlit/config.toml`. `data/`, `outputs/`, `.venv/`, `.bdg2-source/` et les secrets restent locaux et exclus de Git. Le dashboard ne propose qu'une injection HVAC simulée. Les résultats antérieurs sont conservés comme preuves historiques datées.

Rangement effectué le 14 octobre 2026. La racine conserve les points d’entrée ;
le code, les sources, la documentation et les résultats ont leurs dossiers dédiés.

```text
smart-building-digital-twin/
├── README.md                         démarrage et commandes
├── app.py                            point d’entrée Streamlit
├── config.json                       sources et paramètres
├── requirements.txt                  dépendances actives
├── .env.example                      modèle de secrets sans identifiants
├── twin/                             préparation, entraînement, rejeu, impact et exports
├── dashboard/                        lecture des données et scénarios de démonstration
├── tests/                            vérifications automatisées
├── notebooks/
│   ├── 03_modeles_reference.ipynb     modèles et calibration des alertes
│   └── 01_selection_batiment.ipynb    exploration et justification du choix de Miriam
├── sql/
│   └── schema.sql                    schéma PostgreSQL complet
├── docs/
│   ├── organisation.md               ce plan et les possibilités de nettoyage
│   ├── contexte.md                   cadrage, décisions et historique du projet
│   ├── methodologie.md               contrat des données et hypothèses
│   ├── validation.md                 résultats des vérifications
│   ├── plan_de_test.md               protocoles et critères M1–M5
│   ├── rapport_de_test.md            mesures, résultats et limites
│   ├── registre_des_risques.md       risques, contrôles et résiduels
│   ├── architecture_technique.md    architecture locale du prototype
│   ├── post_mortem.md                bilan factuel et retour d’équipe à compléter
│   ├── support_soutenance.md         storyboard et déroulé de démonstration
│   ├── references/                   documents de référence locaux
│   └── archives/                     anciens documents et dépendances historiques
├── data/                             sources locales, exclues de Git
│   ├── imports/supabase/
│   │   ├── donnees.sql               export source utilisé pour régénérer la base
│   │   └── structure.sql             ancien schéma, conservé pour référence
│   ├── metadata/                     métadonnées BDG2 si téléchargées
│   ├── meters/raw/                   électricité BDG2 si téléchargée
│   └── weather/                      météo BDG2 si téléchargée
└── outputs/                          résultats générés, exclus de Git
    ├── dataset/                      base finale, exports, métadonnées et manifeste
    ├── selection_batiment/                  graphiques et diagnostics si exécutés
    ├── deployment/                   rapport de vérification du chargement distant
    └── archives/                     anciennes métadonnées de génération
```

Les dossiers BDG2 et diagnostics sont créés uniquement quand les données ou les
commandes correspondantes sont disponibles. Le portfolio PDF dans
`docs/references/` reste local ; il n’est pas publié sur GitHub.

## Fichiers de travail à conserver

- `app.py`, `dashboard/`, `twin/`, `config.json`, `requirements.txt`, `.streamlit/config.toml`, `sql/` et `tests/` forment le produit, ses paramètres, son thème et ses vérifications.
- `twin.training` produit le benchmark de prévision; `twin.reference` produit séparément le modèle et le seuil LightGBM de surveillance. La logique de rejeu de l'interface se trouve dans `dashboard/operator.py` et `twin/replay.py`.
- `notebooks/` documente les analyses et graphiques d'origine; il n'est pas requis par le démarrage Streamlit.
- Les CSV BDG2 locaux sont dans `data/`; un clone neuf doit les obtenir ou utiliser le dump fourni par l'utilisateur selon le README. Aucun brut n'est versionné.
- `outputs/` contient les exports, modèles et résultats générés que l'application utilise. Ils sont ignorés par Git et doivent être reconstruits sur un clone propre.
- `.bdg2-source/` contient une copie locale du jeu amont; `.venv/` contient l'environnement Python. Aucun des deux ne fait partie de la livraison.
- `.git/` contient l'historique du checkout. Les références et rapports du portfolio sont conservés; aucun fichier PDF privé ne doit être ajouté.
## Nettoyage effectué et fichiers facultatifs

| Élément | État et utilité |
|---|---|
| Quatre exports portant ` 2` identiques aux fichiers officiels | Supprimés après comparaison SHA-256 : CSV, JSON, SQLite et rapport qualité |
| Deux versions antérieures de métadonnées/manifeste | Rangées dans `outputs/archives/provenance-2026-10-14/` ; facultatives |
| `__pycache__/`, `.ruff_cache/`, `.pytest_cache/`, `.ipynb_checkpoints/`, `.DS_Store` | Caches ou métadonnées locales ; supprimables et exclus de Git |
| `docs/archives/requirements-notebook-original.txt` | Ancien état de dépendances, non utilisé ; supprimable si l’historique n’est plus souhaité |
| `data/imports/supabase/structure.sql` | Ancien schéma à quatre tables ; facultatif pour la nouvelle préparation |
| `outputs/selection_batiment/` | Graphiques et diagnostics régénérables, si le dossier existe |
| `outputs/dataset/` complet | Régénérable depuis les sources ; utilisé actuellement par l’application |
| `.venv/` | Recréable depuis `requirements.txt` ; conserver pour continuer à lancer le projet immédiatement |

Le portfolio, les données brutes, les sorties utiles du notebook et l’historique
Git ont été conservés. Les deux fichiers d’ancienne provenance archivés ne forment
pas un dataset autonome : ils servent uniquement de trace historique.

## Régénérer les résultats

Depuis la racine, avec l’environnement activé :

```bash
python -m twin prepare --from-dump data/imports/supabase/donnees.sql
python -m twin load --dry-run
```

Les résultats sont écrits dans `outputs/dataset/`. Les paramètres `output` et
`diagnostics_output` de `config.json` définissent les destinations. Les sources
et documents de référence restent dans leurs dossiers respectifs.

## Rangement du 26 octobre 2026

Le travail actif est `notebooks/03_modeles_reference.ipynb`, avec
`outputs/dataset/` en entrée et `outputs/models/` pour le modèle et les règles.
Le code applicatif reste dans `twin/`, `dashboard/` et `app.py`.

Les anciennes tables placées directement dans `outputs/` et les anciennes
baselines ont été déplacées dans `outputs/archives/avant-modelisation/`.
Les diagnostics exploratoires sont regroupés dans `outputs/selection_batiment/`,
avec les CSV par bâtiment dans `mensuel/`. La configuration des futurs diagnostics
pointe vers ce nouveau dossier. Aucun fichier de données n'a été supprimé.

Les chemins du dataset actif et du modèle restent identiques. Les fichiers
`alert_rule.json` et `forecast_model.joblib` sont des sorties générées locales,
exclues de Git. Le plan des notebooks est décrit dans `notebooks/README.md`.

## État après suppression des sorties facultatives

Les anciennes sorties dans `outputs/archives/`, les diagnostics de sélection
et les caches locaux ont été supprimés après le rangement ci-dessus.
`outputs/` conserve le dataset complet, les modèles et son README local.
Ces suppressions ne retirent aucun module de `twin/`.
La commande `diagnose` recrée les diagnostics si nécessaire ; elle écrit désormais
les CSV mensuels dans `outputs/selection_batiment/mensuel/`.

## Extraction de l'entraînement

`twin/training.py` centralise la préparation des variables, les baselines,
Ridge/LightGBM/XGBoost, l'évaluation, les résidus et la calibration.
`twin/replay.py` réalise le rejeu causal local et les injections de scénarios.
`twin/recommendations.py` associe des vérifications prudentes aux alertes;
`twin/impact.py` compare les effets simulés d'une adaptation HVAC.
Le notebook 03 appelle les fonctions d'entraînement et conserve la visualisation.
L'entraînement autonome s'exécute avec `python -m twin.training` ; l'évaluation
sur test est facultative (`--evaluate-test`). Le rejeu écrit des résultats locaux
et n'effectue aucun accès à Supabase. L'action simulée dans `twin/impact.py`
n'est pas déclenchée automatiquement par une alerte.

## Évolution locale du schéma — 26 octobre 2026

Le dataset local est renommé `measurements`, sans changement des 25 colonnes,
des valeurs ou des règles temporelles. À cette date, Ridge/XGBoost et les règles
étaient entraînés/calibrés ; cet état est historique.
La base Supabase reste inchangée à ce stade. Le schéma cible ajoute `replay_runs`,
`predictions` et `alerts`. La procédure de transition et le contrat de disponibilité sont
présentés dans [schema_rejeu.md](schema_rejeu.md).
