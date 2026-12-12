# Feuille de route pour la soutenance finale

Dernière mise à jour : 12 décembre 2026.

Ce document transforme les exigences du portfolio PFE, les jalons précédents
et les remarques des jurys en une liste ordonnée de travaux.

## État logiciel courant — 12 décembre 2026

La première roadmap ci-dessous conserve l'historique des exigences et preuves établies le 10 décembre. Le périmètre courant du dashboard a depuis été resserré : un seul parcours de rejeu et une seule injection simulée HVAC. Le benchmark adaptatif XGBoost et la référence de surveillance LightGBM sont deux évaluations distinctes; la vue gestionnaire n'affiche que la référence. Il n'y a pas de capteur connecté ni de diagnostic de panne. Suivre le [README](../README.md), le [plan de test](plan_de_test.md), le [rapport actuel et historique](rapport_de_test.md) et la [documentation opérateur](surveillance_operateur.md) pour le produit livré.

## Avancement de l'exécution

### Étape 1 — Stabilisation du dépôt : terminée le 10 décembre 2026

- Branche de travail : `implementation/roadmap-mvp`, créée depuis le dernier
  `origin/main`.
- Dépendances réinstallées depuis `requirements.txt` ; `pip check` ne signale
  aucun conflit.
- `python -m twin prepare` régénère 17 544 lignes, dont 16 700 disponibles pour
  l'entraînement.
- `python -m twin load --dry-run` valide le dataset sans requête Supabase.
- Les 30 tests passent sous Python 3.13.14.
- Retrait de `nvidia-nccl-cu13` du manifeste : paquet inutilisé par le code,
  indisponible sur Windows.
- Fermeture explicite de la connexion SQLite après génération et dans le test,
  afin d'éviter le verrouillage du fichier sous Windows.
- Aucun chargement réel vers Supabase ni aucun commit n'a été effectué.
- Le README recommande Python 3.12 ; seul Python 3.13.14 est exécutable dans
  l'environnement présent. La compatibilité avec Python 3.12 reste à vérifier.

### Étape 2 — Positionnement produit : cadrage rédigé le 10 décembre 2026

- Document produit créé : [positionnement-produit.md](positionnement-produit.md).
- Utilisateur principal proposé : responsable technique ou gestionnaire d'un
  bâtiment tertiaire de bureaux.
- Proposition de valeur, MVP et limites du prototype formalisés.
- Benchmark de Siemens, Schneider Electric, Honeywell, BrainBox AI et IBM établi
  à partir de pages officielles consultées le 10 décembre.
- Modèle commercial proposé comme hypothèse sans prix, taille de marché ou ROI
  inventés.
- Le segment, la différenciation et le modèle économique restent à valider par
  des entretiens et un pilote ; aucune validation utilisateur n'a été réalisée.

Les étapes 1 à 5 ont maintenant une première version locale démontrable. La
priorité passe à la fiabilisation, aux preuves et à la préparation de la
soutenance, plutôt qu'à l'ajout de nouvelles fonctionnalités.
La vague de chaleur reste un cas non détecté par le modèle; l'impact ci-dessous
est un contrefactuel opérateur explicite, pas la conséquence d'une alerte réelle.

### Étape 3 — preuves techniques : benchmark et rejeu local réalisés le 10 décembre 2026

- Entraînement refondu pour n'utiliser que les dix variables du contrat
  `FEATURE_COLUMNS`; le contexte d'occupation et thermique simulé n'est pas
  présenté comme une mesure réelle ni utilisé dans ce benchmark.
- Comparaison sur les mêmes heures et partitions : persistance t−1, persistance
  t−24, moyennes mobiles 24 h/168 h, Ridge, LightGBM et XGBoost.
- Sélection du modèle appris faite sur MAE de validation uniquement : XGBoost,
  avec MAE 1,184 kWh et RMSE 1,595 kWh.
- Résultat test réservé après sélection : XGBoost MAE 1,063 kWh / RMSE 1,445 kWh,
  contre persistance t−1 MAE 1,398 kWh / RMSE 2,201 kWh, soit une amélioration
  de MAE de 23,9 % sur ce test.
