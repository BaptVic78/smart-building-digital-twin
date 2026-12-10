# Post-mortem du projet

État : première version factuelle au 10 décembre 2026. Ce document sépare les
faits consignés des retours personnels qui doivent être ajoutés par l’équipe.
Il ne prétend pas décrire des échanges internes non documentés.
Responsable prévu dans la feuille de route : Melchior GERRIER.

## Contexte et objectif

Le projet vise un prototype pédagogique d’aide à la décision énergétique pour
un exploitant de bureaux. Le périmètre retenu associe données historiques,
prévision horaire, détection par résidus, recommandation humaine et
démonstration Streamlit locale.

## Ce qui a fonctionné

- La table horaire et les exports vérifiables ont permis d’établir une base
  reproductible plutôt que de dépendre d’un flux temps réel.
- La séparation train/validation/test a permis de sélectionner sur validation
  et de garder un test pour rapporter les performances.
- L’exclusion des variables simulées du contrat prédictif et leur étiquetage
  dans l’interface limitent les confusions entre observation et simulation.
- Les deux injections, le rejeu causal et les tests automatisés rendent les
  démonstrations répétables.
- Le résultat négatif de la vague de chaleur est documenté; les limites ne sont
  pas cachées derrière une démonstration visuelle.
- Les retours de soutenance blanche ont fourni des axes concrets : préciser la
  valeur, réduire le périmètre, comparer aux solutions existantes, montrer des
  exemples et vulgariser.

## Arbitrages et difficultés documentés

- Le sujet initial couvrait IoT, cloud, IA, jumeau numérique, prédiction,
  détection, recommandations et simulation BIM. Les retours du jury ont montré
  que ce périmètre était trop large pour le temps disponible.
- Le positionnement est désormais un prototype local d’aide à la décision; la
  3D/BIM, le temps réel, l’automatisation et le multi-site sont hors MVP.
- Les offres commerciales existantes couvrent déjà la supervision, l’énergie
  et l’optimisation. Aucune différenciation commerciale ni volonté de payer
  n’a encore été validée par des entretiens.
- L’injection HVAC est partiellement détectée, mais la chaleur n’est pas
  détectée. Cela révèle une limite de méthode, pas un défaut à dissimuler.
- La simulation d’adaptation améliore les indicateurs thermiques tout en
  augmentant le coût estimé; elle ne prouve pas une économie.

## Ce qui reste à faire

- Réaliser des entretiens avec des exploitants, mainteneurs et acheteurs.
- Faire valider les usages et les recommandations par un professionnel du
  bâtiment.
- Obtenir un jeu instrumenté et des annotations d’événements pour évaluer la
  détection réelle.
- Tester sur plusieurs bâtiments et vérifier les hypothèses thermiques.
- Vérifier l’installation sur Python 3.12 et sur le poste de soutenance.
- Concevoir les slides visuels, répéter la démonstration et intégrer les retours.

## Retour d’équipe à compléter collectivement

Les éléments ci-dessous ne peuvent pas être établis à partir du dépôt; chaque
membre doit les compléter sans attribuer des tâches ou difficultés à autrui
sans vérification.

- Décision d’équipe qui a le mieux fonctionné :
- Arbitrage qui aurait dû être fait plus tôt :
- Difficulté de coordination rencontrée :
- Répartition réelle des contributions et éventuel déséquilibre :
- Désaccord ou changement de direction et manière de le résoudre :
- Ce que nous referions de la même façon :
- Une amélioration concrète pour un prochain projet :

## Enseignement principal

La valeur du prototype vient de la chaîne vérifiable et de la transparence sur
ses limites, pas de l’étiquette « IA » ni d’une promesse de diagnostic ou
d’économies. La prochaine étape de validation doit commencer par les besoins
réels d’exploitants et la disponibilité de données fiables.
