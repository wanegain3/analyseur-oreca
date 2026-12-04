# Utiliser l'explorateur sur ses propres campagnes

**Aucun fichier de configuration à préparer.** L'application découvre les fichiers et propose les associations et les valeurs invalides connues (liste dans `config.py`) ; vos décisions sont enregistrées dans `app/profils/<campagne>.json`, jamais dans les données.

## Organisation

```text
app/donnees/
├── 2026-11-20_nuit_aileron/        ← une campagne = un sous-dossier
│   ├── resultats.csv
│   ├── notice.txt
│   └── details/capteurs.txt
└── soufflerie_semaine_47/
    └── …
```

- Un sous-dossier immédiat de `donnees/` = une campagne indépendante, avec autant de sous-dossiers que nécessaire.
- Formats lus : CSV et TXT tabulaires (séparateur `,` `;` tabulation ou `|`, UTF-8 ou Windows-1252). Les `.vtp` ne sont décrits que par leurs métadonnées ; les autres formats sont listés comme « Non pris en charge ». Exportez vos résultats Fluent, Star-CCM+ ou Excel en CSV.

## Contraintes de format des données

- **Une seule ligne d'en-tête**, en première ligne ; pas de ligne de titre ni d'unités au-dessus ou en dessous.
- **Décimale** : le point décimal est lu directement. La virgule décimale est convertie automatiquement :
  - une colonne dont au moins 90 % des valeurs renseignées ressemblent à un nombre à virgule (`1,25`, `-3`, `12,5`), dont au moins une avec virgule, devient numérique (constante `DECIMALE_SEUIL`) ; ses autres valeurs deviennent vides ;
  - limites :
    - avec le séparateur `,`, une virgule décimale non guillemetée (`1,25` au lieu de `"1,25"`) coupe la valeur en deux champs : exportez avec `;` comme séparateur ;
    - séparateur de milliers (`1 250,5`, `1.250,5`) non géré : la colonne reste textuelle ;
    - ligne d'unités sous l'en-tête non gérée (voir ci-dessus).
- **Une clé d'association = une seule colonne**, entière ou texte, unique dans le fichier de synthèse et reprise telle quelle dans chaque fichier de détail. Les clés composées et les associations plusieurs-à-plusieurs ne sont pas gérées.
- Fichiers de plus de 200 Mo : non chargés (exporter un sous-ensemble ou modifier `FICHIER_MAX_MO`).

## Pour que les propositions fonctionnent

- **Associations :** prévoir dans chaque fichier de détail une colonne qui reprend l'identifiant de l'essai. Sinon, utilisez « ＋ Créer une association » dans Préparer.
- **Valeurs manquantes :** une cellule vide, `NA`, `N/A`, `NaN`, `null`… (`VALEURS_MANQUANTES_TEXTE`) est lue comme manquante. Un autre texte (`---`, `?`) rendrait la colonne textuelle (sauf dans une colonne à virgule décimale convertie, où il devient vide) : ajoutez-le à cette liste.
- **Valeurs « pas de mesure » :**
  - chaque nombre de la liste `VALEURS_SENTINELLES` (`-9999`, `-999`, `-99`, `9999`, `99999`, `999999` au départ) présent dans une colonne numérique est proposé comme invalide dans Préparer ; vous confirmez ou ignorez ;
  - si vos données utilisent un autre code (`-777`…), ajoutez-le à cette liste dans `config.py`, ou déclarez-le dans Préparer › Valeurs invalides ;
  - n'y mettez pas `0` ni `-1`, trop souvent des mesures réelles ; les notices ne sont pas lues pour cette fonction ;
  - modifier `VALEURS_SENTINELLES` ne touche pas aux corrections déjà confirmées ni aux refus enregistrés dans `app/profils/<campagne>.json`.
- L'onglet Qualité d'Explorer signale les valeurs de `VALEURS_SENTINELLES` présentes dans les données, sans les corriger.

## Parcours

