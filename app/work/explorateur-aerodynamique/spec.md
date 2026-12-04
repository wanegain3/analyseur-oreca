# SPEC — Explorateur de données scientifiques

**Références :** [intent.md](intent.md) · [interface.md](interface.md) · [plan.md](plan.md).
Cette SPEC fixe les **règles de calcul, les comportements et les valeurs par défaut** ; `interface.md` fixe la composition des pages et les textes affichés.
Les deux sont normatifs ; en cas de doute sur un calcul ou la confidentialité, la SPEC prévaut.

**Principe de réalisation :** faire simple et complet. Chaque règle est implémentée telle quelle, sans généralisation supplémentaire. Ce qui n'est pas décrit n'est pas à développer (intent.md, « Hors périmètre »).

## 1. Architecture imposée

```text
app/
├── app.py                    # point d'entrée : page config, barre latérale, st.navigation
├── requirements.txt
├── explorateur/
│   ├── __init__.py
│   ├── config.py             # chemins, valeurs normatives (§ 7), consignes fixes de Claude (§ 5.5)
│   ├── inventaire.py         # découverte, lecture, statuts, profils      (python -m explorateur.inventaire)
│   ├── preparation.py        # associations, corrections, identifiants, profils JSON, sources
│   │                         #                                            (python -m explorateur.preparation)
│   ├── analyses.py           # calculs des sept analyses (sans Streamlit)
│   └── questionner.py        # composeur du prompt, masquage, appel claude -p, export (sans Streamlit)
├── vues/
│   ├── __init__.py
│   └── donnees.py  preparer.py  explorer.py  questionner.py   # une fonction render(campagne) par page
└── tests/
    ├── outils.py             # petits tableaux synthétiques communs aux tests
    ├── test_inventaire.py  test_preparation.py  test_analyses.py  test_questionner.py
    └── test_app.py  test_pages.py                              # pages Streamlit (AppTest)
```

- Le dossier `explorateur/` ne dépend pas de Streamlit (testable par pytest). Les vues ne contiennent pas de calcul métier.
- Chemins résolus depuis `config.APP_DIR = Path(__file__).resolve().parents[1]` : `DONNEES = APP_DIR/"donnees"`, `PROFILS = APP_DIR/"profils"`. Jamais d'écriture dans `donnees/`.
- Dépendances (`requirements.txt`) : `streamlit>=1.67`, `pandas>=2.1`, `plotly>=5.20`, `pytest>=8` (numpy est fourni avec pandas). Python 3.11 ou plus récent. Aucune autre bibliothèque.
- Versions validées : Python 3.12, streamlit 1.67.0, pandas 3.1.1, plotly 7.2.0, pytest 9.2.0.
  Cette version de Streamlit fournit `st.tabs(key=, on_change=, default=)`, `st.container(autoscroll=, horizontal=)`, `st.expander(key=)`, `width="content"` et `on_click="ignore"`, utilisés par interface.md.

## 2. Découverte et lecture

### 2.1. Campagnes et fichiers

- Une **campagne** = un sous-dossier immédiat de `donnees/` (ordre alphabétique). Ses fichiers sont parcourus récursivement, triés par chemin relatif.
- Les fichiers posés directement dans `donnees/` sont ignorés (une légende le signale).
- Ignorer les fichiers et dossiers cachés (nom commençant par `.`) et les verrous Office (`~$…`).
- Un tableau est identifié par son **chemin relatif dans la campagne** (ex. `nuit1/mesures.csv`).
- Son **nom court** est le nom de fichier sans extension ; si deux tableaux ont le même nom court, le nom court devient le chemin relatif sans extension.

### 2.2. Statut unique par fichier

| Statut | Règle | Texte de la colonne « Contenu » de l'inventaire |
|---|---|---|
| **Exploitable** | `.csv` ou `.txt` lu comme tableau : au moins 2 colonnes et 1 ligne de données | « L lignes × C colonnes », suivi des avertissements de lecture (séparés par « · ») |
| **Document** | `.txt` non tabulaire ou `.md` | « Document texte » (contenu consultable par « Lire ») |
| **Document** | images (`.png .jpg .jpeg .gif .svg`), `.pdf` | « Document » |
| **Métadonnées seules** | `.vtp` / `.vtk` : seul l'en-tête XML est lu (`VTK_ENTETE_OCTETS`) ; jamais source d'analyse | « VTK <type> · N points » (type lu dans `<VTKFile type=…>`, défaut PolyData) |
| **Non pris en charge** | autre extension | « Extension non prise en charge » |
| **Non pris en charge** | fichier de plus de `FICHIER_MAX_MO` | « fichier trop volumineux pour cette version » |
| **Erreur de lecture** | fichier de taille 0 | « Fichier vide » |
| **Erreur de lecture** | `.csv` non tabulaire | « Séparateur non reconnu : fichier non tabulaire » ou « Moins de 2 colonnes ou aucune ligne de données » |
| **Erreur de lecture** | exception de lecture | « Lecture impossible (<Exception>: <message>) » ; « Fichier illisible (<Exception>) » si la taille est inaccessible |

Exception levée par `pandas.read_csv` (point 4 ci-dessous) : règle « non tabulaire », donc **Document** si `.txt`, « Lecture impossible (…) » si `.csv`.
Un Document n'est jamais une erreur. Un fichier en erreur n'empêche pas la lecture des autres.

