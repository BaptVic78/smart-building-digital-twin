# Plan de test du prototype

Version de travail : 10 décembre 2026. Ce plan fixe le périmètre et les
protocoles de vérification du MVP. Les résultats effectivement observés sont
consignés dans le [rapport de test](rapport_de_test.md).
Responsable prévu dans la feuille de route : Victor ROULEAU.

## Objectif et périmètre

Vérifier la chaîne locale de données, prévision, détection, recommandation et
présentation, sans prétendre certifier une détection de panne réelle ni des
économies sur un bâtiment instrumenté.

M1 à M5 désignent ici les jalons de la feuille de route :

| Jalon | Exigence vérifiée |
|---|---|
| M1 | Données traçables, complètes selon le contrat et reproductibles |
| M2 | Rejeu causal et scénarios injectés reproductibles |
| M3 | Prévision horaire et détection sur résidus évaluées séparément |
| M4 | Recommandation explicable, prudente et sans action automatique |
| M5 | Dashboard local utilisable et distinction réelle/simulé visible |

## Environnement et données d’essai

- Environnement testé : Windows, Python 3.13.14, dépendances épinglées dans
  `requirements.txt`.
- Python 3.12 est la version recommandée par le README, mais n’a pas été
  certifiée dans cet environnement.
- Dataset : `Hog_office_Miriam`, 17 544 intervalles horaires sur 2016–2017,
  25 colonnes. Les exports complets et modèles sont locaux et exclus de Git.
- Électricité et météo : historiques BDG2. Occupation, température intérieure
  et énergie thermique HVAC : simulées. `anomaly_label` reste NULL.
- Séparation temporelle : train 2016, validation janvier–juin 2017, test
  juillet–décembre 2017.
- Aucun accès réseau ou chargement Supabase n’est requis pour les tests locaux.

## Critères et protocoles

| ID | Jalon | Protocole | Critère d’acceptation | Interprétation |
|---|---|---|---|---|
| T-01 | M1 | Régénérer les exports et contrôler les comptes, le manifeste, les doublons et les partitions | 17 544 heures, aucune clé bâtiment/heure dupliquée, manifestes cohérents, annotations inconnues conservées | La préparation est reproductible pour la source disponible |
| T-02 | M1/M3 | Modifier une cible ou une valeur météo future puis recalculer les entrées antérieures | Les variables antérieures à la cible restent inchangées | Contrôle de causalité, pas preuve de qualité prédictive |
| T-03 | M2 | Lancer plusieurs fois une injection déterministe sur une copie de l’historique | Même trace et mêmes métriques; source non modifiée | Le rejeu est reproductible |
| T-04 | M2/M3 | Vérifier l’ordre de chaque pas : calcul de la prévision, révélation de la cible, mise à jour de l’historique | La cible et les observations futures ne sont pas disponibles pour la prévision courante | Pas de fuite temporelle dans le rejeu testé |
| T-05 | M2/M3 | Injecter un trou horaire ou une heure DST invalide | Prévision suspendue et séquence de persistance d’alerte interrompue | Les données manquantes ne créent pas une fausse continuité |
| T-06 | M3 | Entraîner sur train, choisir le modèle sur validation, évaluer sur le test réservé | Rapporter MAE/RMSE et les comparer aux mêmes heures des baselines; ne pas régler sur test | Aucun seuil de performance universelle n’a été défini |
| T-07 | M3 | Calibrer les seuils et Isolation Forest | Seuls train et validation servent à l’entraînement/calibration; deux heures consécutives pour l’alerte persistante | Toute performance de détection est limitée aux scénarios étiquetés artificiellement |
| T-08 | M2/M3 | Rejouer HVAC (+8 kWh/h pendant 24 h), puis vague de chaleur (+8 °C et +4 kWh/h pendant 24 h) | Traces déterministes; précision, rappel, délai et alertes hors injection consignés | Une détection manquée est un résultat à rapporter, pas un test à masquer |
| T-09 | M4 | Produire une alerte persistante et inspecter l’action, le motif, le contexte et la limite | Action de vérification présente; contexte simulé étiqueté; aucune panne affirmée; aucune commande automatique | Aide à la décision seulement |
| T-10 | M4 | Comparer vague de chaleur avec/sans action hypothétique | Afficher confort, énergie, coût, plage et hypothèses; indiquer si l’action n’est pas déclenchée par le détecteur | Résultat de simulation, non économie réelle |
| T-11 | M5 | Ouvrir Streamlit sans résultats de rejeu, puis avec les sorties actuelles; lancer les deux boutons | Aucun plantage; onglets visibles; sorties locales lisibles; erreur explicite pour les sorties obsolètes/incomplètes | Démonstrateur local, non flux temps réel |
| T-12 | Tous | Exécuter la suite automatisée, la compilation et les contrôles de dépendances | Tests réussis, code compilable, aucun conflit de dépendance | État vérifié uniquement sur l’environnement testé |

## Commandes de vérification

Depuis la racine du dépôt, après préparation des exports :

```bash
python -m twin.training --evaluate-test
python -m twin.replay --scenario hvac_overconsumption
python -m twin.replay --scenario heatwave --duration-hours 24
python -m twin.impact
python -m unittest discover -s tests -v
python -m compileall -q twin dashboard app.py tests
git diff --check
```

Pour la démonstration graphique, lancer `python -m streamlit run app.py`, puis
choisir le scénario à afficher avant d’utiliser son bouton dans l’onglet
« Scénarios ».

## Règles de décision

- Un test logiciel réussi valide uniquement le comportement testé sur son jeu
  d’entrée ; il ne valide pas la physique du bâtiment.
- Le test final est rapporté après sélection sur validation, sans ajustement
  des paramètres sur ses résultats.
- Aucun objectif de précision/rappel n’a été préalablement défini pour les
  anomalies réelles. Les mesures sur scénarios artificiels ne sont donc pas un
  critère de certification.
- Tout cas non détecté, faux signal, sortie obsolète ou échec d’environnement
  doit figurer dans le rapport plutôt que d’être supprimé.
