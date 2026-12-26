# ACS – Pilotage et contrôle des commissions (démonstration de la version 1)

Application Streamlit conçue et réalisée par **Anée Marcel**, actuaire et data scientist.
Toutes les données du dossier `data/` sont **fictives** : 300 clients, 6 assureurs (A à F), janvier 2025 à décembre 2026.

## Pages

1. **Synthèse** : commissions dues, reçues, écart à régulariser, par assureur, et origine des écarts.
2. **Commissions par assureur** : paiements reçus (avis, fichier Excel, banque), puis détail contrat par contrat et quittance par quittance, avec export de la liste des écarts.
3. **Encaissements par client** : primes émises et encaissées par client, fiche client et suivi de chaque quittance jusqu'à la remise à l'assureur.
4. **Sinistralité par assureur** : contrats placés, primes acquises, sinistres et S/P par assureur, par branche et par contrat, jusqu'au détail des sinistres.
5. **Points à vérifier** : ce que les rapprochements font ressortir, avec l'action proposée.

## Lancer sur son ordinateur

```
pip install -r requirements.txt
streamlit run app.py
```

## Mettre en ligne gratuitement (Streamlit Community Cloud)

1. Créer un dépôt GitHub (par exemple `acs-pilotage`) et y déposer le contenu de ce dossier, y compris `data/` et `.streamlit/`.
2. Se connecter sur share.streamlit.io avec le compte GitHub, puis « Create app ».
3. Choisir le dépôt, la branche `main` et le fichier `app.py`.
4. Dans les paramètres avancés, choisir l'adresse, par exemple `acs-pilotage-marcelane`, ce qui donne `https://acs-pilotage-marcelane.streamlit.app`.
5. Envoyer ce lien. L'application se met en veille après quelques jours sans visite : le premier visiteur la réveille d'un clic, en une minute environ.

## Fichiers

- `app.py` : les pages et les graphiques.
- `calculs.py` : la lecture des exports et les rapprochements (commissions, paiements, encaissements, sinistralité).
- `rapport_mensuel.py` : le rapport mensuel. L'application utilise les mêmes calculs : avec la période par défaut, ses chiffres sont identiques à ceux du PDF.
- `data/` : les exports simulés (logiciel de gestion, chèques, banque, bordereaux, avis et fichiers de commissions, émissions des assureurs, sinistres) et `points_a_verifier.csv`, produit par le moteur de contrôle.

## Rapport mensuel pour la direction

`rapport_mensuel.py` produit chaque mois un rapport PDF de 9 fiches, à partir des mêmes rapprochements que l'application :
synthèse et décisions proposées, primes, commissions, commissions par assureur, points à traiter,
encaissements à retracer, détail des commissions à régulariser, sinistralité, renouvellements à préparer.

```
pip install playwright matplotlib
playwright install chromium
python rapport_mensuel.py 2026-11
```

Le rapport est écrit dans `rapports/` (PDF et HTML).
