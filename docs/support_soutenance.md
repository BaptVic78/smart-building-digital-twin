# Trame du support de soutenance

Storyboard de travail : 10 décembre 2026. Il prépare le récit et la
démonstration; il ne remplace pas la création graphique des slides ni une
répétition chronométrée.
Responsable prévu dans la feuille de route : Yvan Bonival FEUGANG KATCHESSIPO.

## Message central

> Le prototype aide un exploitant à repérer et examiner une dérive énergétique
> en comparant la consommation observée à une prévision; il ne diagnostique pas
> une panne et ne commande pas le bâtiment.

## Déroulé proposé — 8 minutes

| Temps | Partie | Slide / message | Preuve à montrer |
|---|---|---|---|
| 0:00–1:36 | Problème, utilisateur, valeur | Un responsable de bureaux voit une hausse et doit décider si elle mérite une vérification | Situation utilisateur; une phrase produit |
| 1:36–2:48 | État de l’art | Les plateformes BMS et HVAC existent déjà; le projet ne prétend pas les remplacer | Comparaison concise Siemens, Schneider, Honeywell, BrainBox AI, IBM; sources dans le positionnement |
| 2:48–4:24 | Démonstration | Injecter une surconsommation, lire la prévision, le résidu, l’alerte et la vérification suggérée | Dashboard en local; données réelles et simulées distinguées |
| 4:24–6:00 | Architecture simplifiée | Mesures historiques → prévision → comparaison après observation → alerte → vérification humaine | Schéma à une seule chaîne; expliquer « résidu » en langage simple |
| 6:00–7:12 | Résultats | La prévision s’améliore face à une baseline dans ce test; la détection dépend du scénario | MAE XGBoost 1,063 contre 1,398 kWh pour t−1; HVAC rappel 50 %; chaleur rappel 0 % |
| 7:12–8:00 | Limites et suite | Pas de données de panne, de temps réel ni de validation sur bâtiment; prochaine étape : pilote encadré | Limites et plan d’entretiens/mesures réelles |

Cette répartition reprend les proportions indicatives de la feuille de route.
Adapter la durée aux consignes officielles de la soutenance.

## Démonstration guidée

1. Dire qui utilise le prototype et quelle décision il doit prendre.
2. Dans l’onglet « Scénarios », choisir **Surconsommation HVAC** et lancer le
   rejeu. Les injections sont artificielles et reproductibles.
3. Montrer la consommation prévue, la consommation injectée et le résidu.
4. Ouvrir l’alerte et la recommandation. Dire explicitement que l’action est
   une vérification à faire par l’exploitant, non une panne confirmée.
5. Choisir **Vague de chaleur**. Montrer que le détecteur ne la détecte pas;
   ne pas présenter cette séquence comme une réussite.
6. Présenter l’impact avec/sans adaptation comme un contrefactuel : 48 h
   contre 13 h hors confort, mais 78,33 contre 118,33 kWh électriques estimés.
7. Conclure qu’un vrai pilote demande des mesures HVAC, une vérité terrain
   d’incidents et une validation par les exploitants.

Si un capteur est défectueux, son erreur peut ressembler à une dérive de
consommation; une donnée manquante ou inexploitable peut aussi suspendre la
prévision. Le prototype suggère de vérifier la cohérence de la sonde, mais ne
possède pas de diagnostic dédié ni de capteurs redondants. Une fenêtre ouverte
ou un filtre encrassé ne sont pas détectés automatiquement.

## Vocabulaire à vulgariser

- **Jumeau numérique** : représentation logicielle simplifiée du comportement
  énergétique; ici, pas de maquette 3D ni de connexion temps réel.
- **Prévision** : estimation de la consommation de l’heure avant de connaître
  son relevé.
- **Résidu** : différence entre la consommation mesurée et celle prévue.
- **Alerte** : signal que l’écart mérite une vérification, pas preuve d’une panne.
- **Donnée simulée** : valeur produite par un modèle, non mesurée sur le bâtiment.
- **Validation** : période utilisée pour comparer les modèles et régler les
  seuils; le test reste réservé à l’évaluation finale.

## Vérification avant la présentation

- Refaire la préparation des exports et l’entraînement si les sorties locales
  manquent; vérifier que les deux scénarios sont présents.
- Ouvrir le dashboard hors réseau sur le poste de présentation.
- Tester les deux boutons, le sélecteur de scénario et chaque onglet.
- Garder captures et résultats locaux comme solution de secours.
- Vérifier que les versions des métriques correspondent au
  [rapport de test](rapport_de_test.md).
- Ne pas afficher secrets, clés, fichiers `.env` ou données non nécessaires.

## À produire à l’étape de vulgarisation

- Slides graphiques avec schéma simplifié et captures du dashboard.
- Chronométrage et texte oral adapté au public non spécialiste.
- Réponses préparées aux questions de positionnement, données, seuils, météo,
  sécurité, économies simulées et limites.
- Relecture collective des chiffres et du vocabulaire avant diffusion.
