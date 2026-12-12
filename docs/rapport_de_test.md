# Rapport de test du prototype

## Livraison logicielle — 12 décembre 2026

Validation effectuée sur l'arbre Git préparé depuis la branche locale
`delivery/pfe-clean-mvp`, base `5a704b1a92a4a5c3a8726b7ef841178b013aac07`.
La copie temporaire propre n'incluait ni environnement virtuel, ni exports,
ni modèle; les trois CSV sources locaux ont été copiés uniquement pour cette
vérification et restent ignorés par Git. Les commandes Python ont utilisé
l'environnement Python 3.12.6 déjà installé.

- `python -m twin prepare` : 17 544 lignes produites, 16 700 prêtes, 2 lignes
  météo absentes, 4 températures absentes dont 4 imputées.
- `python -m twin load --dry-run` : 17 544 lignes, 36 lots, sans écriture
  Supabase.
- `python -m twin.training` : modèle retenu sur validation XGBoost, MAE
  1,183962 kWh; artefacts générés uniquement dans `outputs/` de la copie.
- `python -m twin.reference` : référence séparée générée, seuil positif
  +4,075968 kWh, calibré sur 4 342 heures de validation.
- `python -m unittest discover -s tests -v` : **74 tests réussis** depuis la
  copie propre, dont AppTest du point d'entrée, rejeu, causalité, alarmes et HVAC.
- `python -m compileall -q twin dashboard app.py tests` : réussite.
- `pip check` : aucune dépendance cassée. Le Python `.venv` fourni dans le
  checkout n'incluait pas le module `pip` pour `python -m pip`; le lanceur `pip`
  Python 3.12 installé sur le poste a effectué ce contrôle.
- `git diff --cached --check` : aucune erreur d'espacement.

Streamlit annonce `http://127.0.0.1:8555` au lancement de l'entrée `app.py`,
mais les requêtes HTTP localhost expirent dans cet environnement. L'URL n'est
donc pas certifiée accessible depuis un navigateur. Une exécution AppTest distincte de `app.main()` avec les exports et modèles générés dans la copie propre ne retourne aucune exception; elle expose `Lancer`, les deux commandes HVAC, la vitesse et le réglage d’injection. Les étapes d’installation dans un environnement entièrement neuf n’ont pas été exécutées sur ce poste; l’environnement Python 3.12.6 existant a été réutilisé.
Aucune écriture Supabase, aucun secret, CSV brut, export ou modèle généré n'a été
ajouté à l'arbre livré.

## Évaluation de référence historique — 10 décembre 2026

Le reste de ce rapport conserve les mesures de l'évaluation antérieure. Il
sert de preuve historique du benchmark XGBoost, du détecteur adaptatif antérieur
et du calcul thermique; ces résultats ne décrivent pas les seuls parcours de
la version courante. En particulier, le cas chaleur n'est plus une démo ni une
commande disponible dans le produit. Les chiffres de surveillance de la version
courante et leurs limites figurent dans
[surveillance_operateur.md](surveillance_operateur.md).
## Décision synthétique historique

| Domaine | Résultat | Décision |
|---|---|---|
| M1 — données | 17 544 heures et 25 colonnes; 16 700 lignes exploitables selon le contrat | Accepté pour le prototype et la source disponible |
| M2 — rejeu | Chronologique, causal, déterministe; trous horaires et DST interrompent les séquences | Accepté pour des démonstrations locales |
| M3 — prévision | XGBoost améliore la MAE de test de 23,9 % contre la persistance t−1 | Résultat encourageant sur ce test, non généralisable |
| M3 — détection | HVAC détecté partiellement; vague de chaleur manquée | Capacité de détection réelle non validée |
| M4 — recommandation/impact | Recommandations prudentes; impact chaleur calculé sous hypothèses explicites | Accepté comme aide à la décision simulée |
| M5 — dashboard | Écrans et deux scénarios testés localement | Accepté comme démonstrateur hors production |

## Résultats automatisés

Commande : `python -m unittest discover -s tests -v`.

- **45 tests réussis**, aucun échec.
- La compilation `python -m compileall -q twin dashboard app.py tests` réussit.
- `git diff --check` ne signale pas d’erreur d’espacement.
- `python -m pip check` ne signale aucun conflit de dépendance.
- AppTest ouvre le dashboard sans artefacts de rejeu; l’interface avec les deux
  scénarios actuels a également été ouverte et leurs boutons relancés sans
  exception.

Les tests couvrent notamment les frontières temporelles, l’exclusion de la
cible/futur, les trous horaires, la causalité du rejeu, les recommandations,
l’impact simulé, l’intégrité des exports et le rendu Streamlit.

## Reproductibilité de l’entraînement

Deux entraînements complets indépendants ont été lancés sur le dataset local,
avec sorties dans des répertoires temporaires :

