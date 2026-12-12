# Registre des risques du projet

État : 12 décembre 2026. Échelle qualitative : probabilité et impact
Faible/Moyen/Élevé. Les responsables ci-dessous sont à attribuer par l’équipe;
aucune affectation individuelle n’est présumée. Responsable prévu dans la
feuille de route : Melchior GERRIER. Les cotations sont des estimations initiales
à revoir collectivement, pas des probabilités calculées.

| ID | Risque | Probabilité | Impact | Prévention / contrôle | Risque résiduel et action |
|---|---|---|---|---|---|
| R1 | Fuite temporelle : cible ou information future utilisée pour prévoir | Moyenne | Élevé | Variables explicites en t−1 ou avant; tests de modification du futur; rejeu qui prédit avant révélation | Moyen : conserver les tests pour toute modification de features |
| R2 | Surapprentissage à un bâtiment, une période ou une simulation | Élevée | Élevé | Séparation chronologique train/validation/test; baselines; sélection uniquement sur validation | Élevé : évaluer d’autres bâtiments et périodes avant tout usage |
| R3 | Détecteur interprété comme diagnostic malgré l’absence d’annotations | Élevée | Élevé | Résidu et contexte affichés; texte « potentiel »; aucune panne affirmée | Élevé : obtenir des incidents confirmés et avis d’exploitants |
| R4 | Une hausse météo ou d’usage est interprétée comme une dérive de fonctionnement | Moyenne | Élevé | Référence calendrier/météo H-1; limites de la détection et absence d’annotations métier décrites; pas de scénario chaleur dans l’interface | Élevé : qualifier des saisons, usages et incidents réels avant tout pilote |
| R5 | Seuil trop sensible ou trop permissif | Moyenne | Élevé | Quantiles 1/99 sur validation; persistance de deux heures; rapport des alertes hors injection | Élevé : pas de vérité terrain normale/anormale pour calibrer l’utilité |
| R6 | Variables simulées prises pour des mesures bâtiment | Moyenne | Élevé | Drapeaux et libellés réel/simulé dans exports, recommandations et dashboard | Faible à moyen : conserver les avertissements dans chaque support |
| R7 | Recommandation appliquée comme commande ou diagnostic certain | Faible | Élevé | Formulation de vérification humaine; limites visibles; aucune commande HVAC | Moyen : revue d’un exploitant requise avant tout pilote |
| R8 | Exports absents, incomplets ou anciens empêchant la démo | Moyenne | Moyen | Manifeste de données; erreurs explicites; validation de schéma des traces; scénarios locaux reproductibles | Faible à moyen : répéter le contrôle sur la machine de soutenance |
| R9 | Démonstration impossible faute de modèles, de données ou de dépendances | Moyenne | Élevé | README vérifié sur une copie propre; 74 tests, préparation et artefacts régénérables | Moyen : vérifier le poste de soutenance et répéter avec ses sources locales |
| R10 | Exposition de secrets ou données lors d’une publication | Faible | Élevé | `.env` et `outputs/` ignorés; pas de clé dans les documents; aucun envoi pendant cette phase | Moyen : contrôler le dépôt et les paramètres avant publication |
| R11 | Compatibilité différente sur Python ou un autre système | Moyenne | Moyen | Préparation, génération des deux modèles, compilation et suite testées sous Python 3.12.6 | Moyen : vérifier aussi l’installation neuve des dépendances sur le poste de soutenance |
| R12 | Présenter un gain commercial, un ROI ou une supériorité non démontrés | Moyenne | Élevé | Benchmark concurrentiel sourcé; ROI et prix explicitement non validés | Faible : relire slides et rapport avec l’équipe avant diffusion |
| R13 | Surinterpréter le petit écart XGBoost/LightGBM | Moyenne | Moyen | Rapporter leurs MAE test proches (1,063 vs 1,069 kWh) | Faible : ne pas revendiquer une supériorité générale |
| R14 | Confondre énergie thermique HVAC et consommation électrique réelle | Moyenne | Élevé | Unités séparées; COP et tarif déclarés comme hypothèses; estimations marquées | Moyen : mesures HVAC électriques et calibration physique requises |
| R15 | Capteur erroné ou dérivant interprété comme une anomalie du bâtiment | Moyenne | Élevé | Contrôles de qualité, suspension sur données absentes/non exploitables, recommandation de vérifier la cohérence de la sonde | Élevé : aucune détection dédiée de défaut capteur ni redondance instrumentale |

## Conditions bloquantes avant un pilote réel

1. Obtenir l’accord d’un exploitant et définir un protocole d’observation.
2. Vérifier la qualité, les unités, les horodatages et les autorisations des
   données du site.
3. Créer une vérité terrain d’incidents et de périodes normales, revue par des
   experts.
4. Réévaluer les seuils par bâtiment et mesurer la charge de fausses alertes.
5. Valider les variables simulées et le modèle thermique sur des mesures réelles.
6. Faire une revue sécurité et confidentialité avant tout connecteur ou accès
   distant; aucune commande d’actionneur sans processus de sûreté distinct.

Les contrôles du prototype réduisent certains risques logiciels, mais ne
remplacent ni ces validations ni une analyse de risques opérationnelle.