- Sur test, LightGBM obtient MAE 1,069 kWh / RMSE 1,449 kWh. L'écart avec
  XGBoost est faible ; aucune conclusion de supériorité générale n'est tirée.
- Les seuils de résidus restent calibrés sur validation (quantiles 1 %/99 %,
  deux heures consécutives du même côté). La validation génère 3 heures d'alerte
  haute et 6 heures basse avec cette règle.
- Isolation Forest entraîné uniquement sur les résidus de train; son score est
  calibré sur le quantile 1 % de validation, puis appliqué au test sans réglage.
  La validation produit 5 heures d'alerte (3 épisodes) après deux dépassements
  consécutifs.
- Rejeu local ajouté dans `twin/replay.py`, strictement chronologique, sur la
  partition test seulement. Les variables historiques sont recalculées depuis
  l'historique déjà révélé; les injections modifient une copie et sont visibles
  dans la vérité terrain connue. Un trou ou un horaire invalide suspend la
  prédiction et casse la séquence d'alerte.
- Scénario HVAC de 24 h (+8 kWh/h) : sur 4 415 heures de test disponibles,
  17 heures d'alerte, dont 12 pendant l'injection; précision scénario 70,6 %,
  rappel 50 %, délai initial 1 h, énergie injectée 192 kWh dont 96 kWh dans les
  heures alertées.
- Isolation Forest sur le scénario HVAC : 8 heures d'alerte, 7 pendant
  l'injection et 1 hors injection; précision scénario 87,5 %, rappel 29,2 %,
  délai 3 h. Le seuil résiduel détecte davantage d'heures injectées, tandis que
  l'Isolation Forest produit moins d'alertes dans ce scénario.
- Scénario vague de chaleur de 24 h (+8 °C et +4 kWh/h injectés) : aucune heure
  d'injection détectée par les deux méthodes; le seuil produit 5 alertes hors
  injection et Isolation Forest 1. Le rappel est 0 %. C'est un résultat négatif
  utile : l'injection simplifiée n'établit pas de détection de vague de chaleur
  et ne doit pas être présentée comme une réussite.
- Ces métriques d'alerte comparent uniquement les injections artificielles à
  leur vérité terrain simulée. Les « faux positifs scénario » sont des alertes
  hors injection, pas des faux positifs réels certifiés : les mesures normales
  ne sont pas annotées.
- Commande locale : `python -m twin.replay --scenario hvac_overconsumption`
  ou `--scenario heatwave`; les horaires, durée, amplitude électrique et
  température sont paramétrables. Les sorties sont écrites dans
  `outputs/replays/`; aucun accès Supabase n'a lieu.
- Modèle, règle et Isolation Forest sauvegardés localement sous
  `outputs/models/`; aucun accès Supabase et aucun changement de données source
  pendant l'entraînement.
- Dépendance LightGBM installée et `pip check` propre. 42 tests passent après
  ajout des tests de préparation, causalité, injections, recommandations et
  comparaison d'impact.
- Limite importante : les étiquettes d'anomalie sont absentes; les alertes et
  ces métriques ne valident pas encore la détection d'une panne réelle.

Ne pas régler de paramètres en regardant ces résultats test. Pour une nouvelle
itération, conserver ce test comme référence; la vague de chaleur exige une
conception physique explicite (relation météo-HVAC-consommation) ou un jeu de
test indépendant avant toute affirmation d'amélioration.

Les priorités sont :

- **P0** : indispensable pour obtenir un MVP démontrable ;
- **P1** : nécessaire pour répondre aux remarques du jury ;
- **P2** : approfondissement utile ;
- **P3** : hors périmètre pour cette itération.

## Décisions à conserver

- Produit minimum : prévision horaire, détection par résidu, recommandation
  explicable et dashboard.
- Bâtiment retenu : `Hog_office_Miriam`.
- Données réelles : consommation horaire Miriam, météo BDG2 et calendrier.
- Données simulées : occupation, température intérieure et HVAC.
- Scénarios prioritaires : surconsommation HVAC et vague de chaleur.
- Découpage temporel : 2016 pour l'entraînement, janvier à juin 2017 pour la
  validation et juillet à décembre 2017 pour le test.
