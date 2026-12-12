# Positionnement produit et benchmark

## Périmètre effectivement livré — 12 décembre 2026

La proposition de valeur et le marché ci-dessous restent des hypothèses à valider. Le produit logiciel actuel est plus étroit : un rejeu local historique et une unique injection HVAC simulée. La vue opérateur compare une référence LightGBM indépendante des lags de consommation à la mesure révélée; elle n'affiche pas le benchmark adaptatif XGBoost. Aucun capteur temps réel, diagnostic d'équipement, commande HVAC, économie mesurée ou validation utilisateur n'est fourni.
Date de rédaction : 10 décembre 2026.

Ce cadrage répond aux retours du jury sur la valeur ajoutée, les utilisateurs,
les concurrents, le périmètre et la commercialisation. Les choix ci-dessous
sont des **hypothèses de travail** ; ils ne sont pas validés par des entretiens
clients, une étude chiffrée du marché ou un pilote sur un bâtiment instrumenté.

## 1. Produit en une phrase

> Aider un responsable d’exploitation de bureaux à repérer une dérive de
> consommation, à la distinguer d’une hausse attendue liée à la météo et à
> prioriser une vérification technique, sans commander le bâtiment.

### Explication non technique

Le prototype compare la consommation attendue à celle observée. Si l’écart est
inhabituel, il affiche le contexte disponible et suggère une vérification à
l’exploitant. Il n’identifie pas automatiquement une panne précise et ne
commande aucun équipement.

## 2. Client et utilisateur ciblés

### Segment initial proposé

Exploitants ou gestionnaires de **bâtiments tertiaires de bureaux** disposant
d’un historique de consommation électrique et d’un système de chauffage,
ventilation et climatisation (HVAC/CVC).

Hypothèse de départ à tester : commencer par des sites de bureaux de taille
petite ou moyenne et des gestionnaires de plusieurs bâtiments qui ne disposent
pas d’une équipe interne dédiée à l’analyse de données énergétiques.

### Rôles d’achat et d’utilisation

| Rôle | Profil envisagé | Besoin |
|---|---|---|
| Utilisateur quotidien | Responsable technique ou facility manager | Comprendre une alerte, décider d’une vérification, suivre son résultat |
| Acheteur potentiel | Responsable énergie, direction immobilière ou prestataire d’exploitation | Réduire les dérives et mieux prioriser les interventions |
| Prescripteur | Mainteneur HVAC ou bureau d’études | Recevoir un contexte utile pour confirmer ou infirmer une piste |

Ce découpage est une hypothèse produit. Il doit être confirmé par des entretiens
avec des exploitants, mainteneurs et acheteurs.

### Situation utilisateur prioritaire

Un exploitant reçoit une facture ou un relevé montrant une consommation élevée.
Il lui faut déterminer si la hausse est cohérente avec la météo, une variation
d’usage ou une dérive à investiguer. Le prototype vise à rendre cette première
analyse plus rapide et traçable.

## 3. Valeur ajoutée et positionnement face aux solutions existantes

Des systèmes de gestion technique du bâtiment et des plateformes énergétiques
proposent déjà supervision, contrôle, analytics, optimisation ou maintenance.
Le projet ne doit donc pas se présenter comme le premier outil à détecter une
anomalie énergétique, ni comme un remplacement d’un BMS.

La valeur du **prototype de PFE** est plutôt de démontrer, sur un périmètre
reproductible :

1. une prévision à une heure comparée à une baseline simple ;
2. une détection d’écart calibrée sur une période distincte ;
3. une alerte qui montre son motif et son contexte ;
4. une recommandation proposée à un humain, sans automatisme ;
5. une comparaison explicite entre comportement normal et perturbation
   simulée.

La chaîne est auditable et démontrable avec des données ouvertes et des
scénarios reproductibles. Cela ne prouve pas une supériorité technique ou
commerciale sur les produits du marché. Le traitement des données ouvertes
est un avantage pour le **démonstrateur**, pas encore une différenciation
commerciale validée.

### Comparaison indicative

