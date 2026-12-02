# Le modèle

Le modèle estime la probabilité qu'un employé quitte l'entreprise. Il vient du projet 4
(TechNova Partners) et l'API le sert sans le réentraîner. Une alerte sert à décider qui
rencontrer en entretien. Elle ne suffit pas à elle seule pour prendre une décision RH.

| | |
| --- | --- |
| Version servie | `1.0.0`, exportée le 23 novembre 2026 |
| Algorithme | `HistGradientBoostingClassifier` (scikit-learn 1.9.1, Python 3.12) |
| Entrée | 25 champs RH bruts, transformés en 44 variables |
| Sortie | Probabilité de départ entre 0 et 1, et alerte si elle atteint le seuil |
| Seuil | 0,445 |
| Fichiers | [src/attrition_api/artefacts/](../src/attrition_api/artefacts/) : `modele_attrition.joblib` et sa description `modele_attrition.json` |

## Données d'entraînement

Les trois extraits RH du projet 4 (SIRH, évaluations, sondage) sont rapprochés par
l'identifiant de l'employé : 1 470 employés, dont 237 départs (16 %). Le découpage est
stratifié, 80 % pour l'entraînement et 20 % pour le test, avec la graine 42 : 1 176 employés
d'un côté, 294 de l'autre. Le jeu de test n'a servi qu'à la mesure finale.

Ces données restent hors de Git. La table `employes` de la base les contient, avec le jeu
(`train` ou `test`) de chaque employé ([BASE_DE_DONNEES.md](BASE_DE_DONNEES.md)).

## Variables

[src/attrition_api/features.py](../src/attrition_api/features.py) reprend les
transformations du projet 4 :

- **20 champs repris tels quels :** âge, revenu, expérience, ancienneté, notes de
  satisfaction et d'évaluation, augmentation, formations, distance, etc.
- **3 champs encodés :** genre et heures supplémentaires en 0/1, fréquence de
  déplacement en 0, 1 ou 2.
- **4 variables calculées :**
  - `satisfaction_moyenne` : moyenne des quatre notes de satisfaction ;
  - `annees_par_employeur` : expérience totale divisée par le nombre d'employeurs ;
  - `part_carriere_technova` : part de la carrière passée dans l'entreprise ;
  - `ratio_salaire_mediane_poste` : salaire rapporté à la médiane de son poste.
- **18 indicatrices** pour le statut marital, le poste et le domaine d'études.

Cinq colonnes des extraits ne sont pas utilisées. Le nombre d'heures de travail, les
enfants et le nombre de subordonnés ont la même valeur pour tout le monde. Le niveau
hiérarchique est corrélé à 0,95 avec le salaire. Le département est redondant avec le poste.

Les médianes de salaire par poste sont **figées** dans `modele_attrition.json`. Recalculée
sur un seul employé, une médiane serait son propre salaire, et le ratio vaudrait toujours 1.

## Choix du modèle et du seuil

Sur le jeu d'entraînement, le projet 4 a comparé par validation croisée stratifiée à cinq
plis un modèle naïf, une régression logistique, une forêt aléatoire et un
HistGradientBoosting. La forêt sur-apprenait nettement. L'HistGradientBoosting a été
retenu, puis réglé par `RandomizedSearchCV` (40 combinaisons) sur la PR-AUC, adaptée à une
classe minoritaire. Pour le déséquilibre des classes, `class_weight="balanced"` a été
préféré à SMOTE et au sous-échantillonnage, pour un résultat équivalent et plus simple.

Le seuil maximise le **F2** sur les prédictions hors pli de l'entraînement. Le F2 donne deux
fois plus de poids au rappel qu'à la précision : manquer un départ coûte plus cher qu'un
entretien de trop. Le jeu de test n'a pas servi à choisir le seuil.

## Performances sur le jeu de test

Sur les 294 employés du test, dont 47 départs :

| Mesure | Valeur | Lecture |
| --- | --- | --- |
| Rappel | 0,70 | 33 départs détectés sur 47 |
| Précision | 0,34 | Une alerte sur trois correspond à un départ |
| F2 | 0,58 | |
| PR-AUC | 0,50 | Contre 0,16 pour un modèle au hasard |

| | Prédit : reste | Prédit : part |
| --- | --- | --- |
| **Reste** | 183 | 64 fausses alertes |
| **Part** | 14 départs manqués | 33 |

Ces chiffres sont dans `modele_attrition.json`. La requête
`performances_test` de [db/requetes.sql](../db/requetes.sql) les recalcule depuis la base,
à partir des prédictions demandées à l'API pour les employés du test.