- Hors périmètre : actionneurs réels, solaire/batterie, maquette 3D/BIM,
  apprentissage par renforcement et attaque complète des systèmes.

Le jury ne doit jamais comprendre ces simulations comme des mesures réelles du
bâtiment.

## Étape 1 — Stabiliser immédiatement le dépôt

### P0.1 — Récupérer les changements distants

- Exécuter `git pull --ff-only origin main`.
- Vérifier que les changements locaux ne sont pas écrasés.
- Vérifier ensuite que les commandes du README correspondent aux fichiers
  présents.

État constaté le 8 décembre 2026 : la branche locale était propre mais
8 commits en retard sur `origin/main`.

### P0.2 — Recréer un environnement vérifié

- Réinstaller les dépendances avec le `requirements.txt` de la branche distante.
- Régénérer le dataset avec `python -m twin prepare`.
- Exécuter `python -m twin load --dry-run`.
- Exécuter `python -m unittest discover -s tests -v`.

Critère d'acceptation :

- aucun test non vérifié ;
- le dataset final existe ;
- le nombre de lignes attendues est documenté ;
- les fichiers peuvent être régénérés depuis les sources.

### P0.3 — Mettre à jour les livrables anciens

- Supprimer les descriptions qui présentent le système comme déjà autonome,
  prévisionnel ou pilotant réellement un bâtiment.
- Remplacer les formulations ambiguës par « prototype », « simulation »,
  « rejeu » ou « hypothèse ».
- Mettre à jour les diagrammes, les slides et le rapport avec l'architecture
  réellement installée.

## Étape 2 — Finaliser le positionnement produit

### P0.4 — Choisir un utilisateur principal

Utilisateur prioritaire : responsable technique ou gestionnaire d'exploitation
d'un bâtiment tertiaire.

Écrire une fiche contenant :

- le problème rencontré ;
- les décisions prises chaque semaine ;
- les données disponibles ;
- l'action attendue après une alerte ;
- la limite humaine de responsabilité ;
- les obstacles à l'usage réel.

Ne pas viser simultanément toutes les catégories de clients.

### P0.5 — Formuler une proposition de valeur courte

Proposition recommandée :

> « Un tableau de bord qui anticipe la consommation horaire, détecte une dérive
> inhabituelle et propose à l'exploitant une vérification compréhensible,
> avant que la surconsommation ne s'accumule. »

Cette phrase doit être cohérente dans :

- le portfolio ;
- les slides ;
- la démonstration ;
- la conclusion ;
- les réponses aux jurys.

### P0.6 — Réduire explicitement le périmètre

Présenter une matrice courte :

- dans le MVP ;
- hors périmètre ;
- évolutions possibles.

Pour cette soutenance, le périmètre doit rester limité aux données, au rejeu,
à la prévision, à la détection, aux recommandations et au dashboard.

### P1.1 — Rédiger un état de l'art utile

Benchmarker au moins :

- Siemens Desigo CC ;
- Schneider EcoStruxure Building ;
- Honeywell Forge / gestion technique du bâtiment ;
- IBM Maximo ;
- une solution spécialisée de prévision ou d'optimisation énergétique.

Pour chaque solution, documenter :

- utilisation cible ;
- collecte des données ;
- prévision ;
- détection d'anomalie ;
- recommandation ;
- automatisme réel ;
- contraintes commerciales ;
- différence avec le prototype.

Le benchmark doit expliquer pourquoi le projet est différent. Il ne doit pas
se limiter à une liste de technologies.

### P1.2 — Préparer une hypothèse de modèle économique

Positionner clairement les hypothèses suivantes :

- client cible ;
- taille initiale du marché ;
- abonnement annuel ou projet pilote ;
- intégration et support ;
- données nécessaires ;
- logiciel, cloud et maintenance ;
- gains attendus, uniquement en simulation.

Ne pas présenter ces hypothèses comme des revenus acquis ou une validation
commerciale.

## Étape 3 — Construire les preuves techniques minimales

### P0.7 — Produire M1 : données traçables

Exigence : conserver les 17 544 relevés horaires 2016-2017.

Travaux :

- contrôler la chronologie et les doublons ;
- conserver les valeurs manquantes ou incohérentes comme telles ;
- tracer la provenance des données ;
- distinguer les observations de la météo, les températures imputées et les
  variables simulées ;
