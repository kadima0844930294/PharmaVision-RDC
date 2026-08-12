# PharmaVision RDC — Python + IA + SQLite

Application complète de gestion pharmaceutique : pages publiques, recherche intelligente, localisation, médicaments et lots, alertes de péremption, ventes, pharmacies et personnel.

## Installation dans Visual Studio Code

1. Décompressez le projet et ouvrez son dossier dans Visual Studio Code.
2. Ouvrez **Terminal > Nouveau terminal**.
3. Créez l’environnement : `python -m venv venv`
4. Windows : `venv\Scripts\activate`
5. Installez : `pip install -r requirements.txt`
6. Lancez : `python app.py`
7. Ouvrez : `http://127.0.0.1:5000`

La base `pharmavision.db` est créée et remplie automatiquement au premier lancement.

## Intelligence artificielle

Le modèle Random Forest classe les pharmacies avec : disponibilité, rythme de vente, nombre de jours avant péremption, distance, prix et ouverture. Le module de péremption calcule aussi le risque de perte et recommande une action. Pour un mémoire ou une vraie pharmacie, remplacez ensuite les données synthétiques d’entraînement par l’historique réel des ventes.

## Important avant la mise en production

- changer `app.secret_key` ;
- chiffrer les mots de passe avec Werkzeug ;
- utiliser PostgreSQL ou MySQL pour plusieurs pharmacies ;
- ajouter les comptes et autorisations réels ;
- configurer HTTPS, sauvegardes et notifications SMS/e-mail ;
- vérifier les règles sanitaires et la protection des données en RDC.