1. Copier les fichiers dans un nouveau dossier de `app/donnees/`, cliquer sur **Actualiser**, choisir la campagne.
2. **Récupérer les données** : vérifier tableaux, documents et erreurs.
3. **Préparer les données** : accepter, refuser ou créer les associations ; confirmer les valeurs invalides ; définir les identifiants d'essais.
4. **Explorer les données** : choisir la source et la version (d'origine ou corrigée), puis l'analyse.
5. **Questionner l'IA sur les données** (facultatif) : poser une question, joindre au besoin un résumé ou des lignes, vérifier dans l'aperçu, puis cliquer sur « Envoyer à Claude Code ». Exporter la conversation pour la conserver.

## Que modifier ?

Les constantes citées sont dans `app/explorateur/config.py` (liste complète : SPEC § 7). Relancer l'application après modification.

- Après modification d'une constante de lecture (`VALEURS_MANQUANTES_TEXTE`, `DECIMALE_SEUIL`, `SEPARATEUR_LIGNES`, `SEPARATEUR_COHERENCE`, `FICHIER_MAX_MO`, `SNIFF_OCTETS`, `VTK_ENTETE_OCTETS`) :
  relancer l'application, cliquer sur **Actualiser** (les fichiers lus sont en cache), puis relancer `.venv\Scripts\python.exe -m pytest -q` dans `app/`.
- `interface.md` et la SPEC § 7 citent les valeurs par défaut : à mettre à jour si les documents servent encore de référence.

| Besoin | Où | Quoi |
|---|---|---|
| Nouvelle campagne | `app/donnees/` | nouveau sous-dossier |
| Associations, corrections, identifiants | page Préparer | enregistrement automatique dans `app/profils/<campagne>.json` |
| Remettre à zéro les décisions d'une campagne | `app/profils/` | supprimer `<campagne>.json`, puis Actualiser |
| Exigence des suggestions d'association | `config.py` | `SEUIL_SUGGESTION` (0,9 : 90 % des valeurs de détail retrouvées) |
| Textes lus comme manquants (`NA`, `N/A`…) | `config.py` | `VALEURS_MANQUANTES_TEXTE` |
| Nombres « pas de mesure » (proposés dans Préparer, signalés dans Qualité) | `config.py` | `VALEURS_SENTINELLES` : ajouter les codes de vos instruments (ex. `-777`) |
| Seuils d'analyse | `config.py` | regroupement `REGROUPEMENT_TEXTE_MAX` / `REGROUPEMENT_ENTIER_MAX`, couleur `COULEUR_MAX`, `CLASSES_HISTOGRAMME`, `COMPARATEUR_ESSAIS`, `COMPARATEUR_MESURES`, `CORRELATIONS_AFFICHEES`, `CORRELATIONS_TOP`, `PAIRES_MIN` |
| Reconnaissance des tableaux | `config.py` | `SEPARATEUR_LIGNES`, `SEPARATEUR_COHERENCE`, `SNIFF_OCTETS` |
| Virgule décimale | `config.py` | `DECIMALE_SEUIL` (0,9 : 90 % des valeurs au format « 1,25 » ; 1 : toutes ; une valeur supérieure à 1 désactive la conversion) |
| Lecture des `.vtp` / `.vtk` | `config.py` | `VTK_ENTETE_OCTETS` (octets d'en-tête lus pour les métadonnées) |
| Aperçu de Récupérer les données | `config.py` | `APERCU_LIGNES` (lignes affichées) |
| Plafonds (taille de fichier, points, envoi à Claude) | `config.py` | `FICHIER_MAX_MO`, `GRAPHIQUE_MAX_POINTS`, `TABLEAU_MAX_LIGNES`, `PROMPT_MAX_OCTETS`, `PLAGE_MAX_LIGNES`, `TOUTES_MAX_LIGNES` |
| Historique transmis à Claude | `config.py` | `HISTORIQUE_MAX_MESSAGES` (10 : nombre maximal de questions et réponses précédentes reprises dans le prompt quand « Inclure l'historique » est coché) |
| Délais de Claude Code | `config.py` | `CLAUDE_TIMEOUT_S` (180 s : au-delà, l'envoi échoue avec « Claude Code n'a pas répondu… » et le brouillon est conservé) ; `AIDE_TIMEOUT_S` (30 s : vérification `claude --help` au premier affichage de Questionner) |
| Domaine métier transmis à Claude | `config.py` | `CONSIGNES_CLAUDE` : remplacer « aérodynamique numérique et expérimentale » par votre domaine |
| Questions suggérées | `app/vues/` | rechercher le texte « Pistes d'analyse » (libellés et questions, qui parlent « d'essais ») |
| Vocabulaire « essai » | libellés de `app/vues/` | rechercher « essai » dans VS Code (Ctrl+Maj+F, « fichiers à inclure » : `app/vues`) : « Identifiants d'essais », « Essai de référence », « Essais comparés », messages du Comparateur… ; adapter les textes et `interface.md` ensemble |
| Couleurs | `app/.streamlit/config.toml` | section `[theme]` |
| Conventions d'équipe | copie de `formation/fiche_conventions_modele.md` | mémo humain |
| Nouvelle analyse ou nouveau format | SPEC puis code | faire évoluer la SPEC, puis le code avec Claude Code |