- vérifier la reproductibilité avec la graine fixée ;
- documenter les limites DST.

Livrables :

- dataset final ;
- rapport de qualité ;
- manifeste ;
- preuves de reproductibilité ;
- documentation des hypothèses.

### P0.8 — Produire M2 : simulateur de flux et scénarios

Implémenter ou finaliser un rejeu chronologique avec :

- cadence configurable ;
- lecture observation par observation ;
- copie indépendante de l'historique ;
- début, durée et amplitude paramétrables ;
- injection connue de la vérité terrain ;
- absence d'accès du modèle aux observations futures.

Scénarios obligatoires :

- surconsommation HVAC ;
- vague de chaleur.

Chaque injection doit être reproductible et ne doit pas modifier les données
historiques de référence.

### P0.9 — Produire M3 : prévision à une heure

Séparer strictement :

- entraînement : 2016 ;
- validation : janvier à juin 2017 ;
- test : juillet à décembre 2017.

Comparer sur la même période réservée :

- persistance ou valeur de la veille ;
- moyenne mobile ;
- Ridge ;
- LightGBM ;
- XGBoost.

Mesurer au minimum :

- MAE ;
- RMSE ;
- amélioration face aux baselines ;
- absence de fuite temporelle.

La démonstration doit expliquer pourquoi le modèle apporte une amélioration
plutôt que de donner seulement des scores.

### P0.10 — Produire M3 : détection sur résidus

Définir :

> résidu = consommation observée - consommation prévue

Calibrer les seuils uniquement sur les résidus de validation.

Mesurer sur les scénarios connus :

- faux positifs ;
- précision ;
- rappel ;
- délai de détection ;
- énergie excédentaire détectée.

Tester au minimum :

- seuil à partir de la validation ;
- Isolation Forest sur les résidus ;
- absence de réglage sur le test final.

Distinguer une hausse expliquée par la météo d'une dérive HVAC anormale.
Présenter les limites de cette attribution.

## Étape 4 — Ajouter les recommandations compréhensibles

### État d'exécution — version locale réalisée le 10 décembre 2026

- `twin/recommendations.py` produit automatiquement une vérification suggérée,
  son motif, le contexte météo, la température intérieure et l'occupation,
  un niveau de signal et une limite, pour chaque alerte persistante du rejeu.
- Les recommandations ne prétendent pas identifier une panne; elles distinguent
  les séries simulées de la météo traitée et n'envoient aucune commande HVAC.
- `twin/impact.py` compare le même épisode météo avec consigne 25 °C, puis avec
  une action hypothétique de l'exploitant vers 23 °C, à partir de la deuxième
  heure. L'événement d'essai ne déclenchant pas d'alerte météo, cette action est
  explicitement une hypothèse de scénario, pas une recommandation du détecteur.
- Sur la fenêtre scénario + 24 h de récupération : 48 h hors plage de confort
  et 94,41 degrés-heures sans adaptation, contre 13 h et 6,81 degrés-heures
  avec adaptation. L'action réduit les degrés-heures de 92,8 %.
- En contrepartie, l'énergie thermique HVAC simulée passe de 235 à 355 kWh;
  avec COP hypothétique 3, la consommation électrique estimée passe de 78,33
  à 118,33 kWh et le coût de 15,67 à 23,67 € au tarif hypothétique de 0,20 €/kWh.
- La simulation utilise le modèle thermique à une zone, la météo BDG2, une
  occupation simulée, une température intérieure initiale simulée, et 24 h de
  warm-up de simulation. Les paramètres thermiques ne sont pas validés
  sur le bâtiment; ces valeurs ne sont ni économies réelles ni garantie de
  confort.
- Commandes : `python -m twin.replay --scenario hvac_overconsumption` génère
  les recommandations avec le rejeu; `python -m twin.impact` génère les traces
  et métriques du contrefactuel dans `outputs/replays/`.

### P0.11 — Implémenter M4 : recommandation explicable

Une alerte doit automatiquement produire :

- une action proposée ;
- le contexte météo ;
- la température intérieure simulée ;
- l'occupation simulée ;
- le motif ;
- le niveau de confiance ;
- la limite de la recommandation.

