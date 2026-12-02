-- Requêtes d'analyse sur le dataset et les prédictions enregistrées.
-- Chaque bloc commence par « -- nom: ». Pour toutes les exécuter :
--   docker compose exec -T db psql -U attrition -d attrition < db/requetes.sql

-- nom: synthese
-- Volume, alertes et probabilité moyenne par version du modèle et par origine.
SELECT p.version_modele, e.source, m.seuil, COUNT(*) AS predictions,
       SUM(CASE WHEN p.risque_depart THEN 1 ELSE 0 END) AS alertes,
       AVG(p.probabilite) AS probabilite_moyenne
FROM predictions p
JOIN modeles m ON m.version = p.version_modele
JOIN entrees e ON e.id = p.entree_id
GROUP BY p.version_modele, e.source, m.seuil
ORDER BY p.version_modele, e.source;

-- nom: alertes_par_poste
-- Taux d'alerte par poste, du plus élevé au plus faible.
SELECT e.poste, COUNT(*) AS predictions,
       SUM(CASE WHEN p.risque_depart THEN 1 ELSE 0 END) AS alertes,
       AVG(CASE WHEN p.risque_depart THEN 1.0 ELSE 0.0 END) AS taux_alerte
FROM predictions p
JOIN entrees e ON e.id = p.entree_id
GROUP BY e.poste
ORDER BY taux_alerte DESC, e.poste;

-- nom: performances_test
-- Résultats du modèle sur les employés du jeu de test dont la prédiction a été demandée,
-- comparés à leur départ réel. Un employé prédit plusieurs fois compte une seule fois.
SELECT d.version_modele, COUNT(*) AS employes,
       SUM(CASE WHEN emp.a_quitte_l_entreprise THEN 1 ELSE 0 END) AS departs,
       SUM(CASE WHEN d.risque_depart AND emp.a_quitte_l_entreprise THEN 1 ELSE 0 END) AS vrais_positifs,
       SUM(CASE WHEN d.risque_depart AND NOT emp.a_quitte_l_entreprise THEN 1 ELSE 0 END) AS fausses_alertes,
       SUM(CASE WHEN NOT d.risque_depart AND emp.a_quitte_l_entreprise THEN 1 ELSE 0 END) AS departs_manques,
       AVG(CASE WHEN emp.a_quitte_l_entreprise
                THEN CASE WHEN d.risque_depart THEN 1.0 ELSE 0.0 END END) AS rappel
FROM (SELECT DISTINCT e.employe_id, p.version_modele, p.risque_depart
      FROM predictions p
      JOIN entrees e ON e.id = p.entree_id
      WHERE e.employe_id IS NOT NULL) d
JOIN employes emp ON emp.id = d.employe_id
WHERE emp.jeu = 'test'
GROUP BY d.version_modele
ORDER BY d.version_modele;

-- nom: departs_par_departement
-- Par département : taux de départ réel sur tout le dataset, et taux d'alerte parmi les
-- employés déjà prédits.
SELECT emp.departement, COUNT(*) AS employes,
       AVG(CASE WHEN emp.a_quitte_l_entreprise THEN 1.0 ELSE 0.0 END) AS taux_depart_reel,
       COUNT(d.employe_id) AS employes_predits,
       AVG(CASE WHEN d.risque_depart THEN 1.0 WHEN NOT d.risque_depart THEN 0.0 END) AS taux_alerte
FROM employes emp
LEFT JOIN (SELECT DISTINCT e.employe_id, p.risque_depart
           FROM predictions p
           JOIN entrees e ON e.id = p.entree_id
           WHERE e.employe_id IS NOT NULL) d ON d.employe_id = emp.id
GROUP BY emp.departement
ORDER BY taux_depart_reel DESC;
