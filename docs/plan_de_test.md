# Plan de test du prototype

Version : 12 décembre 2026. Ce plan décrit le périmètre courant du MVP. Les
résultats exécutés sont consignés dans le [rapport de test](rapport_de_test.md).

## Objectif et périmètre

Vérifier la chaîne locale de données, le benchmark de prévision, la référence de
surveillance, le rejeu causal, l'unique injection HVAC et le parcours Streamlit.
Ces vérifications ne certifient ni une détection de panne réelle, ni des
économies, ni un bâtiment instrumenté.

| Jalon | Exigence |
|---|---|
| M1 | Données locales traçables, contrat et préparation reproductibles |
| M2 | Rejeu horaire causal; injection HVAC en mémoire, sans altérer la source |
| M3 | Benchmark XGBoost séparé de la référence LightGBM de surveillance |
| M4 | Signal expliqué et recommandation prudente, sans diagnostic ni action automatique |
| M5 | Dashboard local utilisable; historique et simulations identifiés |

## Environnement et données d'essai

- Dépendances fixées dans `requirements.txt`; Python 3.12 est la version
  d'installation documentée. Relever la version effectivement testée.
- Les tests unitaires s'appuient sur des fixtures synthétiques et ne nécessitent
  pas le dataset complet ni Supabase.
- L'entraînement et le dashboard utilisent les exports locaux issus de BDG2 ou
  d'un dump PostgreSQL fourni. Les CSV, exports et modèles ne sont pas versionnés.
- Les mesures de consommation et la météo sont historiques. Les champs thermiques
  et l'occupation simulés sont signalés; les annotations d'anomalie sont inconnues.
- Partitions chronologiques : train 2016, validation janvier-juin 2017, test
  juillet-décembre 2017. La calibration ne consulte pas test.

## Protocoles et critères

| ID | Protocole | Critère | Limite d'interprétation |
|---|---|---|---|
| T-01 | Préparer exports; vérifier manifeste, comptes, partitions et doublons | Contrat attendu, clés bâtiment/heure uniques, manifeste cohérent | Reproductibilité pour les sources disponibles seulement |
| T-02 | Modifier une cible ou une météo future puis recalculer les entrées passées | Les entrées de l'heure passée ne changent pas | Contrôle de fuite, pas mesure de qualité prédictive |
| T-03 | Rejouer des heures dans l'ordre; prévoir avant de révéler mesure et injection | La cible et le futur sont invisibles à la prévision courante | Pas de validation physique du bâtiment |
| T-04 | Injecter une lacune ou une heure DST invalide | Pas de prévision/alerte inventée; la lacune casse la persistance | Une absence n'indique pas une consommation normale |
| T-05 | Comparer baselines, Ridge, LightGBM et XGBoost; sélectionner sur validation | Rapporter MAE/RMSE sur test réservé, sans ajustement sur test | Résultat propre à ce jeu et à cette période |
| T-06 | Générer la référence de surveillance | LightGBM calé sur calendrier et météo H-1 sur train; seuil positif calibré sur validation | Référence distincte du benchmark XGBoost |
| T-07 | Injecter une heure haute, deux heures consécutives, retour sous seuil et données absentes | Veille, alerte, clôture, état insuffisant selon données; pas de double comptage | Les heures historiques non annotées ne mesurent pas un taux de faux positifs |
| T-08 | Changer l'injection HVAC de +4 à +6 kWh/h, en marche et en pause; arrêter puis relancer | Changement uniquement à partir de la prochaine heure non jouée; durée/historique conservés | Ajout simulé à la consommation totale, pas mesure HVAC |
| T-09 | Parcourir le graphique 24 h/7/30/90 jours pendant le rejeu et en pause | Pas de futur, pas de réinitialisation du curseur, priorité aux heures rejouées | Historique borné par les données réellement disponibles |
| T-10 | Tester AppTest/Streamlit : état normal, signal, données absentes, arrêt et reprise | Aucun crash; réglages et statuts explicites; défauts de modèle signalés | Démonstrateur local sans capteurs connectés |
| T-11 | Suite complète, `pip check`, compilation et `git diff --check` | Résultats consignés avec version Python et blocages | L'état testé est celui de la révision mentionnée dans le rapport |

La vague de chaleur n'est plus une démo de l'application ni un scénario du rejeu
CLI. Les calculs thermiques génériques conservés dans `twin.impact` et leurs
résultats historiques ne sont pas une fonctionnalité opérateur courante.

## Commandes de vérification

Depuis la racine, après préparation des sources locales :

```bash
python -m twin prepare
python -m twin load --dry-run
python -m twin.training
python -m twin.reference
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q twin dashboard app.py tests
python -m streamlit run app.py
```

`python -m twin.training --evaluate-test` est réservé au rapport final, une fois
le choix du modèle terminé sur validation. Les tests ne se connectent pas à
Supabase et le `--dry-run` du chargeur ne réalise aucune écriture distante.

## Règles de décision

- Une mesure hors injection connue n'est pas un faux positif confirmé tant que
  des événements réels ne sont pas annotés par le métier.
- Une alerte statistique signifie « à vérifier », pas une panne ou un diagnostic.
- Les paramètres de référence et seuils ne sont pas ajustés sur les fenêtres
  de test après lecture de leurs résultats.
- Tout cas non détecté, lacune, erreur de modèle ou échec d'environnement est
  conservé dans le rapport plutôt que masqué.