Exemples autorisés :

- vérifier ou inspecter le filtre HVAC ;
- ajuster une consigne ;
- vérifier les horaires HVAC ;
- pré-vérifier les ventilations ;
- prévoir une inspection technique.

Utiliser des formulations prudentes :

- « vérification recommandée » ;
- « probable dérive HVAC » ;
- « hypothèse à confirmer par un technicien ».

Ne pas conclure qu'une fenêtre est ouverte, qu'un filtre est encrassé ou qu'un
équipement est défaillant sans donnée qui permette cette attribution.

### P1.3 — Compléter S1 : impact avec et sans adaptation

Créer une comparaison identique pour deux états :

- perturbation sans recommandation ;
- même perturbation avec recommandation.

Mesurer en simulation :

- temps hors plage de confort 19-23 °C ;
- consommation ou énergie excédentaire ;
- coût électrique selon une hypothèse tarifaire ;
- température intérieure ;
- conséquence temporelle de l'action.

Tout gain doit être présenté comme simulé. Le jeu d'hypothèses doit être
visible : température cible, tarif, durée, capacité HVAC et scénario.

## Étape 5 — Construire le dashboard final : première version intégrée le 10 décembre 2026

### P0.12 — Finaliser M5 : dashboard Streamlit — intégré

Le dashboard Streamlit conserve l'historique, la simulation, la qualité, le
téléchargement et le suivi non temps réel, et ajoute :

- onglets Prévision, Alertes, Recommandations et Scénarios ;
- affichage des erreurs de prévision, scores et alertes persistantes ;
- recommandations, contexte simulé, niveau de signal et limites ;
- comparaison du confort, de l'énergie et du coût estimés pour la vague de
  chaleur, avec les hypothèses accessibles.

Deux boutons exécutent les scénarios reproductibles localement. Après avoir
préparé les exports avec `python -m twin prepare`, lancer
`python -m twin.training` pour générer les modèles lors d'une première installation;
les sorties de rejeu sont enregistrées dans `outputs/replays/`. Aucun résultat
n'est écrit vers Supabase et aucun flux temps réel n'est connecté. La lecture
signale explicitement les traces anciennes ou incomplètes qui doivent être
recalculées.

Vérifications réalisées : 44 tests passent; le dashboard Streamlit a été ouvert
avec les résultats HVAC et chaleur actuels sans exception. Les scénarios et les
données thermiques restent simulés; ce jalon ne valide ni le modèle sur un
bâtiment réel ni la détection d'une panne réelle.

### P1.4 — Démonstration HVAC unique — périmètre courant

Le storyboard courant n'utilise que le parcours de rejeu horaire de la vue
Pilotage. Générer au préalable les exports et les deux modèles locaux avec
`python -m twin.training` puis `python -m twin.reference`.

1. Démarrer une période historique couverte et montrer les quatre KPI ainsi
   que le statut de surveillance.
2. Ajouter l'injection **Surconsommation HVAC**; choisir une amplitude, puis
   la modifier à une heure ultérieure pour montrer que seules les heures
   futures du rejeu changent.
3. Montrer une alerte persistante et « Pourquoi ? » si elle survient. Expliquer
   l'écart mesuré/référence, le seuil et les vérifications humaines proposées.
4. Arrêter le scénario sans arrêter le rejeu; montrer que les heures passées
   restent et que l'injection future cesse.
5. Rappeler que l'ajout est simulé sur la consommation totale, sans sous-compteur
   CVC, diagnostic ni commande de bâtiment.

Les chiffres des deux démos antérieures, dont le cas chaleur, sont gardés comme
historique d'évaluation dans `rapport_de_test.md`; ils ne décrivent plus les
parcours actuels du produit.
## Étape 6 — Fiabiliser avant la soutenance : vérifications réalisées le 10 décembre 2026

### P0.13 — Réserver une marge de fiabilisation — revue terminée

Pas de nouvelle fonctionnalité ajoutée : priorité donnée aux critères P0.13.

- Entraînement complet répété deux fois sur les exports locaux (17 544 heures) :
  XGBoost retenu sur validation lors des deux exécutions, règles d'alerte
  identiques, prédictions de test et scores Isolation Forest identiques à la
  tolérance numérique `1e-10`.
