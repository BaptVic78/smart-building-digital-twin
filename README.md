# Jumeau numérique énergétique — PFE

Préparation des données du bâtiment de bureaux **Hog_office_Miriam** sur
2016–2017 et tableau de bord Streamlit. Le dataset contient la table
**`measurements` : une ligne par bâtiment et par heure**, soit 17 544 lignes
et 25 colonnes avec la configuration fournie. Le schéma Supabase ajoute
`replay_runs`, `predictions` et `alerts` pour le futur suivi des rejeux.

La consommation et la météo proviennent des historiques BDG2. L’occupation, la
température intérieure et l’énergie thermique HVAC sont simulées et signalées
comme telles. Le benchmark et l’entraînement à une heure sont centralisés dans
`twin/training.py` (le notebook `notebooks/03_modeles_reference.ipynb` conserve
les visualisations). Le dashboard propose le rejeu horaire et la démo de surconsommation HVAC.
Il n’y a ni flux temps réel ni commande de bâtiment.

Le prototype vise l'aide à la décision d'un responsable d'exploitation de
bureaux : il ne lit pas un flux temps réel et ne commande aucun équipement.
Le segment, la proposition de valeur et le benchmark sont des hypothèses à
valider avec des utilisateurs ; voir
[docs/positionnement-produit.md](docs/positionnement-produit.md).

Le plan des dossiers et les fichiers supprimables sont décrits dans
[docs/organisation.md](docs/organisation.md).

Le dossier de soutenance en cours comprend le
[plan de test](docs/plan_de_test.md), le [rapport de test](docs/rapport_de_test.md),
le [registre des risques](docs/registre_des_risques.md),
l’[architecture technique](docs/architecture_technique.md), le
[post-mortem](docs/post_mortem.md) et la
[trame de soutenance](docs/support_soutenance.md).

## 1. Installer

Depuis la racine du dépôt, utiliser Python 3.12 :

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Sous Windows PowerShell :

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## 2. Générer la base finale

Deux sources sont possibles. Une seule des deux commandes `prepare` est nécessaire.

### Depuis l’export Supabase existant

Placer l’export de données PostgreSQL au format COPY dans
`data/imports/supabase/donnees.sql` (créer le dossier si nécessaire) :

```bash
python -m twin prepare --from-dump data/imports/supabase/donnees.sql
python -m twin load --dry-run
```

Le fichier est lu comme des données : **son SQL n’est jamais exécuté**. Seules les
anciennes tables `public.buildings` et `public.historical_measurements` sont lues.
Les anciennes interpolations rétrospectives sont écartées : la température est
retraitée depuis l’original et le contexte simulé est régénéré selon `config.json`.
Les tables `auth` et `storage` ne sont pas importées. `structure.sql` n’est pas requis.

### Depuis les trois CSV BDG2

Sous Windows PowerShell, si ces CSV ne sont pas déjà présents :

```powershell
$env:GIT_LFS_SKIP_SMUDGE = "1"
git clone --depth 1 https://github.com/buds-lab/building-data-genome-project-2.git ..\bdg2-source
Remove-Item Env:GIT_LFS_SKIP_SMUDGE
git -C ..\bdg2-source lfs install --local
git -C ..\bdg2-source lfs pull --include="data/metadata/metadata.csv,data/meters/raw/electricity.csv,data/weather/weather.csv" --exclude=""
New-Item -ItemType Directory -Force data\metadata,data\meters\raw,data\weather
Copy-Item ..\bdg2-source\data\metadata\metadata.csv data\metadata\
Copy-Item ..\bdg2-source\data\meters\raw\electricity.csv data\meters\raw\
Copy-Item ..\bdg2-source\data\weather\weather.csv data\weather\
```

Le clone BDG2 reste dans le dossier frère `..\bdg2-source`; il n'est pas
versionné avec ce projet.

Si `data/metadata/metadata.csv`, `data/meters/raw/electricity.csv` et
`data/weather/weather.csv` sont déjà présents :

```bash
python -m twin prepare
python -m twin load --dry-run
```

