# Surveillance de la vue Pilotage

Mise à jour : 12 décembre 2026. La vue Pilotage rejoue des mesures horaires
locales et historiques. Aucun capteur connecté ni flux GTB n'est fourni.

## Règle livrée

Le gestionnaire voit la consommation révélée, la référence attendue, leur écart,
la température extérieure et un état lisible. L'interface n'affiche pas la
prévision adaptative XGBoost; cette prévision reste un benchmark séparé.

La référence d'exploitation est `outputs/models/reference_model.joblib`. Elle
utilise le calendrier de l'heure cible et la météo H-1 préparée de façon causale.
Elle n'utilise pas les lags/moyennes de consommation, le scénario HVAC, la mesure
non injectée en arrière-plan, ni le futur. À chaque heure, elle est calculée
avant de révéler la mesure. L'injection locale éventuelle s'applique ensuite à
la copie du rejeu et l'écart est calculé contre cette référence.

La règle `outputs/models/reference_alert_rule.json` porte le seuil positif du
99e percentile des résidus de référence sur `validation`. Le modèle est ajusté
sur les lignes valides de `train`; le test n'est utilisé ni pour l'entraînement
ni pour la calibration. L'artefact généré le 11 décembre 2026 a un seuil de
+4,076 kWh calculé sur 4 342 heures de validation.

Une heure au-dessus du seuil donne « À surveiller ». Deux heures consécutives
au-dessus du seuil donnent « Surconsommation » avec explication, durée et action
prudente. Un retour sous seuil clôt l'épisode. Une lacune casse la séquence et
ne donne jamais « Normal ». Modèle/calibration absents ou incompatibles rendent
la surveillance indisponible; une référence ou une mesure absente rend les
mesures insuffisantes.

Le seuil est recréé par :

```bash
python -m twin.reference
```

La commande produit les deux artefacts ci-dessus. L'ordre des variables est
vérifié au chargement. Un fichier absent, non calibré ou incompatible désactive
la surveillance au lieu de fournir une conclusion normale.

## Rejeu et graphique

L'horloge Streamlit traite une heure par tic : référence avant révélation de la
mesure, puis actualisation de l'état et du graphique. Le graphe propose 24 h,
7, 30 ou 90 jours et s'arrête à l'heure courante du rejeu. Les valeurs horaires
rejouées ont priorité sur les historiques sources, y compris au-delà de 24 h;
les références ne sont affichées que pour les heures effectivement évaluées.
Changer la fenêtre ne redémarre ni ne déplace le rejeu. Les observations du
rejeu sont conservées pour 90 jours et les lags causaux sont maintenus selon
leur propre besoin.

La seule injection de l'application est HVAC. Elle ajoute de 1 à 10 kWh/h à la
consommation électrique totale (8 par défaut) pendant 24 heures au plus. Le
réglage change à la prochaine heure non traitée. Arrêter le scénario met fin
aux prochaines injections sans arrêter l'horloge; les heures déjà révélées
restent dans l'historique. Il s'agit d'une hypothèse de hausse de type CVC,
non d'une sous-mesure ou d'une commande d'équipement.

## Résultats et portée

L'évaluation sur le test réservé après gel des artefacts rapporte MAE 2,455 kWh
pour la référence et 1,075 kWh pour la prévision adaptative du benchmark. La
référence est donc moins précise; elle reste indépendante des lags qui auraient
pu absorber une injection.

Avec seuil inchangé (+4,076 kWh), le chemin horaire de `Playback` a été testé
sur les fenêtres de 24 h suivantes :

| Début local | Sans injection | Injection HVAC +8 kWh/h | Résultat de l'alerte |
| --- | --- | --- | --- |
| 01/07/2017 00:00 | 0 h au-dessus du seuil, 0 épisode | 24 h injectées, épisode au tic 2 | 01/07 à 01:00 |
| 15/08/2017 08:00 | 3 h isolées, 0 épisode | 24 h injectées, épisode au tic 2 | 15/08 à 09:00 |
| 14/09/2017 08:00 | 3 h au-dessus du seuil, dont un épisode | 24 h injectées, épisode au tic 2 | 14/09 à 09:00 |

Sur juillet-décembre sans injection, 4 414 résidus étaient valides, 2 heures
insuffisantes, 468 au-dessus du seuil, et 78 épisodes persistants totalisaient
410 heures. Les historiques ne portent pas assez d'annotations métier pour
qualifier ces épisodes de faux positifs confirmés. Ce volume est une charge à
faire examiner par un exploitant et empêche de présenter le seuil comme prêt à
l'exploitation.

Cette mesure ne représente pas un taux de rappel ou de faux positifs en
production. Le benchmark adaptatif/XGBoost est une évaluation distincte; il
n'est pas la ligne de référence affichée et ne déclenche pas l'alerte de cette
vue. Les températures intérieures et l'occupation sont simulées; les valeurs
historiques ne sont pas des mesures GTB en direct.

## Avant une mise en production

- Valider avec les exploitants les compteurs, unités, fuseaux, période et délai
  d'agrégation, qualité des données et règle de traitement des lacunes.
- Construire un connecteur GTB authentifié, en lecture seule, et le faire
  qualifier en sécurité; il n'existe pas dans ce dépôt.
- Recalibrer sur des saisons représentatives, avec des incidents confirmés et
  des périodes normales annotées; valider les seuils avec les équipes métier.
- Définir acquittement, journal d'audit, escalade, responsables et suivi de
  dérive. Les épisodes actuels ne sont pas persistés hors de la session.
- Prévoir versionnement, sauvegarde, supervision de fraîcheur et procédure de
  retour arrière avant un pilote. Aucune écriture Supabase n'est réalisée par
  le parcours courant.

La recommandation reste « comparer les relevés et vérifier le compteur, puis
contrôler les horaires et consignes CVC; solliciter un mainteneur si l'écart
persiste ». Le produit ne diagnostique pas d'équipement, n'applique pas
l'action et ne chiffre pas d'économie réelle.