- Suite complète : 45 tests réussis, dont les tests de causalité des variables,
  d'absence de fuite temporelle au rejeu, de recommandations et d'affichage.
- Dashboard Streamlit : les scénarios HVAC et vague de chaleur ont été rejoués
  depuis leurs boutons, sans exception; le contrefactuel chaleur reste explicitement
  hypothétique.
- Compilation Python et `git diff --check` réussis.
- Aucun changement ni chargement Supabase réalisé pendant cette fiabilisation;
  la connexion temps réel reste hors périmètre.

Limites qui restent à présenter clairement : données thermiques et occupation
simulées, absence d'annotations réelles de pannes, vague de chaleur non détectée
par le modèle et absence de validation utilisateur ou bâtiment réel. Ces limites
ne sont pas des problèmes que les tests synthétiques peuvent lever.

### P1.5 — Vérifier Supabase

Si le temps le permet :

- exécuter le nouveau schéma dans l'environnement Supabase ;
- charger uniquement les données prévues ;
- vérifier les comptages ;
- vérifier les droits d'accès ;
- ne pas publier de clé serveur ;
- ne pas exposer `.env` ;
- documenter le chargement réel.

Supabase est secondaire par rapport à une démonstration reproductible
complète.

## Étape 7 — Préparer le dossier de soutenance : premières versions rédigées le 10 décembre 2026

### P0.14 — Créer les supports obligatoires

#### Plan de test

Responsable attendu : Victor.

Contenu :

- critères d'acceptation M1 à M5 ;
- protocoles ;
- jeux d'essai ;
- scénarios injectés ;
- seuils ;
- résultats ;
- écarts ;
- décision.

#### Rapport de test

Responsable attendu : Matthis.

Contenu :

- résultats exacts ;
- limites ;
- échecs ;
- comparaisons ;
- choix validé ;
- preuve ou absence de preuve.

#### Rapport de risques

Responsable attendu : Melchior.

Ressources à traiter :

- fuite temporelle ;
- sur-apprentissage ;
- seuil trop sensible ;
- hausse météo interprétée comme panne ;
- modèle plus complexe sans gain ;
- variables simulées prises pour des mesures ;
- dataset ou exports incomplets ;
- impossibilité de reproduire ;
- exposition de données ou secrets ;
- recommandation dangereuse ou trop certaine.

#### Documentation technique critique

Responsables attendus : Kamil et Yvan.

Contenu :

- architecture ;
- modèle de données ;
- spécification du rejeu ;
- prévision ;
- détection ;
- recommandation ;
- interface ;
- reproductibilité ;
- hypothèses ;
- limites.

#### Post-mortem

Responsable attendu : Melchior.

Contenu :

- décisions réussies ;
- arbitrages ;
- erreurs ;
- travail non réalisé ;
- difficultés ;
- répartition ;
- enseignements ;
- amélioration du fonctionnement d'équipe.

#### Support de soutenance

Responsable attendu : Yvan.

Structure recommandée :

- 20 % problème, utilisateur et valeur ;
- 15 % état de l'art ;
- 20 % démonstration ;
- 20 % architecture simplifiée ;
- 15 % résultats ;
- 10 % limites et suite.

### État d'exécution de P0.14

Premières versions prêtes pour revue d'équipe :

- [Plan de test](plan_de_test.md) — critères, protocoles et règles de décision M1–M5.
- [Rapport de test](rapport_de_test.md) — résultats exacts, écarts et limites.
- [Registre des risques](registre_des_risques.md) — risques, contrôles et résiduels.
- [Architecture technique](architecture_technique.md) — flux réel du prototype et
  frontières avec une future solution IoT/cloud.
- [Post-mortem](post_mortem.md) — faits consignés et retour d'équipe à compléter,
  sans inventer des expériences individuelles.
- [Trame de soutenance](support_soutenance.md) — déroulé, démonstration et
  vocabulaire; la création graphique et les répétitions restent à faire.

Le dossier doit être relu collectivement. Les affectations et contributions
réelles, les retours personnels du post-mortem et les consignes finales de durée
doivent être confirmés par l'équipe avant remise.