Sinon, installer [Git LFS](https://git-lfs.com/) et récupérer ces fichiers :

```bash
GIT_LFS_SKIP_SMUDGE=1 git clone --depth 1 \
  https://github.com/buds-lab/building-data-genome-project-2.git ../bdg2-source
git -C ../bdg2-source lfs install --local
git -C ../bdg2-source lfs pull \
  --include="data/metadata/metadata.csv,data/meters/raw/electricity.csv,data/weather/weather.csv" \
  --exclude=""
mkdir -p data/metadata data/meters/raw data/weather
cp -n ../bdg2-source/data/metadata/metadata.csv data/metadata/
cp -n ../bdg2-source/data/meters/raw/electricity.csv data/meters/raw/
cp -n ../bdg2-source/data/weather/weather.csv data/weather/
python -m twin prepare
```

Sauter le clone si `../bdg2-source` existe déjà. Les sources, paramètres, dates de
séparation et dossier de sortie sont configurables dans [config.json](config.json).

## 3. Fichiers produits dans `outputs/dataset/`

| Fichier | Utilisation |
|---|---|
| `measurements.sqlite` | Base locale complète, avec une seule table |
| `measurements.sql` | Schéma PostgreSQL et données, import transactionnel avec upserts |
| `measurements.csv` | Analyse et échange de données |
| `measurements.json` | Chargement REST Supabase et lecture du dashboard |
| `dataset_metadata.json` | Liste des entrées du modèle, cible, provenance et paramètres de simulation |
| `quality_report.json` | Comptages, qualité et disponibilité des lignes pour l’entraînement |
| `manifest.json` | Empreintes des six fichiers ; un export modifié ou incomplet est refusé |

`prepare` génère localement ces fichiers et ne modifie pas Supabase. Les données
brutes, exports d’origine, secrets et résultats générés sont exclus de Git ; le
code permet de les reconstruire. Relancer `prepare` remplace les fichiers de
sortie. Un échec invalide le manifeste ; il faut une préparation réussie avant
lecture ou chargement.

## 4. Contenu et utilisation pour l’entraînement

La ligne d’heure cible **s** contient `consumption_kwh = y(s)`. Les entrées mesurées
viennent des étiquettes **s−1 ou antérieures** ; les variables calendaires décrivent s.

| Groupe | Colonnes |
|---|---|
| Identification | `building_id`, `timestamp_local` |
| Mesure cible et météo de contexte | `consumption_kwh`, `outdoor_temperature_processed_c` |
| Contexte simulé | `occupants`, `indoor_temperature_c`, `hvac_thermal_energy_kwh`, `context_is_simulated` |
| Calendrier | `hour`, `dayofweek` (lundi = 0), `month`, `is_weekend` |
| Historique électrique | `consumption_lag_1h_kwh`, `consumption_lag_24h_kwh`, `consumption_lag_168h_kwh` |
| Moyennes du passé | `consumption_mean_24h_kwh`, `consumption_mean_168h_kwh` |
| Météo disponible avant la cible | `outdoor_temperature_lag_1h_c` |
| Qualité et évaluation | `temperature_imputed`, `weather_row_present`, `electricity_row_present`, `dst_time_issue`, `training_split`, `is_training_ready`, `anomaly_label` |

Utiliser exclusivement les **10 colonnes `feature_columns`** du fichier de
métadonnées comme premières entrées. La température extérieure de l’heure cible,
les états simulés, les annotations et la consommation cible sont exclus de cette
liste. La météo prédictive est toujours imputée de façon causale, même si un mode
de contexte rétrospectif est demandé explicitement.

Les moyennes excluent la cible et exigent 24 ou 168 heures passées complètes.
La consommation brute n’est ni imputée, ni écrêtée. Zéro reste une mesure possible ;
une valeur négative/non finie est conservée mais écartée des entrées prédictives.

Les heures DST ambiguës/inexistantes sont signalées sans conversion UTC inventée.
Elles sont exclues des cibles exploitables et des historiques utilisés dans les
variables ; les fenêtres qui les contiennent restent indisponibles. Toutes les
lignes restent dans la table, avec **16 700 lignes exploitables** :

| Partition | Période | Toutes les lignes | `is_training_ready = true` |
|---|---|---:|---:|
| `train` | 2016 | 8 784 | 8 278 |
| `validation` | Janvier–juin 2017 | 4 344 | 4 175 |
| `test` | Juillet–décembre 2017 | 4 416 | 4 247 |

Les 844 lignes restantes correspondent aux 168 premières heures et aux quatre
étiquettes DST avec leurs fenêtres affectées. `is_training_ready` décrit la
disponibilité technique des données, **pas une certification de fonctionnement normal**.
Toutes les annotations `anomaly_label` sont **NULL (inconnues)** ; 0 et 1 sont
réservés à de futures annotations confirmées. Aucune anomalie n’est injectée ici.

Exemple de lecture pour préparer un entraînement :

```python
import json
import sqlite3
import pandas as pd

with open("outputs/dataset/dataset_metadata.json", encoding="utf-8") as source:
    metadata = json.load(source)
with sqlite3.connect("outputs/dataset/measurements.sqlite") as connection:
    train = pd.read_sql_query(
        "SELECT * FROM measurements "
        "WHERE training_split = 'train' AND is_training_ready = 1 "
        "ORDER BY timestamp_local", connection,
    )
X_train = train[metadata["feature_columns"]]
y_train = train[metadata["target_column"]]
```

Le pas est une heure **nominale locale US/Central**. La disponibilité effective
du relevé précédent et la convention début/fin de l’intervalle compteur restent
à confirmer avant un branchement temps réel.

## 5. Préparer les modèles et ouvrir le tableau de bord

Depuis un clone neuf, après avoir préparé les sources indiquées dans la section 2,
générer les exports et les modèles locaux dans cet ordre :

```powershell
python -m twin prepare
python -m twin load --dry-run
python -m twin.training
python -m twin.reference
```

`twin.training` compare les baselines, Ridge, LightGBM et XGBoost sur les
partitions chronologiques, puis sélectionne le modèle appris selon la validation.
Ce benchmark de prévision est distinct de la référence d'alerte de la vue Pilotage.
`twin.reference` entraîne un LightGBM calendrier/météo H-1 sans historique de
consommation sur `train` et calibre son seuil sur `validation`. Le rejeu surveillé
requiert `outputs/models/reference_model.joblib` et
`outputs/models/reference_alert_rule.json`.

Si la source est un dump PostgreSQL, remplacer `python -m twin prepare` par
`python -m twin prepare --from-dump data/imports/supabase/donnees.sql`.

Lancer `python -m streamlit run app.py` et ouvrir
[http://localhost:8501](http://localhost:8501). Choisir une date et une heure,
puis cliquer sur **Lancer**. Le panneau latéral propose une seule injection HVAC
simulée, de **1 à 10 kWh par heure** (8 par défaut), modifiable pendant le rejeu
pour la prochaine heure non traitée. Le statut distingue le réglage de l'injection
active; le bouton d'arrêt du scénario laisse le rejeu continuer. Pause/reprise
conserve le curseur et l'historique.

Le tableau rejoue des mesures historiques locales; aucun capteur ou connecteur
GTB n'est actif. L'injection est appliquée en mémoire et ne modifie pas les
exports sources. La consommation supplémentaire est une hypothèse totale de type
CVC, sans sous-compteur ni diagnostic d'équipement. La référence de surveillance
est affichée à l'écran; la prévision XGBoost et les métriques du benchmark restent
hors de ce parcours opérateur. Les règles, résultats réservés et limites sont
présentés dans [docs/surveillance_operateur.md](docs/surveillance_operateur.md).

## 6. Installer la base Supabase et charger les données

### Nouvelle installation

1. Créer un projet Supabase et ouvrir son **SQL Editor**.
2. Copier **tout le contenu** de [sql/schema.sql](sql/schema.sql) et l'exécuter.
   Ce fichier crée les quatre tables, les clés, les contraintes et active RLS.
3. Générer le dataset local avec `python -m twin prepare` (section 2).
4. Configurer les accès serveur et charger les mesures avec les commandes ci-dessous.

Le fichier `schema.sql` crée la structure ; il ne contient aucune mesure.
Les tables `replay_runs`, `predictions` et `alerts` restent vides jusqu'au rejeu.
Le contrat est détaillé dans [docs/schema_rejeu.md](docs/schema_rejeu.md).

### Configuration et chargement

Créer `.env` à partir de `.env.example` si nécessaire, puis renseigner
`SUPABASE_URL` et `SUPABASE_SERVICE_ROLE_KEY` avec l'URL du projet et une clé
serveur `sb_secret_…` ou legacy `service_role`. Ne jamais committer ce fichier.

```bash
cp -n .env.example .env
# Compléter .env localement, puis :
set -a
source .env
set +a
python -m twin load --dry-run
python -m twin load --batch-size 500
```

Le dry-run valide les exports locaux sans connexion réseau. Le chargement réel
remplit uniquement `measurements`, par upserts sur `(building_id, timestamp_local)`.
Il peut être relancé sans doublons pour charger le même dataset. Les accès restent
côté Python serveur : aucune politique publique RLS n'est créée.

Alternative pour charger les données : après installation de `schema.sql`,
importer `outputs/dataset/measurements.sql` avec un client PostgreSQL.
Cet export contient uniquement le schéma et les données de `measurements` ;
il ne remplace pas l'installation des trois tables de suivi.

### Vérification après installation

Dans le SQL Editor :

```sql
select count(*) as measurements,
       count(*) filter (where is_training_ready) as ready
from public.measurements;

select tablename, rowsecurity
from pg_tables
where schemaname = 'public'
  and tablename in ('measurements', 'replay_runs', 'predictions', 'alerts');
```

Avec les sources et la configuration fournies, le résultat attendu est
**17 544 mesures**, dont **16 700 exploitables**, et quatre tables avec RLS activé.

### Projet existant

Le renommage en `measurements` et la présence des quatre tables ont été signalés
après l'exécution du script ponctuel dans le SQL Editor le 26 octobre 2026.
Il n'est donc pas nécessaire de refaire le renommage sur ce projet.
Les quatre anciennes tables sources restent dans le schéma `archive`, selon
la validation du 14 octobre 2026 ; elles ne sont pas nécessaires à une installation neuve.

Si une autre base possède encore `training_measurements`, suivre la procédure
pour l'ancien nom dans [docs/schema_rejeu.md](docs/schema_rejeu.md) avant de
charger les données. `schema.sql` ne renomme pas une table existante.

Le dashboard et l'entraînement lisent encore les exports locaux. Les résultats
de rejeu sont intégrés au dashboard mais restent locaux ; le téléchargement
d'un snapshot depuis Supabase et l'écriture distante des résultats ne sont pas
implémentés.

## 7. Vérifier et contribuer

```bash
python -m unittest discover -s tests -v
python -m compileall -q twin dashboard app.py tests
git diff --check
```

[Le notebook de sélection](notebooks/01_selection_batiment.ipynb) conserve la
justification du choix de Miriam et résout ses chemins depuis la racine du dépôt. `python -m twin diagnose`
reste disponible avec les CSV BDG2 complets et écrit dans `outputs/selection_batiment/`. Les tests n’exigent ni les CSV
complets, ni Supabase : ils utilisent des jeux synthétiques et une API simulée.

Le contrat de table et les variables sont dans `twin/dataset.py`, l’import COPY
dans `twin/dump.py`, la préparation dans `twin/pipeline.py` et les exports dans
`twin/export.py`. La méthode et les vérifications sont détaillées dans
[docs/methodologie.md](docs/methodologie.md) et [docs/validation.md](docs/validation.md).

## Entraînement et calibration

La commande `python -m twin.training` compare les baselines t-1/t-24, les
moyennes mobiles, Ridge, LightGBM et XGBoost sur les dix variables contractuelles.
Le modèle appris est choisi uniquement sur la validation; une évaluation du test
réservé est facultative après sélection :

```bash
python -m twin.training
python -m twin.training --evaluate-test
```

Les artefacts de benchmark sont générés dans `outputs/models/` et ignorés par
Git. Ils ne définissent pas la référence d'alerte de l'interface gestionnaire.

La référence de surveillance utilise un modèle LightGBM séparé, qui dépend du
calendrier et de la météo H-1, sans lags de consommation. Il est entraîné sur
`train`; son seuil positif est calibré exclusivement sur `validation` :

```bash
python -m twin.reference
```

Cela produit `reference_model.joblib` et `reference_alert_rule.json` sous
`outputs/models/`. Le test reste réservé à l'évaluation; seuil absent ou
incompatible rend la surveillance indisponible. La prévision adaptative est
conservée pour le benchmark mais n'est pas affichée dans l'interface opérateur.
Les règles et limites sont décrites dans
[docs/surveillance_operateur.md](docs/surveillance_operateur.md).

## Rejeu batch local

Le rejeu CLI est un calcul déterministe d'évaluation, distinct de l'horloge
interactive Streamlit. Il prédit avant de révéler chaque mesure, limite
l'évaluation à la partition test et enregistre ses traces sous
`outputs/replays/` :

```bash
python -m twin.replay --scenario hvac_overconsumption
```

L'unique scénario disponible est `hvac_overconsumption`; son amplitude, sa durée
et son début sont configurables par les options `--additional-kwh`,
`--duration-hours` et `--scenario-start`. L'injection s'applique à une copie des
historiques; les métriques décrivent uniquement ce cas artificiel.
