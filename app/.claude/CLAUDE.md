# Instructions durables — Explorateur de données

- Racine du projet : `app/`. Les exigences sont dans `work/explorateur-aerodynamique/` : `intent.md`, `spec.md` (règles et valeurs), `interface.md` (pages et textes), `plan.md` (étapes). Ce sont les seules références ; ne lire que le contenu de `app/`.
- Réaliser **uniquement l'étape demandée** du plan, puis s'arrêter avec un résumé court. Si le prompt demande explicitement plusieurs étapes, les enchaîner dans l'ordre en lançant les tests après chacune, et ne s'arrêter qu'après la dernière, avec un bilan court par étape. Ne pas ajouter de fonctionnalité, d'abstraction ou de dépendance absente de la SPEC.
- Respecter l'architecture de la SPEC § 1 : calculs dans `explorateur/` sans Streamlit, affichage dans `vues/`. Valeurs normatives uniquement dans `explorateur/config.py`.
- Recopier les textes affichés (titres, info-bulles, légendes, messages) depuis `interface.md` et la SPEC, sans les reformuler.
- Aucun nom de campagne, de fichier ou de colonne d'exemple dans le code applicatif ni dans les tests.
- `donnees/` est en **lecture seule** : n'y créer aucun fichier (ni `.venv`, ni cache, ni profil). Chemins résolus depuis `config.APP_DIR`.
- Environnement : `.venv` dans `app/` (`py -m venv .venv`, sinon `python -m venv .venv`), Python déjà installé, pas de mise à jour de pip. Lancer Python par `.venv\Scripts\python.exe -m …`.
- Tests : `.venv\Scripts\python.exe -m pytest -q`, sur de petits tableaux synthétiques. Pas de serveur Streamlit, de navigateur, de capture ni de lecture de journaux : l'utilisateur vérifie l'interface lui-même.
- Streamlit : composants natifs uniquement, aucun CSS, HTML ou JavaScript injecté.
- Questionner : `claude -p` uniquement via `explorateur/questionner.py`, avec la commande exacte de la SPEC § 5.5 ; **aucun appel réel de Claude pendant le développement ou les tests** (exécuteur simulé).
- Ne jamais lire ni écrire `.env*` ou `.streamlit/secrets.toml`.

# Conventions constatées

Vide au démarrage. N'ajouter ici que des conventions stables découvertes pendant la réalisation (une ligne chacune).

- Lecture CSV/TXT : `index_col=False` s'ajoute à l'appel de la SPEC § 2.2 (validé par l'utilisateur) pour qu'un séparateur en fin de ligne ne décale pas les colonnes.