## Limites

- **Petite fuite de données.** Les médianes de salaire ont été calculées sur les 1 470
  employés, test compris. L'effet est faible : une médiane par poste, sur une seule
  variable. Elles sont gardées pour reproduire exactement le modèle du projet 4, et seront
  recalculées sur le seul train au prochain entraînement.
- **Probabilités gonflées.** Avec `class_weight="balanced"`, les probabilités ne sont pas
  des pourcentages réels : 0,96 ne veut pas dire 96 % de chances de partir. Elles servent
  à classer les employés et à les comparer au seuil.
- **Peu de données.** 47 départs dans le test : les mesures varient de plusieurs points
  d'un découpage à l'autre.
- **Profils inhabituels.** Pydantic refuse les valeurs impossibles ou inconnues, mais un
  profil valide et rare est prédit avec moins de fiabilité.
- **Données personnelles.** Le genre et le statut marital font partie des variables. Leur
  usage doit être validé avec les RH et le DPO avant une mise en production.

## Garanties dans l'API

- **Fichier vérifié :** l'API ne charge le modèle que si son empreinte SHA-256 correspond à
  celle de `modele_attrition.json`.
- **Version unique :** une version déjà enregistrée en base avec une autre empreinte bloque
  le démarrage.
- **Prédictions reproductibles :** les tests vérifient les probabilités des employés 478,
  734 et 1839 du jeu de test (`tests/donnees/exemples_reference.json`), au milliardième près.
- **Versions figées :** scikit-learn est fixé à 1.9.1 dans `pyproject.toml`, car un modèle
  joblib ne se recharge de façon sûre qu'avec la version qui l'a créé.

## Maintenance

### Suivi courant

Chaque prédiction est enregistrée avec ses données d'entrée. Une fois par mois, l'équipe
data lance ces requêtes :

```bash
docker compose exec -T db psql -U attrition -d attrition < db/requetes.sql
```

`synthese` donne le volume, les alertes et la probabilité moyenne, `alertes_par_poste` la
répartition par poste, et `performances_test` les résultats sur les employés du test.

Signes d'alerte :
- le taux d'alerte s'écarte nettement des 33 % du jeu de test ;
- un poste concentre soudain les alertes ;
- beaucoup de réponses 422 dans les logs de l'API : les données envoyées ne ressemblent
  plus à celles de l'entraînement.

### Quand réentraîner

- Tous les ans, après la campagne d'évaluations annuelles et le sondage interne.
- Plus tôt si l'un des signes d'alerte persiste deux mois de suite.
- Dès qu'une modalité nouvelle apparaît : nouveau poste, nouveau domaine d'études.
  L'API la refuse jusqu'au prochain modèle.
- Quand on connaît les départs réels des employés prédits il y a un an. On peut alors
  mesurer le rappel en conditions réelles.

## Protocole de mise à jour

1. **Entraîner** dans le projet 4 avec de nouveaux extraits, avec les mêmes règles : graine
   42, découpage stratifié 80/20, validation croisée à cinq plis sur le train, seuil par
   F2 sur les prédictions hors pli, médianes de salaire calculées sur le seul train.
2. **Comparer** le nouveau modèle à l'actuel sur le même jeu de test. Le remplacer
   seulement si la PR-AUC progresse sans baisse de rappel au seuil retenu.
3. **Exporter** sur une branche `feature/modele-X.Y.Z` :
   ```bash
   # dans scripts/exporter_modele.py : VERSION_MODELE = "X.Y.Z"
   uv run python scripts/exporter_modele.py --source ../technova-attrition
   ```
   Le script vérifie que l'API reconstruit les 44 variables, met à jour l'artefact et sa
   description, puis régénère les probabilités de référence des tests.
4. **Vérifier** avec `uv run pytest`. Les tests qui comparent des probabilités fixes
   échouent si le modèle a changé : relire les nouvelles valeurs avant de les accepter.
5. **Livrer** par une PR, puis une nouvelle version de l'API avec son tag
   (voir [Publier une version](../README.md#publier-une-version)).
6. **Déployer** avec `docker compose up -d --build`. Au démarrage, l'API ajoute la
   nouvelle version dans la table `modeles`. Les anciennes prédictions gardent la version
   qui les a produites.
7. **Comparer en base** les deux versions : redemander la prédiction des employés du
   test, puis lancer `performances_test`, qui donne une ligne par version de modèle.

Pour revenir en arrière, redéployer la version précédente de l'API. L'ancien modèle et son
empreinte sont toujours en base.
