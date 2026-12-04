# Plan de réalisation — cinq étapes

**Références :** [intent.md](intent.md) · [spec.md](spec.md) · [interface.md](interface.md). Ce plan fixe l'ordre, les fichiers et la réception de chaque étape ; la SPEC et interface.md restent la référence des règles et des textes.

**Règles communes :** celles de `.claude/CLAUDE.md`, plus :
- réaliser **exactement** ce qui est listé, sans anticiper l'étape suivante ;
- écrire les tests indiqués sur de petits tableaux synthétiques (`tmp_path`, aides de `tests/outils.py`), sans utiliser les fichiers de `donnees/` ; une valeur sentinelle s'écrit `config.VALEURS_SENTINELLES[0]` ou passe par un `monkeypatch` de la liste, jamais un nombre en dur ;
- les tests de pages utilisent `streamlit.testing.v1.AppTest`, avec `config.DONNEES` et `config.PROFILS` redirigés vers `tmp_path` par `monkeypatch` ; ils vérifient l'absence d'exception et la présence des composants essentiels, sans reproduire les interactions complexes ;
- exécuter `.venv\Scripts\python.exe -m pytest -q` et corriger jusqu'à la réussite ;
- le résumé final indique les fichiers créés, le résultat des tests et les points à vérifier dans l'application.

| Étape | Contenu |
|---|---|
| 1. Initialiser | environnement, structure, navigation |
| 2. Découvrir | lecture, statuts, profils, page Récupérer les données |
| 3. Préparer | associations, corrections, profils JSON, sources, page Préparer, composeur |
| 4. Explorer | sept analyses, page Explorer |
| 5. Questionner | conversation, aperçu, appel `claude -p`, export |

## Étape 1 — Initialiser

- Créer `.venv` dans `app/` avec le Python déjà installé (3.11 ou plus récent ; `py -m venv .venv`, sinon `python -m venv .venv`), **sans mettre à jour pip**. Écrire `requirements.txt` (SPEC § 1) et installer.
- Créer l'arborescence de la SPEC § 1 : `explorateur/config.py` complet (chemins, constantes § 7, `CONSIGNES_CLAUDE` § 5.5) ; les autres modules avec leurs fonctions principales en signatures documentées.
- `app.py` complet (interface.md § 1 et § 2), statut « Prêt pour l'exploration » provisoire ; chaque vue affiche son titre et, sans campagne, le message prévu.
- Tests : `test_inventaire.py` — liste des campagnes depuis un dossier temporaire (sous-dossiers seulement, fichiers racine ignorés) ; `test_app.py` — l'application s'affiche sans exception avec et sans campagne.

**Réception :** quatre pages en haut, titres identiques aux libellés de navigation ; chaque sous-dossier de `donnees/` apparaît dans « Campagne » (`_` affichés comme espaces).

## Étape 2 — Découvrir

- `inventaire.py` : SPEC § 2 complète (statuts, lecture CSV/TXT, VTK, profils, signature).
- `.venv\Scripts\python.exe -m explorateur.inventaire` affiche, pour chaque campagne, le nombre de fichiers par statut, les tableaux (lignes × colonnes) et les fichiers non exploitables ou avec avertissement.
- `vues/donnees.py` : page Récupérer les données complète (interface.md § 3) ; chargement mis en cache (SPEC § 2.4).
- Tests :
  - séparateurs `,` et `;` ; fichier à fins de ligne CRLF dont la dernière colonne est entre guillemets (reste un tableau) ; en-têtes à espaces de bord ; TXT narratif → Document ; fichier vide → Erreur de lecture sans bloquer les autres ; en-tête VTK avec guillemets simples → Métadonnées seules ;
  - types entier / décimal / texte et colonne unique ; textes `NA`, `N/A`, `NaN`, `null` et cellule vide lus comme manquants (la colonne reste numérique) ;
  - virgule décimale (SPEC § 2.2, point 5) : colonne à virgule décimale convertie en nombres (séparateur `;`, et `"1,25"` guillemeté avec `,`) ; colonne texte contenant quelques virgules non convertie ;
  - seuil `DECIMALE_SEUIL` (colonne sous le seuil non convertie) ; cellule vide d'une colonne convertie lue comme manquante ; colonne entière classique inchangée.

**Réception :**
- les quatre indicateurs correspondent à l'inventaire (dans l'ordre Documents, Données disponibles, Lignes, Erreurs de lecture) ;
- une carte par tableau ; aucun aperçu au départ, aperçu au clic sur « Aperçu » ;
- l'inventaire indique le statut et le contenu de chaque fichier (SPEC § 2.2) ; « Lire » ouvre une notice sans quitter la page.

## Étape 3 — Préparer