- modèle retenu sur validation : XGBoost dans les deux exécutions ;
- règles de seuil : identiques ;
- prédictions sur le test réservé : égales avec `rtol=1e-10`, `atol=1e-12` ;
- scores Isolation Forest : égaux avec les mêmes tolérances.

Cela vérifie la reproductibilité sur l’environnement courant; la compatibilité
Python 3.12 reste à vérifier.

## Prévision

La sélection des modèles appris s’effectue sur validation. Résultats consignés :

| Modèle | MAE validation (kWh) | RMSE validation (kWh) | MAE test (kWh) | RMSE test (kWh) |
|---|---:|---:|---:|---:|
| XGBoost retenu sur validation | 1,184 | 1,595 | 1,063 | 1,445 |
| Persistance t−1 | — | — | 1,398 | 2,201 |
| LightGBM | — | — | 1,069 | 1,449 |

Sur ce test, la MAE de XGBoost est inférieure de 23,9 % à celle de la
persistance t−1. L’écart entre XGBoost et LightGBM est faible; aucune
supériorité générale de XGBoost n’est démontrée.

## Détection sur scénarios artificiels

Les seuils résiduels sont calibrés sur validation aux quantiles 1 % et 99 % :
−4,592 kWh et +3,936 kWh. Une alerte persistante exige deux heures
consécutives du même côté; un trou casse la séquence. Isolation Forest est
entraîné sur les résidus de train et calibré au quantile 1 % de validation.
Sur validation, la règle résiduelle produit 3 heures d’alerte haute et 6 heures
basses; Isolation Forest produit 5 heures sur 3 épisodes.

| Scénario / méthode | Heures d’alerte | Dans l’injection | Hors injection | Précision scénario | Rappel scénario | Délai |
|---|---:|---:|---:|---:|---:|---:|
| HVAC, seuil résiduel | 17 | 12 | 5 | 70,6 % | 50,0 % | 1 h |
| HVAC, Isolation Forest | 8 | 7 | 1 | 87,5 % | 29,2 % | 3 h |
| Chaleur, seuil résiduel | 5 | 0 | 5 | 0 % | 0 % | non détecté |
| Chaleur, Isolation Forest | 1 | 0 | 1 | 0 % | 0 % | non détecté |

Le rejeu comprend 4 415 heures évaluables. HVAC injecte +8 kWh/h durant 24 h,
soit 192 kWh; 96 kWh tombent dans des heures alertées par la règle résiduelle.
La vague de chaleur injecte +8 °C et +4 kWh/h pendant 24 h. Aucune des deux
méthodes ne détecte une heure de cette injection.

Les alertes hors injection sont des signaux hors injection connue; ce ne sont
pas des faux positifs confirmés, car les anomalies réelles ne sont pas
annotées. La vague de chaleur manquée doit être montrée comme un résultat
négatif.

## Impact simulé de la vague de chaleur

Fenêtre d’évaluation : 24 h d’injection et 24 h de récupération. Action
hypothétique appliquée après deux heures : abaisser la consigne de
refroidissement de 25 °C à 23 °C après vérification par un exploitant.

| Indicateur | Sans adaptation | Avec adaptation |
|---|---:|---:|
| Heures hors de la plage de confort 19–23 °C | 48 | 13 |
| Degrés-heures hors confort | 94,41 | 6,81 |
| Électricité estimée (COP supposé 3) | 78,33 kWh | 118,33 kWh |
| Coût estimé (tarif supposé 0,20 €/kWh) | 15,67 € | 23,67 € |

Le confort simulé s’améliore tandis que l’électricité estimée augmente de
40 kWh et le coût estimé de 8 €. Ces résultats viennent d’un modèle thermique
monozone, d’une occupation simulée et de paramètres non calibrés sur le
bâtiment. L’action n’est pas produite par une alerte de chaleur.

## Écarts et limites

- Aucun jeu annoté de pannes/anomalies réelles n’est disponible.
- Une seule implantation et une seule période de données sont évaluées.
- Le modèle et les seuils ne sont pas validés en exploitation ou sur un flux IoT.
- Les données d’occupation et d’état thermique sont simulées.
- Les sorties, modèles et sources complètes sont locales et ignorées par Git;
  elles doivent être régénérées ou fournies pour reproduire les graphiques.
- Python 3.12, recommandé dans le README, n’a pas été testé dans
  l’environnement courant.
- Aucun gain, diagnostic HVAC ou retour sur investissement réel n’est établi.

## Conclusion

Le prototype satisfait les critères fonctionnels de démonstration locale M1–M5,
avec les réserves ci-dessus. Il ne satisfait pas un critère de détection de
pannes réelles, faute de vérité terrain, et ne doit pas être présenté comme un
système de commande ou d’économie d’énergie validé.