**Lecture des `.csv` / `.txt` :**
1. Encodage : `utf-8-sig`, sinon `cp1252` avec l'avertissement « Encodage de remplacement (Windows-1252) ».
2. Séparateur : `csv.Sniffer` sur les `SNIFF_OCTETS` premiers octets (coupés à la dernière fin de ligne), parmi `,` `;` tabulation `|`.
   Les fins de ligne `\r\n` et `\r` de l'échantillon sont d'abord ramenées à `\n` : le Sniffer échoue sinon sur un fichier CRLF dont la dernière colonne est entre guillemets.
3. Contrôle de cohérence : sur les `SEPARATEUR_LIGNES` premières lignes non vides, le nombre de champs le plus fréquent doit être ≥ 2 et concerner au moins `SEPARATEUR_COHERENCE` des lignes.
   Échec du Sniffer ou du contrôle → non tabulaire : **Document** si `.txt`, **Erreur de lecture** si `.csv`.
4. `pandas.read_csv(sep=…, encoding=…, skipinitialspace=True, na_values=VALEURS_MANQUANTES_TEXTE, keep_default_na=False, on_bad_lines="skip", low_memory=False)` : seuls les textes de `VALEURS_MANQUANTES_TEXTE` sont lus comme « manquant ». Noms de colonnes = en-têtes **sans espaces de bord**.
5. Virgule décimale, colonne par colonne, après la lecture :
   - une colonne lue en **texte** est convertie en nombres si au moins `DECIMALE_SEUIL` de ses valeurs renseignées (espaces de bord retirés) correspondent à `^-?\d+(,\d+)?$` **et** qu'au moins une de ces valeurs contient la virgule ;
   - conversion : `,` remplacée par `.` puis `pd.to_numeric` ; le type (entier ou décimal) suit la règle du § 2.3 ;
   - dans une colonne convertie, les valeurs qui ne correspondent pas deviennent manquantes ; une colonne non convertie reste inchangée ;
   - indépendant du séparateur (`1,25` non guillemeté avec `;`, ou `"1,25"` guillemeté avec `,`) ; avec le séparateur `,`, une valeur `1,25` **non guillemetée** forme deux champs : cas hors de portée ;
   - `DECIMALE_SEUIL` supérieur à 1 désactive la conversion.