Les éléments ci-dessous résument les pages produit officielles consultées le
10 décembre 2026. Ils décrivent les capacités annoncées par les fournisseurs,
pas une évaluation indépendante de leurs performances ou de leurs prix.

| Solution | Positionnement annoncé | Recouvrement avec le projet | Conséquence pour notre positionnement |
|---|---|---|---|
| Siemens Desigo CC | Plateforme de gestion intégrée du bâtiment ; supervision et contrôle de systèmes, dont HVAC, et fonctions de gestion de l’énergie | Supervision, énergie, confort et événements | Concurrent de catégorie BMS, généralement plus large que le prototype ; ne pas prétendre le remplacer |
| Schneider Electric EcoStruxure Building | Gestion et automatisation de bâtiments, intégration de systèmes et analytics énergétiques selon les offres | Suivi énergétique, exploitation et systèmes connectés | Montre que la simple visualisation et la gestion énergétique ne différencient pas le projet |
| Honeywell Building Automation | Automatisation, efficacité énergétique, gestion de l’énergie, disponibilité et sécurité des bâtiments | Suivi et amélioration des opérations énergétiques | Offre intégrée et matérielle/logicielle ; comparer les besoins d’intégration plutôt que revendiquer une supériorité |
| BrainBox AI ARIA / AI Control | Assistant IA pour gestionnaires ; détection et diagnostic de défauts, recommandations, maintenance et possibilités d’action HVAC selon les solutions | Concurrent fonctionnel le plus proche pour les recommandations HVAC | Le prototype doit se distinguer par sa transparence expérimentale et son absence d’automatisme, pas par l’affirmation de capacités uniques |
| IBM Maximo APM | Gestion de performance des actifs et maintenance conditionnelle/prédictive avec données d’actifs et recommandations | Détection de dégradation et aide à la maintenance | Solution adjacente, davantage centrée sur la gestion du cycle de vie des actifs que sur un prototype de prévision énergétique de bâtiment |

#### Sources officielles