## Étape 8 — Vulgariser la soutenance

### P0.15 — Préparer un discours compréhensible

Chaque slide doit répondre à une question utilisateur :

- quel problème ;
- pour qui ;
- quoi observer ;
- pourquoi une alerte ;
- quelle action ;
- quelle limite ;
- pourquoi le système aide ;
- quel est le prochain pas.

Écrire une légende humaine pour les termes techniques :

- jumeau numérique : représentation dynamique numérique du bâtiment ;
- résidu : différence entre ce que le modèle prédit et ce qui est observé ;
- DST : horaire ambigu ou inexistant ;
- XGBoost : modèle d'apprentissage comparé aux autres ;
- BACS/BIM : automatisme ou modélisation du bâtiment, hors périmètre ;
- IoT : capteurs et connectivité, simulés dans cette phase ;
- seuil : limite à partir de laquelle une situation devient une alerte ;
- validation : évaluation sur des données conservées avant la démonstration finale.

### P0.16 — Ajouter des exemples concrets

Préparer au moins trois exemples visuels :

1. consommation normale ;
2. vague de chaleur ;
3. surconsommation HVAC.

Pour chaque exemple :

- observation ;
- prévision ;
- résidu ;
- alerte ;
- recommandation ;
- conséquence ;
- limite.

Ne pas utiliser « fenêtre ouverte » comme fonctionnalité automatique sans
capteur ou donnée réelle.

## Étape 9 — Répétitions finales

### P0.17 — Répéter une démonstration de cinq à dix minutes

Ordre :

1. définir l'utilisateur ;
2. expliquer la valeur ;
3. afficher le dashboard ;
4. injecter une perturbation ;
5. montrer la prévision ;
6. expliquer le résidu ;
7. afficher l'alerte ;
8. afficher la recommandation ;
9. comparer les scénarios ;
10. distinguer réel/simulé ;
11. conclure avec les données nécessaires pour la suite.

Prévoir une solution de secours :

- captures d'écran ;
- résultats enregistrés ;
- jeu de données local ;
- démonstration hors réseau ;
- aucune dépendance à une clé ou à Supabase pendant la soutenance.

### P0.18 — Préparer les questions du jury

Réponses obligatoires :

- quelle solution existante est réellement similaire ;
- quelle différence apporte notre solution ;
- quel utilisateur est prioritaire ;
- quel client paierait ;
- pourquoi ce périmètre ;
- quelle donnée est réelle ;
- quelle donnée est simulée ;
- quelle hypothèse peut fausser les résultats ;
- quelle recommandation est concrète ;
- que devient le système avec un mauvais capteur ;
- comment sont séparés entraînement, validation et test ;
- pourquoi le seuil est acceptable ;
- quelle preuve existe de l'économie simulée ;
- quelles fonctionnalités restent hors périmètre ;
- quel est le plan après validation du prototype.

## Étape 10 — Livrer

### P0.19 — Contrôle avant le rendu final

Checklist finale :

- le README fonctionne depuis une nouvelle installation ;
- les tests passent ;
- le dataset peut être régénéré ;
- les exports sont complets ;
- les secrets ne sont pas publiés ;
- les résultats sont reproductibles ;
- les simulations sont identifiées ;
- les baselines sont comparables ;
- les seuils sont calibrés ;
- les recommandations sont explicables ;
- le dashboard démarre localement ;
- la démo fonctionne hors réseau ;
- les références sont vérifiables ;
- les slides, le rapport et le notebook racontent la même histoire ;
- les limites sont formulées sans prétention ;
- les rôles des documents sont attribués ;
- les livrables ont été intégrés puis revus.

## Ordre de travail à retenir

1. stabiliser le dépôt ;
2. définir l'utilisateur et la proposition de valeur ;
3. réduire le périmètre ;
4. compléter l'état de l'art ;
5. produire des données traçables ;
6. produire le rejeu ;
7. entraîner et comparer les modèles ;
8. calibrer la détection ;
9. ajouter les recommandations ;
10. mesurer l'impact en simulation ;
11. finaliser le dashboard ;
12. préparer les preuves ;
13. réserver le temps de fiabilisation ;
14. vulgariser ;
15. répéter ;
16. livrer.
