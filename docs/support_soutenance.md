# Trame du support de soutenance

Mise à jour : 12 décembre 2026. Ce storyboard décrit le dashboard courant; il
ne remplace pas la création graphique des slides ni une répétition chronométrée.

## Message central

> Le prototype rejoue des historiques et compare la consommation révélée à une
> référence attendue indépendante des consommations récentes. Il aide à décider
> quoi vérifier; il ne diagnostique aucune panne et ne commande pas le bâtiment.

## Déroulé proposé — 8 minutes

| Temps | Partie | Message / preuve |
|---|---|---|
| 0:00–1:30 | Problème et utilisateur | Un gestionnaire doit examiner une dérive énergétique; la proposition reste à valider par entretiens métier. |
| 1:30–2:45 | Produit et limites | Démonstrateur local à partir d'historiques; aucun capteur live ni connecteur GTB opérationnel. |
| 2:45–4:30 | Démonstration | Date/heure du rejeu, quatre KPI, état de surveillance, graphe et unique injection HVAC. |
| 4:30–5:45 | Chaîne causale | Référence avant révélation, puis mesure/résidu, puis règle persistante de deux heures et vérification humaine. |
| 5:45–7:00 | Résultats distincts | Benchmark de prévision XGBoost et référence d'alerte LightGBM ont des variables et mesures distinctes; montrer les limites rapportées. |
| 7:00–8:00 | Suite | Données GTB validées, annotations d'incidents, validation par exploitants et suivi de dérive avant tout pilote. |

Adapter les durées aux consignes officielles. Les chiffres et limites sont dans
le [rapport de test](rapport_de_test.md) et la
[documentation de surveillance](surveillance_operateur.md).

## Démonstration guidée — HVAC uniquement

1. Lancer Streamlit après génération des exports et artefacts (`README.md`).
2. Choisir une date/heure couverte et lancer le rejeu historique.
3. Montrer la consommation révélée, la référence, leur écart et l'état. Expliquer
   qu'une heure isolée peut déclencher « À surveiller »; deux heures valides
   consécutives au-dessus du seuil créent l'état « Surconsommation ».
4. Dans le panneau latéral, choisir **+4 kWh/h**, ajouter le scénario, puis
   modifier le réglage à **+6 kWh/h**. Le nouveau réglage s'applique à l'heure
   suivante non traitée. Le badge précise l'état d'injection et son compteur.
5. Arrêter le scénario : le rejeu continue, les mesures déjà révélées restent
   dans l'historique et aucune injection suivante n'est appliquée.
6. Ouvrir « Pourquoi ? » si l'alerte est active. La recommandation propose de
   comparer les relevés, vérifier le compteur et les consignes CVC puis solliciter
   un mainteneur si l'écart persiste. Elle n'affirme pas la cause.
7. Conclure que l'ajout est une hypothèse sur la consommation électrique totale,
   pas une lecture de sous-compteur CVC ni une action sur l'installation.

Le dashboard ne propose plus la vague de chaleur comme scénario. `twin.impact`
reste une fonction thermique générique historique, sans bouton ni parcours dans
le produit. Les comparaisons XGBoost et LightGBM sont des évaluations hors de
l'interface opérateur; ne pas les présenter comme deux prévisions visibles du
dashboard.

## Vocabulaire

- **Référence attendue** : estimation de consommation selon le calendrier et la
  météo H-1, sans réutiliser les lags de consommation qui seraient contaminés
  par une hausse injectée.
- **Écart** : consommation révélée moins référence attendue.
- **Alerte** : signal statistique qui demande une vérification humaine, pas une
  preuve de panne ni un diagnostic.
- **Injection simulée** : ajout temporaire en mémoire au rejeu; les exports
  sources restent inchangés.
- **Test réservé** : période qui n'a servi ni au choix du modèle ni au réglage
  du seuil.

## Vérifications avant présentation

- Sur une copie propre, suivre les étapes du README, générer les modèles et
  lancer `python -m unittest discover -s tests -v`.
- Tester le bouton HVAC, le changement de valeur, pause/reprise, l'arrêt du
  scénario et les données manquantes.
- Vérifier que les captures portent la version du dashboard testée et qu'elles
  distinguent le benchmark de la surveillance.
- Ne pas afficher de fichier `.env`, de clé Supabase, de données brutes ou de
  graphiques historiques sans leur date/source et leurs limites.