- [Siemens — Desigo CC](https://www.siemens.com/en-us/products/desigo/cc/)
- [Schneider Electric — Building Management](https://www.se.com/ww/en/work/products/building-management/)
- [Honeywell — Buildings](https://www.honeywell.com/us/en/industries/buildings)
- [BrainBox AI — ARIA](https://brainboxai.com/en/aria-your-building-ai-engineer)
- [BrainBox AI — Solutions](https://brainboxai.com/en/solutions/)
- [IBM — Maximo Asset Performance Management](https://www.ibm.com/products/maximo/asset-performance-management)

Les fournisseurs n’exposent pas nécessairement les mêmes fonctions, versions,
conditions d’accès ou intégrations sur ces pages. Les tarifs n’ont pas été
comparés. Avant une présentation commerciale, vérifier les offres disponibles
dans la région visée et distinguer les fonctionnalités sous licence des
capacités réellement incluses.

## 4. Proposition de différenciation à tester

> « Une aide à la décision légère qui relie une prévision explicable, une alerte
> contextualisée et une vérification concrète, en laissant la décision finale à
> l’exploitant. »

Cette proposition devra être confrontée aux utilisateurs. Les questions à
tester sont :

- Les gestionnaires disposent-ils de données horaires exploitables ?
- Leurs outils actuels présentent-ils une explication compréhensible de l’alerte ?
- Les faux positifs empêchent-ils les équipes de faire confiance aux alertes ?
- La recommandation les aide-t-elle à agir ou leur apporte-t-elle seulement une
  alerte supplémentaire ?
- Peuvent-ils intégrer une solution indépendante de leur BMS ?
- Quelles contraintes de cybersécurité, de données et d’exploitation bloquent
  un pilote ?

## 5. Périmètre du MVP

| Dans le MVP | Explicitement hors MVP | Évolution possible après validation |
|---|---|---|
| Un bâtiment de bureaux et un jeu de données historique | Plusieurs typologies et déploiement multi-sites commercial | Essai sur plusieurs bâtiments réels |
| Rejeu historique et injection HVAC locale, réglable et bornée | Flux de capteurs temps réel ou IoT réellement connecté | Connecteur à une GTB/BMS ou à une passerelle après étude sécurité |
| Prévision à une heure comparée à une baseline | Promesse de précision universelle | Réentraînement et validation propres à chaque site |
| Détection par résidus et seuil réglé sur la validation | Diagnostic certain de la cause physique | Données d’équipement et maintenance pour affiner les diagnostics |
| Recommandation explicable proposée à un opérateur | Commande automatique d’actionneurs | Workflow d’approbation par l’exploitant |
| Dashboard Streamlit local de démonstration | Maquette 3D/BIM, jumeau géométrique complet | Intégration BIM si un cas d’usage la justifie |
| Comparaison en simulation avec et sans action | Garantie d’économies réelles ou de retour sur investissement | Pilote mesuré sur compteur et confort réels |

### Exemple d’alerte autorisé

> La consommation observée dépasse la prévision de 8 kWh sur cet intervalle.
> L’écart dépasse le seuil défini sur la période de validation. La hausse de
> température extérieure n’explique pas entièrement l’écart dans le scénario.
> **Action proposée :** vérifier les horaires et le fonctionnement HVAC ; si
> l’écart persiste, demander une inspection technique. La cause n’est pas
> confirmée par les données disponibles.

Une « fenêtre ouverte » ou un « filtre encrassé » ne peut pas être annoncé comme
une détection du prototype sans capteur ou donnée qui établit ce fait. Ces
éléments peuvent uniquement être des exemples d’hypothèses à vérifier.

## 6. Modèle de commercialisation — hypothèse, non validée

### Entrée sur le marché envisagée

1. **Pilote accompagné**, sur un site et une période définis : intégration des
   données, configuration des seuils, suivi des alertes et rapport de résultats.
2. **Abonnement par bâtiment**, si le pilote démontre une valeur, avec niveaux
   possibles selon le nombre de bâtiments et les fonctions d’analyse.
3. **Frais d’intégration et de support**, distincts de l’abonnement, si les
   sources de données ou les outils du client nécessitent des connecteurs.

Aucun prix ni taux de conversion n’est proposé : ils demandent des entretiens,
une estimation du coût d’intégration et une validation par un pilote.

### Hypothèses à vérifier avant de parler de rentabilité

- l’acheteur est prêt à financer un pilote puis un abonnement ;
- les données horaires nécessaires sont disponibles et accessibles ;
- le coût d’intégration est compatible avec la valeur potentielle ;
- le nombre d’alertes est assez faible pour rester utile ;
- les exploitants agissent effectivement sur les recommandations ;
- les économies dépassent le coût de la solution et des interventions ;
- les exigences de cybersécurité, d’hébergement et d’achat sont satisfaites.

Le marché adressable, les prix concurrents et le retour sur investissement ne
sont **pas quantifiés** dans le cadre actuel. Il ne faut pas inventer un TAM,
un montant d’économie ou un prix annuel pour les slides.

### Indicateurs d’un pilote réel

- erreur de prévision face à une baseline : MAE et RMSE ;
- fausses alertes par bâtiment et par semaine ;
- précision, rappel et délai de détection sur événements confirmés ;
- proportion d’alertes jugées utiles par les exploitants ;
- temps entre alerte et vérification ;
- énergie et coût réellement mesurés avant/après, avec période et météo
  comparables ;
- heures hors plage de confort.

Les expériences du PFE pourront mesurer plusieurs de ces indicateurs en
simulation ; elles ne constitueront pas la validation d’un pilote réel.

## 7. Conclusion à reprendre en soutenance

Le marché possède déjà des plateformes de gestion de bâtiment, d’optimisation
HVAC et de maintenance prédictive. Notre projet est un prototype pédagogique
d’aide à la décision : il teste une chaîne cohérente de prévision, détection et
recommandation sur des données ouvertes et des perturbations simulées. Sa
différenciation commerciale reste à démontrer par des entretiens et un pilote
sur un bâtiment instrumenté.