6. Moins de 2 colonnes ou aucune ligne → non tabulaire (même règle qu'au point 3).
7. Lignes ignorées = (lignes non vides − 1) − lignes lues ; si > 0, avertissement « Lecture partielle : N lignes ignorées ».
8. Attributs d'en-tête VTK : accepter les guillemets simples et doubles (`NumberOfPoints='1000'` ou `"1000"`).

### 2.3. Profil de colonne

Pour chaque colonne : `type` ∈ {entier, décimal, texte, vide}, renseignées, vides, distinctes, **valeurs uniques** (aucune cellule vide et toutes distinctes), et pour les colonnes numériques min, max, moyenne, médiane, écart-type, atypiques.

- **entier** : numérique et toutes les valeurs renseignées sont entières ; **décimal** : autre numérique ; **texte** : non numérique (booléens compris) ; **vide** : aucune valeur.
- **Atypiques (règle de Tukey)** : valeurs hors de [Q1 − 1,5 × IQR ; Q3 + 1,5 × IQR]. Simple information, **jamais une exclusion ni une proposition à traiter**.

### 2.4. Mise en cache

- `inventaire.charger_campagne(chemin, signature)` est mise en cache par `st.cache_data(show_spinner="Lecture de la campagne…")` dans la couche Streamlit (`vues/donnees.py`, jamais dans `explorateur/`).
- `signature` = tuple `(chemin relatif, taille, date de modification)` de chaque fichier, recalculé à chaque affichage : un fichier modifié est relu automatiquement.
- Le bouton **Actualiser** vide ce cache (`st.cache_data.clear()`) et relance la page. Aucun autre mécanisme de cache.

## 3. Préparation

### 3.1. Associations de tableaux — un seul moteur

`evaluer_association(principale, cle_p, secondaire, cle_s)` sert aux suggestions et à la création manuelle. Une colonne est **utilisable comme clé** si son type est entier ou texte. Résultat :

| Code | Condition (dans cet ordre) | Message |
|---|---|---|
| `MEME_TABLE` | même tableau | « Choisissez deux tableaux différents. » |
| `TYPE` | une clé n'est pas utilisable | « « *clé* » (*nom court*) est de type *type* : une clé doit contenir des entiers ou du texte. » |
| `TYPE` | types différents | « Types différents : « *clé A* » (*type*) et « *clé B* » (*type*). » |
| `AUCUNE_VALEUR` | aucune valeur commune | « Aucune valeur commune entre les deux clés. » |
| `NN` | clé répétée des deux côtés | « Les deux clés ont des valeurs répétées : l'une des deux doit être unique. » |
| `INVERSER` | clé unique seulement dans la secondaire | « La clé est unique dans *secondaire*, pas dans *principale* : inversez les tables. » |
| `OK` 1–1 / 1–N | clé unique dans la principale ; 1–1 si unique aussi dans la secondaire | — |

Messages courts : une phrase, sans jargon (pas de « plusieurs-à-plusieurs »), sans ligne de diagnostic supplémentaire sur le type ou l'unicité des clés.

Effectifs calculés (code `OK`) : lignes conservées (= lignes de la principale), associées (lignes de la principale dont la clé existe dans la secondaire), sans correspondance, valeurs distinctes de la secondaire absentes de la principale, nombre maximal de lignes secondaires par clé.

**Suggestions automatiques** (aucune N–N, jamais d'association implicite) :
- pour chaque paire de tableaux non encore associés et chaque paire de colonnes de même type entier ou texte dont **au moins une est unique** ;
- la principale est le côté unique ; si les deux le sont, le tableau le plus long, puis le premier nom court dans l'ordre alphabétique ;
- retenir si le code est `OK` et si au moins `SEUIL_SUGGESTION` des valeurs distinctes de la secondaire existent dans la principale ;
- exclure les propositions refusées ;
- toutes les propositions d'une même paire forment **une seule carte** ; s'il y en a plusieurs, l'utilisateur choisit la clé (aucune présélection) ;
- les cartes suivent l'ordre alphabétique des paires de noms courts ; dans une carte, les clés sont triées par principale puis par nom de clé.

**Confirmation** (suggérée ou manuelle) : enregistre en une fois :
- l'association `{id, principale, cle_principale, secondaire, cle_secondaire, relation, origine}` (`origine` = « suggérée » ou « manuelle ») ;
- si la principale n'a pas encore d'identifiant, son identifiant (= clé principale, origine `association:<id>`).
- Une seule association par paire de tableaux ; identifiants `A1`, `A2`…
- **Annuler** supprime l'association et l'identifiant qu'elle a créé, pas un identifiant déclaré manuellement.
- **Modifier** = formulaire manuel prérempli ; la validation remplace l'association (même `id`).
- **Refuser** mémorise toutes les clés de la carte ; elles réapparaissent seulement via « Réexaminer ».

### 3.2. Valeurs manquantes, sentinelles et corrections

Deux listes configurables (§ 7) définissent ce que l'application reconnaît ; rien d'autre n'est deviné.
- **Textes lus comme manquants** (`VALEURS_MANQUANTES_TEXTE`) : à la lecture, ils deviennent des cellules vides ; une colonne numérique qui en contient reste numérique.
- **Nombres sentinelles** (`VALEURS_SENTINELLES`) : de vrais nombres sans signification (« pas de mesure »). La comparaison est numérique (une valeur lue `v.0` est égale à l'entier `v`).

Corrections :
- **Proposition :**
  - pour chaque valeur de `VALEURS_SENTINELLES` et chaque tableau où elle apparaît **exactement** dans au moins une colonne numérique : **une seule proposition** `{tableau, valeur, colonnes concernées, nombre de cellules}` ;
  - une valeur déjà confirmée ou refusée pour ce tableau n'est pas reproposée ;
  - les nombres ordinaires ne sont jamais proposés.
- **Ordre des cartes :** ordre de `VALEURS_SENTINELLES`, puis ordre alphabétique des noms courts des tableaux.
- **Déclaration manuelle** (valeur absente de la liste, page Préparer, section « Valeurs invalides ») : tableau, colonne numérique, valeur ; le nombre de cellules concernées est affiché avant l'ajout ; ajout impossible si 0.
- **Effet :** dans les **Données corrigées**, chaque cellule égale à la valeur dans les colonnes concernées devient vide. Aucune ligne supprimée, données d'origine inchangées.
- Une correction est retirable. Les corrections s'appliquent **avant** toute association ou agrégation.

### 3.3. Identifiants

Un identifiant par tableau au plus : colonne unique entier ou texte, issue d'une association (origine `association:<id>`) ou définie dans la section « Identifiants d'essais » de la page Préparer (origine `manuelle`).
Usages : identifiant par défaut du Comparateur, valeurs remplacées par « Remplacer les identifiants » dans Questionner, colonnes exclues des mesures.

### 3.4. Profil de campagne (persistance)

Fichier `profils/<campagne>.json`, réécrit à chaque décision (écriture dans un fichier temporaire puis remplacement) ; jamais créé tant qu'aucune décision n'est prise. Un fichier illisible est renommé `<campagne>.corrompu.json` et un profil vide est utilisé.

```json
{"version": 1,
 "associations": [{"id": "A1", "principale": "<chemin>", "cle_principale": "<colonne>", "secondaire": "<chemin>", "cle_secondaire": "<colonne>", "relation": "1-1", "origine": "suggérée"}],
 "associations_refusees": ["<principale> | <clé> | <secondaire> | <clé>"],
 "corrections": [{"tableau": "<chemin>", "valeur": "<valeur>", "colonnes": ["<colonne>"], "origine": "proposée"}],
 "corrections_refusees": ["<chemin> | <valeur>"],
 "identifiants": {"<chemin>": {"colonne": "<colonne>", "origine": "association:A1"}},
 "journal": [{"date": "AAAA-MM-JJ HH:MM", "texte": "<décision>"}]}
```

`valeur` est enregistrée comme nombre (entier si la valeur est entière).
Au chargement, un élément qui cite un tableau ou une colonne disparus est **ignoré** (conservé dans le fichier).
Préparer affiche alors une seule information : « N décision(s) enregistrée(s) ne correspondent plus aux fichiers actuels et sont ignorées. »

### 3.5. Sources d'analyse

| Source | Contenu | Libellé |
|---|---|---|
| Tableau seul | ses lignes | `nom · N lignes` |
| Association 1–1 | jointure gauche sur la principale (une ligne par ligne principale) | `A + B · tableaux associés` |
| Association 1–N, vue résumée | une ligne par ligne principale ; colonnes numériques de la secondaire (hors clé et identifiant) résumées par la fonction choisie (Moyenne, Médiane, Minimum, Maximum ; défaut Moyenne) + colonne « Nombre de mesures [B] » (0 sans correspondance) | `A + B · une ligne par <clé> (mesures résumées)` |
| Association 1–N, vue détaillée | une ligne par ligne secondaire, complétée des colonnes de la principale | `A + B · une ligne par mesure (détail)` |

- **Ordre de la liste :** tableaux seuls (ordre alphabétique des noms courts), puis associations (ordre alphabétique « principale + secondaire ») ; pour une association 1–N, la vue résumée précède la vue détaillée.
- **Source par défaut :** la source associée ayant le plus grand nombre de lignes associées (§ 3.1) ; à égalité, l'ordre de la liste des sources (vue résumée avant vue détaillée) ; sans association, la première source de la liste. L'utilisateur reste libre d'en choisir une autre.
- Chaque source existe en **Données d'origine** et **Données corrigées** ; défaut d'Explorer : **Données corrigées** (identique à l'origine tant qu'aucune correction n'est confirmée).
- **Synthèse :** 1–1 et vue résumée « N lignes conservées · M associées · K sans correspondance » ; vue détaillée « N mesures · M rattachées à A · K sans correspondance ».
- **Libellés de colonnes :** tableau seul → nom de colonne ; source associée → `colonne [nom court]` pour **toutes** les colonnes. Le même libellé est utilisé dans les listes, axes, légendes, tableaux et exports. Les identifiants internes ne dépendent jamais des libellés.
- Ordre des colonnes : principale puis secondaire (vue détaillée : secondaire puis principale).

## 4. Analyses (module `analyses.py`)

Définitions communes pour la source affichée :
- **Mesures** : colonnes entier ou décimal, hors identifiants et clés d'association. **Mesures variables** : mesures ayant au moins deux valeurs distinctes.
- **Identifiants possibles** : colonnes uniques entier ou texte ; l'identifiant confirmé vient en premier.
- **Colonnes de regroupement** : colonnes à valeurs répétées (hors « Nombre de mesures »), d'au moins 2 valeurs distinctes ;
  texte avec au plus `REGROUPEMENT_TEXTE_MAX` valeurs distinctes, ou entier avec au plus `REGROUPEMENT_ENTIER_MAX`.
  Une clé répétée (vue détaillée) est donc utilisable comme série.
- **Colonnes de couleur** : colonnes de regroupement avec au plus `COULEUR_MAX` valeurs distinctes.

Calcul exact de chaque analyse :

- **Tableaux**
  - Filtre « Rechercher » : lignes dont au moins une cellule contient le texte (insensible à la casse, texte littéral).
  - Export CSV des lignes filtrées : UTF-8 avec BOM, séparateur `;`, décimale `,`, fins de ligne CRLF, libellés affichés en en-têtes.
- **Graphiques X/Y**
  - Paires où X et Y sont numériques ; compte des points tracés et des lignes ignorées.
  - Axes par défaut : candidates = mesures variables, décimales d'abord puis entières. Moins de deux candidates : les deux premières mesures.
  - Source associée, choix d'ergonomie générique : X = première candidate de la table secondaire et Y = première candidate de la table principale si les deux existent ; sinon les deux premières candidates.
  - « Courbe » relie les points par X croissant **dans chaque série** ; les lignes dont la colonne de série est vide forment une série nommée « (vide) ».
  - Au-delà de `GRAPHIQUE_MAX_POINTS` paires : échantillon régulier pour l'affichage, comptes calculés sur toutes les paires.
- **Distributions**
  - Variable présélectionnée : la première mesure variable qui n'est pas un identifiant possible ; à défaut, la première mesure.
  - Histogramme à `CLASSES_HISTOGRAMME` classes ; Effectif, Manquantes, Minimum, Médiane, Moyenne, Maximum, Écart-type (« — » si non calculable) ; nombre d'atypiques (Tukey).
- **Comparateur**
  - Identifiant : un identifiant possible (défaut : le premier). Sans identifiant possible : état vide.
  - Référence : défaut la première valeur. Essais comparés : défaut les `COMPARATEUR_ESSAIS` valeurs suivantes (en reprenant au début si besoin).
  - Mesures : mesures variables hors identifiant ; défaut les `COMPARATEUR_MESURES` premières.
  - Écart = valeur − référence ; écart relatif = écart / abs(référence) × 100, **cellule vide** si la référence vaut 0 ou manque.
- **Corrélations**
  - Pearson sur toutes les mesures variables, sans limite du nombre de variables ; coefficient non calculé (case vide) si moins de `PAIRES_MIN` paires renseignées.
  - Matrice affichée : par défaut les `CORRELATIONS_AFFICHEES` premières mesures, sélection libre.
  - Liste des `CORRELATIONS_TOP` coefficients les plus forts en valeur absolue (à égalité : ordre des colonnes), calculés sur l'ensemble des mesures, avec le nombre de paires utilisées.
- **Agrégations** : groupes = valeurs non vides de la colonne de regroupement, triées ; par groupe : Effectif (= nombre de valeurs renseignées de la mesure dans le groupe), Moyenne, Médiane, Minimum, Maximum, Écart-type.
- **Qualité**
  - Lignes, lignes en double (toutes colonnes égales à une ligne précédente), valeurs invalidées (version corrigée).
  - Par colonne : type, renseignées, vides, distinctes, minimum, maximum, atypiques (numériques seulement).
  - **Valeurs sentinelles** (fonction pure `analyses.sentinelles`) : pour chaque colonne numérique et chaque valeur de `VALEURS_SENTINELLES` (§ 3.2) présente dans la source affichée, `(colonne, valeur, cellules)`.
  - Simple signalement « à vérifier », jamais de correction ni de proposition automatique ; il disparaît en « Corrigées » une fois la valeur invalidée.

Écart-type : formule de l'échantillon (n − 1). Tous les calculs utilisent toutes les lignes de la source ; seul l'affichage peut être limité (§ 7).

## 5. Questionner

### 5.1. Composeur unique

`questionner.composer(etat, preparation)` est **la seule fonction** qui produit le texte transmis.
Elle renvoie `{texte, erreurs, octets, tableaux, colonnes, lignes, historique, question_transmise, aliases}` (`aliases` : copie à enregistrer après un envoi réussi). Le même texte sert à l'aperçu, à l'envoi direct, au message conservé et à l'export.

**Modèle exact** (sections absentes quand elles sont vides ; sections séparées par une ligne vide ; aucune autre ligne) :

````text
CONTEXTE
Campagne : <nom de la campagne | (nom masqué)>

QUESTION
<question, après masquage>

HISTORIQUE (<n> derniers messages, sans les données jointes précédemment)
Utilisateur : <question telle que transmise à l'époque>
Claude : <réponse>

DONNÉES JOINTES À CE MESSAGE
Profils calculés localement. Les tableaux sont indépendants : aucun rapprochement implicite.

### <nom court | Tableau A> — <N> lignes au total
Version : données corrigées (valeurs invalides confirmées remplacées par des cellules vides)
Résumé des colonnes :
- <colonne> (<type>) : <renseignées>/<N> renseignées, <distinctes> distinctes, min <x>, max <y>, moyenne <z>
Lignes <a> à <b> incluses (<k>) au format CSV :
```csv
<en-têtes>
<lignes>
```
````

- Ligne « Version » : « données corrigées (…) » si le tableau a au moins une correction confirmée, sinon « Version : données d'origine (aucune correction confirmée) ».
- Fin de ligne de résumé :
  - `, identifiant` pour l'identifiant ; `, valeurs uniques` pour une autre colonne unique entier ou texte ;
  - sinon les statistiques pour une colonne numérique (sauf clé d'association remplacée par des alias) ; rien pour un texte non unique ;
  - nombres : 6 chiffres significatifs, point décimal.
- Mode « Toutes les lignes » : en-tête `Toutes les lignes (<k>) au format CSV :`. Bloc CSV séparé par des virgules, valeurs brutes (entiers sans `.0`), cellule vide pour une valeur manquante (`""` quand une seule colonne est transmise, comportement de `DataFrame.to_csv`).
- Plusieurs tableaux : blocs séparés par une ligne vide.
- **Données transmises** : seulement les tableaux individuels (pas les sources associées), sur la version corrigée si elle existe.

### 5.2. Sélection des données

- Par défaut : **aucun tableau**, mode « Résumé uniquement ». Cocher un tableau sélectionne toutes ses colonnes.
- Modes : **Résumé uniquement** · **Résumé + plage de lignes** (première et dernière ligne incluses, numérotées à partir de 1, appliquées à chaque tableau ; défaut 1 à 20) · **Résumé + toutes les lignes**.
- Erreurs (liste `erreurs`, dans l'ordre de détection ; **jamais de troncature**) :

| Condition | Message |
|---|---|
| message vide | « Saisissez un message. » |
| plage non croissante ou début < 1 | « Plage invalide : indiquez une première ligne ≥ 1 et une dernière ligne ≥ première. » |
| plage > `PLAGE_MAX_LIGNES` | « Plage trop longue : 500 lignes au maximum par tableau. » |
| > `TOUTES_MAX_LIGNES` au total | « « Toutes les lignes » représente N lignes (maximum 2 000) : utilisez une plage, moins de tableaux ou le résumé. » |
| tableau sans colonne | « Sélectionnez au moins une colonne pour *nom court*. » |
| début au-delà de la fin | « *nom court* ne contient que N lignes. » (une fin au-delà est ramenée à la dernière ligne) |
| > `PROMPT_MAX_OCTETS` | « Message trop volumineux : N octets sur 200 000. Retirez des colonnes ou des lignes. » |

- **Suggestions de questions** (conversation vide) : trois boutons qui remplissent le brouillon et la sélection, **en mode résumé uniquement** (sélection précédente retirée), sans rien envoyer.

| Bouton | Question | Tableaux joints (résumé, toutes colonnes) |
|---|---|---|
| Pistes d'analyse | « Quelles analyses me recommandes-tu pour comparer les essais de cette campagne ? » | tous les tableaux de la campagne |
| Contrôle qualité | « Quels contrôles qualité appliquer au tableau *nom court* avant de l'analyser ? » | le premier tableau |
| Facteurs d'influence | « Quelles variables semblent influencer *mesure* et comment le vérifier ? » | les deux tableaux de la première association, sinon les deux premiers |

  « Premier » = dans l'ordre des chemins relatifs (ordre de lecture § 2.1), et non dans l'ordre des noms courts de la liste des sources.
  « Première association » = la plus ancienne des associations confirmées (ordre d'enregistrement dans le profil, § 3.4).
  *mesure* = première colonne numérique du premier tableau, hors identifiant et clés ; sans elle, le bouton « Facteurs d'influence » est absent.

### 5.3. Masquage

Trois options indépendantes : **Masquer les noms de fichiers et de campagne** (non coché), **Masquer les noms de colonnes** (non coché), **Remplacer les identifiants** (coché).

- Alias stables pour toute la conversation de la campagne, attribués à la première utilisation :
  - `Tableau A`, `Tableau B`… (au-delà de 26 : `Tableau 27`, `Tableau 28`…) ; `Colonne 1`, `Colonne 2`… ;
  - `ID-001`, `ID-002`… (même alias pour une même valeur, quel que soit le tableau) ;
  - « Effacer la conversation » remet les alias à zéro.
- Dans la **question**, les noms de tableaux (nom court, chemin, nom de fichier), de la campagne (avec `_` ou espaces) et des colonnes sont remplacés comme mots entiers, sans tenir compte de la casse ; la campagne devient « (nom masqué) ».
- « Remplacer les identifiants » : les valeurs de **l'identifiant confirmé et des clés d'association confirmées** de chaque tableau transmis sont remplacées par des alias, des deux côtés d'une association, clés répétées comprises. Les autres colonnes ne sont pas modifiées.
- **L'historique reprend `question_transmise`**, c'est-à-dire le texte déjà masqué au moment de l'envoi : un nom masqué ne réapparaît jamais en clair.

### 5.4. Conversation et envoi

- Une conversation par campagne dans `st.session_state` (non enregistrée sur disque ; l'export sert à la conserver).
- **Brouillon conservé** par campagne pendant la session, y compris lors d'un changement de page :
  - à la fin de chaque rendu de la page, les valeurs des widgets du composeur (message, tableaux, colonnes par tableau, mode, plage, options de masquage, historique) sont copiées dans le dictionnaire `q_sauv_<campagne>` ;
  - au rendu suivant, chaque clé de widget absente de `st.session_state` (Streamlit l'a effacée hors de la page) est restaurée depuis ce dictionnaire, sinon prend sa valeur par défaut ;
  - les tableaux ou colonnes qui n'existent plus sont retirés de la sélection.
- « Inclure l'historique » : coché par défaut, proposé dès qu'un message existe ; reprend les `HISTORIQUE_MAX_MESSAGES` derniers messages (questions transmises et réponses), **jamais les anciens blocs de données**.
- **Envoi direct** : un clic sur « Envoyer à Claude Code » compose et transmet immédiatement le texte. C'est l'unique autorisation, valable pour ce message. Aucun envoi à la saisie, au choix d'une suggestion ou au changement d'un réglage.
- **Message vide dans le composeur** : non bloquant à l'affichage (le champ ne transmet sa saisie qu'à la sortie du champ) ;
  contrôlé au clic sur « Envoyer à Claude Code », qui n'envoie rien et notifie « Saisissez un message. ».
  Toutes les autres erreurs du § 5.2 sont bloquantes (première affichée, envoi désactivé).
- **Aperçu** : fenêtre `st.dialog` avec le texte complet modifiable. Un envoi depuis l'aperçu transmet le texte modifié (repéré « Texte modifié dans l'aperçu ») ; fermer l'aperçu abandonne la modification.
- **Erreurs de l'aperçu** (toutes bloquantes, « Saisissez un message. » compris ; la première est affichée) :
  - texte non modifié : erreurs du composeur ;
  - texte modifié : erreurs du composeur sauf « Message trop volumineux… », recalculé sur le texte modifié (N octets du texte modifié) ;
  - texte modifié vide (espaces seuls) : « Saisissez un message. » ajouté à la fin de la liste ;
  - « Saisissez un message. » du message d'origine reste dans la liste même si le texte modifié n'est pas vide.
- Message conservé : question saisie, question transmise, texte exact transmis et sa taille en octets, nombres de tableaux, colonnes, lignes et messages d'historique, indicateur de modification, réponse.
- **Après un envoi réussi** : message, sélection, colonnes, mode et plage remis à zéro (options de masquage et d'historique conservées) ; alias de l'envoi enregistrés.
- **Après un échec** : rien n'est ajouté à la conversation ; brouillon et sélection conservés.
  Le message d'échec reste affiché sous le composeur jusqu'à l'envoi suivant ou l'effacement, en plus de l'éventuelle erreur bloquante (au plus deux messages d'erreur : la première erreur bloquante, puis l'échec d'envoi).
- **Effacer la conversation** : conversation, alias, demande en attente, message d'échec et brouillon remis à zéro.
- **Export Markdown** (`questionner.exporter_markdown(campagne, messages)`), gabarit exact (parties séparées par une ligne vide, fichier terminé par une fin de ligne) :

````text
# Conversation · <campagne>

## Échange <i>

**Question**

<question saisie>

<details>
<summary>Prompt transmis · <octets> octets[ · contient des lignes de données]</summary>

<clôture>text
<texte exact transmis>
<clôture>

</details>

**Réponse**

<réponse>
````

  `<clôture>` = suite de backticks plus longue d'un caractère que la plus longue suite présente dans le texte (au moins trois). La mention « · contient des lignes de données » est ajoutée si l'échange a transmis des lignes.

### 5.5. Appel de Claude Code

- Exécutable : `shutil.which("claude")`. Compatibilité vérifiée une fois par session (`claude --help`, délai `AIDE_TIMEOUT_S`) : l'aide doit mentionner `--safe-mode`, `--tools`, `--strict-mcp-config`, `--no-session-persistence` et `--system-prompt`.
  Sinon : diagnostic « Claude Code est indisponible (commande introuvable ou version trop ancienne). Votre message est conservé : l'aperçu permet de copier ou de télécharger le prompt. », envoi désactivé, aperçu, copie et téléchargement disponibles.
- Commande exacte, en liste d'arguments, `shell=False`, texte transmis par **stdin** (UTF-8), `capture_output=True`, `timeout=CLAUDE_TIMEOUT_S` :

```python
[exe, "-p", "--safe-mode", "--tools", "", "--strict-mcp-config", "--no-session-persistence",
 "--output-format", "text", "--system-prompt", config.CONSIGNES_CLAUDE]
```

- Répertoire de travail : dossier vide dédié `Path(tempfile.gettempdir()) / "explorateur-claude"` (créé si besoin), **jamais `app/`** : la CLI ne doit pas charger les consignes de développement du projet.
  `--safe-mode` désactive CLAUDE.md, skills, hooks et serveurs MCP sans toucher à la connexion. Ne jamais utiliser `--bare`, qui ignore la connexion par compte. Aucune reprise de session.
- `config.CONSIGNES_CLAUDE` (texte exact, une seule ligne : les retours à la ligne ci-dessous ne sont que de mise en page, phrases séparées par une espace) :
  « Tu es un assistant d'analyse de données scientifiques (aérodynamique numérique et expérimentale).
  Tu n'as accès à aucun fichier ni outil : tu ne connais que le texte de ce message.
  Réponds en français, de façon concise et structurée.
  Distingue les faits fournis, tes hypothèses et les analyses complémentaires à mener localement.
  Ne prétends jamais avoir vérifié des données absentes du message. »
- `envoyer(texte, executeur=subprocess.run, exe=None)` renvoie `{reponse, erreur}` ; l'exécuteur est injectable : **les tests n'appellent jamais la vraie CLI**.

| Résultat de l'appel | Effet |
|---|---|
| code 0 et sortie non vide (espaces de bord retirés) | réponse ajoutée |
| exécutable absent ou `OSError` | « Claude Code est indisponible (…) » (diagnostic ci-dessus) |
| délai dépassé | « Claude Code n'a pas répondu en `CLAUDE_TIMEOUT_S` s » (sans point final) |
| code non nul | « Claude Code a renvoyé une erreur : » + 200 premiers caractères de stderr (ex. connexion requise) |
| sortie vide | « Claude Code a renvoyé une réponse vide. » |

- La réponse est du texte affiché en Markdown ; rien de ce qu'elle contient n'est exécuté ni chargé.

**Limite assumée :** l'aperçu montre exactement le texte composé par l'application ; la CLI ajoute les consignes fixes ci-dessus et ses propres instructions système. On n'annonce jamais une anonymisation garantie.

## 6. Messages et états

- Un message = ce qui se passe, l'effet et l'action possible ; placé près de l'action concernée, une seule fois par écran.
- Pas de widget vide ou en erreur : une analyse impossible affiche un état vide explicite (textes dans interface.md).
- Dans `st.dataframe`, une valeur manquante reste une cellule vide native ; « — » est réservé aux `st.metric` et aux cellules de tableaux construits colonne par colonne.
- Aucun modèle n'intervient dans les diagnostics : tout est calculé par Python.

## 7. Valeurs normatives (`explorateur/config.py`)

Toutes les valeurs ci-dessous sont des constantes de `config.py`, utilisées par leur nom dans le code (jamais recopiées en dur) ; les textes qui citent une limite l'interpolent.

| Constante | Valeur | Usage |
|---|---|---|
| `FICHIER_MAX_MO` | 200 | au-delà : « Non pris en charge » |
| `SNIFF_OCTETS` | 64 × 1024 | échantillon analysé par `csv.Sniffer` |
| `SEPARATEUR_LIGNES` | 20 | lignes non vides du contrôle de cohérence du séparateur |
| `SEPARATEUR_COHERENCE` | 0,6 | part minimale de lignes ayant le nombre de champs le plus fréquent |
| `VTK_ENTETE_OCTETS` | 8 × 1024 | en-tête lu dans un `.vtp` / `.vtk` |
| `DECIMALE_SEUIL` | 0,9 | part minimale des valeurs renseignées d'une colonne texte au format « 1,25 » pour la convertir en nombres (§ 2.2, point 5) ; supérieur à 1 : conversion désactivée |
| `APERCU_LIGNES` | 20 | aperçu de la page Récupérer les données |
| `SEUIL_SUGGESTION` | 0,9 | couverture minimale d'une suggestion d'association |
| `VALEURS_MANQUANTES_TEXTE` | `""`, `NA`, `N/A`, `n/a`, `NaN`, `nan`, `null`, `NULL`, `None` | textes lus comme valeur manquante à la lecture des fichiers (§ 3.2) |
| `VALEURS_SENTINELLES` | -9999, -999, -99, 9999, 99999, 999999 | nombres « pas de mesure » : proposés dans Préparer (confirmation requise), signalés dans Qualité (§ 3.2) ; liste à compléter |
| `REGROUPEMENT_TEXTE_MAX` | 50 | valeurs distinctes au plus d'une colonne texte de regroupement |
| `REGROUPEMENT_ENTIER_MAX` | 20 | valeurs distinctes au plus d'une colonne entière de regroupement |
| `COULEUR_MAX` | 10 | valeurs distinctes au plus d'une colonne de couleur |
| `CLASSES_HISTOGRAMME` | 20 | classes de l'histogramme |
| `COMPARATEUR_ESSAIS` | 3 | essais comparés présélectionnés |
| `COMPARATEUR_MESURES` | 2 | mesures présélectionnées |
| `CORRELATIONS_AFFICHEES` | 12 | mesures présélectionnées dans la carte de chaleur |
| `CORRELATIONS_TOP` | 8 | paires listées |
| `PAIRES_MIN` | 3 | paires renseignées minimales pour un coefficient |
| `TABLEAU_MAX_LIGNES` | 50 000 | lignes affichées dans l'onglet Tableaux (légende si dépassé ; export complet) |
| `GRAPHIQUE_MAX_POINTS` | 5 000 | points affichés en X/Y (échantillon régulier annoncé) |
| `PROMPT_MAX_OCTETS` | 200 000 | taille maximale du texte transmis |
| `PLAGE_MAX_LIGNES` | 500 | lignes par tableau en mode plage |
| `TOUTES_MAX_LIGNES` | 2 000 | lignes au total en mode « toutes les lignes » |
| `HISTORIQUE_MAX_MESSAGES` | 10 | messages repris dans l'historique |
| `CLAUDE_TIMEOUT_S` | 180 | délai maximal d'un appel |
| `AIDE_TIMEOUT_S` | 30 | délai de la vérification `claude --help` |

## 8. Critères d'acceptation

Ils sont vérifiés par des tests sur de petits tableaux synthétiques **et** par la réception dans l'application (plan.md). Aucun test ne dépend des noms des jeux de données présents dans `donnees/`.

1. Une nouvelle campagne est découverte après Actualiser, sans modification du code ; une notice `.txt` est un Document, un `.vtp` est en Métadonnées seules, un fichier cassé n'empêche pas les autres.
2. Une paire de tableaux à clé unique des deux côtés donne une carte 1–1 avec les bons effectifs ; une clé répétée côté détail donne 1–N ; une clé répétée des deux côtés ne donne **aucune** carte et est bloquée en création manuelle ; une clé décimale est refusée avec le message `TYPE`.
3. Confirmer, annuler, refuser, réexaminer : l'état est persistant après relance de l'application ; une association 1–1 conserve exactement les lignes de la principale ; une 1–N ne duplique jamais la principale dans la vue résumée.
4. Valeurs invalides :
   - une valeur de `VALEURS_SENTINELLES` présente dans un tableau est proposée une fois par tableau ; un nombre ordinaire n'est jamais proposé ;
   - confirmée, elle vide les cellules concernées dans les données corrigées seulement ;
   - une valeur atypique n'est jamais proposée ; une valeur sentinelle est signalée sans être corrigée.
5. Les sept analyses produisent un résultat ou un état vide explicite pour toute source ; les libellés `colonne [nom court]` sont identiques partout pour une source associée ; la variable présélectionnée de Distributions n'est jamais un identifiant possible lorsqu'une autre mesure variable existe.
6. Le composeur produit un texte conforme au modèle § 5.1 ; le texte envoyé directement est identique à celui de l'aperçu non modifié ; une modification dans l'aperçu n'est envoyée que depuis l'aperçu ; le message conservé et l'export contiennent ce texte exact, lignes comprises.
7. Les alias sont stables d'un tour à l'autre et l'historique ne réintroduit aucun nom masqué ; les données jointes ne sont jamais réinjectées dans l'historique.
8. Les dépassements de plafonds bloquent l'envoi avec un message chiffré ; CLI absente, délai dépassé, erreur ou sortie vide n'ajoutent aucune réponse et conservent le brouillon.
9. Les fichiers de `donnees/` sont inchangés ; les décisions sont dans `profils/`.