- `preparation.py` : SPEC § 3 complète :
  - `evaluer_association`, suggestions, confirmation / annulation / modification / refus / réexamen ;
  - propositions de valeurs invalides (liste des sentinelles) et déclarations manuelles, identifiants, profil JSON (§ 3.4) ;
  - construction des sources (§ 3.5) en versions d'origine et corrigée ;
  - `.venv\Scripts\python.exe -m explorateur.preparation` affiche, par campagne, les propositions et les décisions.
- `vues/preparer.py` : page Préparer complète (interface.md § 4) ; compteur de la barre latérale branché sur les propositions réelles ; encadré « N proposition(s) à examiner » ajouté **tout en bas** de la page Récupérer les données (après l'inventaire), avec son bouton à droite (interface.md § 3).
- `questionner.py` : **composeur uniquement** (SPEC § 5.1 à 5.3) : `composer()` et masquage, sans interface ni appel.
- Tests :
  - associations : 1–1 avec effectifs ; 1–N ; N–N sans suggestion et bloquée ; principale à inverser ; persistance (confirmer → recharger → annuler) ;
  - corrections : seules les valeurs de la liste des sentinelles sont proposées, une proposition par tableau et par valeur ; liste personnalisable (`monkeypatch`) ; correction appliquée seulement en version corrigée ; vue résumée 1–N sans duplication ;
  - composeur conforme au modèle : résumé, plage, toutes les lignes, dépassement de plafond, alias stables entre deux appels, masquage des clés d'association dans les deux tableaux transmis ;
  - `test_pages.py` : page Préparer (carte, formulaires, associer puis annuler, clé décimale refusée).

**Réception :** critères SPEC § 8.2 à 8.4 vérifiés dans l'application (hors signalement dans Qualité et vue résumée, vérifiés à l'étape 4) :
- chaque paire de tableaux à clé commune donne une carte chiffrée ; une clé décimale est refusée en création manuelle par un message court au-dessus des sélecteurs ;
- « Associer ces tableaux » confirme en un clic (l'association rejoint le tableau des associations, la croix l'annule) et le compteur de la barre latérale suit les propositions restantes.

## Étape 4 — Explorer

- `analyses.py` : les sept analyses de la SPEC § 4, fonctions pures sur DataFrame.
- `vues/explorer.py` : page Explorer complète (interface.md § 5), états vides compris.
- Tests :
  - X/Y (points tracés et ignorés, échantillonnage au-delà du plafond) ; comparateur (écart et écart relatif, référence nulle) ;
  - corrélation de Pearson sur toutes les mesures, y compris au-delà de celles affichées ; agrégations par groupe ;
  - qualité : doublons, valeurs invalidées, valeurs sentinelles signalées sans modification des données ; une colonne texte n'est jamais comptée ;
  - variable présélectionnée de Distributions jamais un identifiant possible lorsqu'une autre mesure variable existe ;
  - `test_pages.py` : sept onglets sur une source associée, version corrigée par défaut, états vides.

**Réception :** critère SPEC § 8.5 :
- la source associée est proposée par défaut avec sa synthèse ;
- X/Y affiche par défaut une colonne de la table secondaire en X et une de la principale en Y, avec le compte des points tracés et ignorés ;
- les sept onglets répondent ou affichent leur état vide ; l'export CSV s'ouvre en colonnes dans Excel.

## Étape 5 — Questionner

- `questionner.py` : vérification de compatibilité et `envoyer()` (SPEC § 5.5) ; export Markdown (§ 5.4).
- `vues/questionner.py` : page complète (interface.md § 6), y compris l'aperçu `st.dialog`, la conservation du brouillon et la mécanique d'envoi en deux temps ; le message d'accueil de la conversation vide (titre, légende et suggestions) est **dans une bulle de Claude** (`st.chat_message("assistant")`).
- Tests avec **exécuteur simulé uniquement** :
  - commande exacte (arguments, stdin, répertoire de travail hors de `app/`) ; succès ; code non nul, délai dépassé et sortie vide sans réponse ajoutée ;
  - deux tours avec historique sans données réinjectées et sans nom masqué en clair ; export contenant le prompt exact ;
  - `test_pages.py` : page initiale, suggestion sans envoi, envoi réussi puis brouillon vidé, échec qui conserve le brouillon, message vide, plafond dépassé, CLI absente, effacement, aperçu identique à l'envoi direct.

**Réception :** critères SPEC § 8.6 à 8.8, dont au moins un véritable envoi depuis l'application, un second message avec historique, l'ouverture puis la fermeture de l'aperçu sans envoi et un envoi depuis l'aperçu.

## Fin

Les cinq étapes sont réalisées ; l'application est utilisable sans Claude ; `donnees/` est inchangé ; les critères de la SPEC § 8 sont satisfaits.
