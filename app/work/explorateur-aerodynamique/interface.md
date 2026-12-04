# Contrat d'interface

**Document normatif** pour la composition des pages : ordre des blocs, composants Streamlit et leurs paramètres, textes exacts, clés de session.
Les règles de calcul, valeurs par défaut et messages métier sont dans [spec.md](spec.md) (renvois « SPEC § x »).

Notation :
- clés de session : `<c>` = nom de la campagne, `<s>` = identifiant de la source affichée, `<chemin>` = chemin relatif d'un tableau, `<paire>` = chemins relatifs des deux tableaux d'une proposition, triés par ordre alphabétique et joints par `" + "` (ex. `table_a.csv + table_b.csv`) ;
- lettres dans les textes entre « » :
  - `T` = nom court d'un tableau ; `P` ou `A` = nom court de la table principale ; `S` ou `B` = nom court de la table secondaire ;
  - `k` = nom de la colonne clé ; `colonne` = nom d'une colonne ; `R` = relation (« un-à-un » ou « un-à-plusieurs ») ;
  - `N`, `M`, `K`, `L`, `C`, `H`, `V` = nombres ou valeurs calculés (précisés à chaque texte) ;
- **chaque lettre isolée (et le mot `colonne`) est remplacée par sa valeur ; elle n'est jamais affichée telle quelle.** Exemple : le gabarit « Une ligne de B par ligne de A. » s'affiche « Une ligne de table_b par ligne de table_a. ».

Vocabulaire :
- **tableau** = fichier de données lu comme tableau (SPEC § 2) ;
- **petit tableau** = grille de `st.columns` (en-têtes en gras, une ligne par élément), pas un `st.dataframe` ;
- **table** = libellé d'interface d'un tableau dans une association (« Table principale », « table secondaire ») ;
- **rapprochement** = association proposée automatiquement (carte « Proposition de rapprochement »).

## 1. Conventions

| Sujet | Règle |
|---|---|
| Composants | Streamlit natifs uniquement ; thème de `.streamlit/config.toml` ; **aucun CSS, HTML injecté ou JavaScript**. |
| Barre d'outils | `.streamlit/config.toml` contient `[client] toolbarMode = "developer"` (barre d'outils et menu complets). |
| Titres | `st.title` / `st.subheader` toujours avec `anchor=False` ; aucun titre Markdown `#`. |
| Tableaux | `st.dataframe(..., hide_index=True)` partout ; jamais de Markdown ou d'icône dans une cellule. |
| Petits tableaux à boutons | une ligne d'en-têtes en gras (`st.markdown("**Titre**")` par colonne), puis une ligne `st.columns(largeurs, vertical_alignment="center")` par élément. |
| Composants en colonnes | quand une ligne est décrite avec `st.columns(…)`, chaque composant est créé **dans sa colonne** (`colonnes[i].composant(…)`) ; aucun composant de la ligne n'est placé hors des colonnes, y compris quand le widget est créé par une fonction d'aide : la fonction reçoit la colonne en paramètre (`colonne.selectbox(…)`), jamais `st.selectbox`. |
| Cartes | `st.container(border=True)` ; ligne de titre `st.columns([20, 1], vertical_alignment="center")` : titre en gras à gauche, bouton icône `:material/close:` à droite. |
| Formulaires sur une ligne | `st.columns(largeurs, vertical_alignment="bottom")`. |
| Boutons icône | libellé = l'icône Material (ex. `st.button(":material/close:", help=…)`), type secondaire, sans couleur. |
| Après une action | rester sur la page ; conserver campagne, source et onglet s'ils sont encore valides ; une seule notification. |
| Navigation | `st.switch_page(st.session_state["_pages"][nom])`, nom ∈ `donnees`, `preparer`, `explorer`, `questionner`. |
| Téléchargements | `st.download_button` ; ceux de Questionner avec `on_click="ignore"` (pas de relance). |
| Graphiques | `st.plotly_chart` (Plotly Express, palette qualitative par défaut, axes non forcés à zéro). |
| Sélections | une sélection devenue invalide (fichier retiré) revient au premier choix valide, sans exception. |
| Ton | titres courts, aucun texte d'aide pédagogique ni numéro de version. |

**Boutons d'action et notifications**
- Boutons d'action : callbacks `on_click=…, args=(…)`, jamais `if st.button(...)`.
- Exceptions (`if st.button`) : navigation (`st.switch_page`), « ↻ Actualiser », « Lire : … », « Aperçu de l'envoi », « Envoyer à Claude Code », « Fermer ».
- Notification : le callback d'une décision de Préparer écrit `st.session_state["_toast"]` ; `app.py` l'affiche une fois par `st.toast` puis l'efface.
- Si la décision lève une `ValueError`, le message de l'exception devient la notification (textes au § 4).

**Nombres**
- Séparateur de milliers = espace (`f"{n:,}".replace(",", " ")`) **uniquement** :
  - Explorer : légende de Tableaux (N lignes filtrées, plafond `TABLEAU_MAX_LIGNES`), légende de X/Y (points tracés, lignes ignorées, `GRAPHIQUE_MAX_POINTS`), avertissement des sentinelles (N cellule(s)) ;
  - Questionner : « · N octets » de la légende de l'aperçu, légende des limites (`TOUTES_MAX_LIGNES`, `PROMPT_MAX_OCTETS`), légende de taille (« N / 200 000 octets ») ;
  - limites interpolées dans les messages d'erreur du composeur et de l'aperçu (« maximum 2 000 », « sur 200 000 »).
- **Bruts** (sans séparateur), tout le reste, notamment :
  - indicateurs `st.metric`, cartes, aperçu et inventaire de Récupérer les données, effectifs de Préparer, libellés et synthèses des sources, légende des atypiques de Distributions ;
  - dans Questionner : titre d'expander « · N octets », « K lignes brutes », compteurs de tableaux, colonnes, lignes et messages, et le N des messages d'erreur (« représente N lignes », « N octets sur », « ne contient que N lignes ») ;
  - `PLAGE_MAX_LIGNES` (« 500 lignes au maximum »).
- Nombres décimaux des métriques : 6 chiffres significatifs (`format(v, ".6g")`), « — » si absent.

### Clés de session

| Clé | Rôle |
|---|---|
| `campagne` | clé du `st.selectbox("Campagne")` de la barre latérale |
| `_campagne_memorisee` | copie de la campagne choisie (Streamlit efface `campagne` lors d'un `st.switch_page`) |
| `_pages` | dictionnaire `{nom: st.Page}` utilisé par `st.switch_page` |
| `_toast` | notification en attente, affichée puis effacée par `app.py` |
| `_cli` | chemin de `claude` validé ou `None` (vérifié une fois par session) |
| `apercu_tableau_<c>` | tableau dont l'aperçu est affiché (Récupérer les données) |
| `formulaire_<c>` | formulaire d'association ouvert : `""` = création, `<id>` = modification, absent = fermé |
| `form_p_<c>`, `form_s_<c>`, `form_cp_<c>_<chemin>`, `form_cs_<c>_<chemin>` | sélecteurs du formulaire d'association |
| `cle_<c>_<paire>` | clé choisie dans une proposition à plusieurs clés |
| `decl_ouvert_<c>` | carte « Déclarer une valeur invalide » ouverte (`True`) |
| `ident_ouvert_<c>` | carte « Définir un identifiant d'essai » ouverte (`True`) |
| `source_<c>`, `version_<c>`, `resume_<c>_<s>` | source, type de données et résumé choisis dans Explorer |
| `onglet_<c>` | onglet actif d'Explorer (clé de `st.tabs`) |
| `conv_<c>`, `aliases_<c>` | conversation et alias de la campagne |
| `demande_<c>` | envoi en attente (mécanique en deux temps, § 6) |
| `erreur_<c>` | message d'échec du dernier envoi |
| `q_msg_<c>`, `q_tabs_<c>`, `q_cols_<c>_<chemin>`, `q_mode_<c>`, `q_debut_<c>`, `q_fin_<c>`, `q_noms_<c>`, `q_colonnes_<c>`, `q_ids_<c>`, `q_hist_<c>` | widgets du composeur (défauts : `""`, `[]`, toutes les colonnes, « Résumé uniquement », 1, 20, `False`, `False`, `True`, `True`) |
| `q_sauv_<c>` | copie du brouillon restaurée au rendu suivant (SPEC § 5.4) |
| `q_donnees_<c>` | clé de l'expander des données jointes (état conservé quand son libellé change) |
| `q_nonce_<c>` | compteur incrémenté à chaque ouverture de l'aperçu (clé du texte : `q_apercu_<c>_<nonce>`) |

Les autres widgets portent une `key` qui contient `<c>` (et `<s>` dans Explorer) pour que chaque campagne et chaque source gardent leurs réglages.

## 2. Structure générale (`app.py`)

Ordre d'exécution :
1. `st.set_page_config(page_title="Explorateur de données", layout="wide")`.
2. Quatre `st.Page(fonction, title=…, url_path=…)` rangées dans `st.session_state["_pages"]` ; titre de navigation = titre de la page :
   - « Récupérer les données », `url_path="donnees"`, `default=True` ;
   - « Préparer les données », `url_path="preparer"` ;
   - « Explorer les données », `url_path="explorer"` ;
   - « Questionner l'IA sur les données », `url_path="questionner"`.
3. `navigation = st.navigation(list(pages.values()), position="top")`.
4. Notification : `message = st.session_state.pop("_toast", None)` ; si présent, `st.toast(message)`.
5. Barre latérale (`with st.sidebar:`), dans cet ordre :
   1. `st.title("Explorateur de données", anchor=False)` ;
   2. sélection de la campagne, restaurée après un `st.switch_page` :
      ```python
      if "campagne" not in st.session_state and st.session_state.get("_campagne_memorisee") in campagnes:
          st.session_state["campagne"] = st.session_state["_campagne_memorisee"]
      if st.session_state.get("campagne") not in campagnes:
          st.session_state.pop("campagne", None)
      st.selectbox("Campagne", campagnes, key="campagne", format_func=lambda n: n.replace("_", " "), placeholder="Aucune campagne")
      st.session_state["_campagne_memorisee"] = st.session_state.get("campagne")
      ```
   3. `if st.button("↻ Actualiser"):` `st.cache_data.clear()` puis `st.rerun()` ;
   4. statut : si N > 0, `st.markdown("**N proposition(s) à examiner**")` puis `if st.button("Examiner"):` ouvre Préparer ; sinon `st.markdown("Prêt pour l'exploration")`. N = cartes d'association + propositions de valeurs invalides en attente.
6. `navigation.run()` ; chaque page reçoit la campagne courante (`st.session_state.get("campagne")`).

Sans campagne, chaque page affiche son titre puis `st.info("Aucune campagne trouvée. Ajoutez un dossier de résultats dans `donnees/` puis cliquez sur Actualiser.")`.

## 3. Page « Récupérer les données » (`vues/donnees.py`)

**Ordre des blocs**
1. `st.title("Récupérer les données", anchor=False)`.
2. `colonnes = st.columns(4)`, une `colonnes[i].metric(…)` par colonne, avec `help` : Documents · Données disponibles · Lignes · Erreurs de lecture.
3. Si des fichiers sont posés à la racine de `donnees/` : `st.caption` (texte ci-dessous).
4. `st.subheader("Données disponibles", anchor=False)` ; sans tableau exploitable : `st.info("Aucun tableau exploitable dans cette campagne.")`.
5. Cartes des tableaux exploitables (ordre alphabétique des chemins), par lignes de `p = min(N, 6)` : `colonnes = st.columns(p)` ; dans chaque colonne `colonnes[i].container(border=True)` :
   - `st.markdown("**T**")` (sans badge) ;
   - `st.caption("<chemin>  \nL lignes · C colonnes")` (deux espaces + `\n` : deux lignes sans interligne) ;
   - `st.button("Aperçu", icon=":material/visibility:", width="stretch", type="primary" si la carte est sélectionnée sinon "secondary", key=f"voir_<c>_<T>", on_click=…)` qui écrit `apercu_tableau_<c>`.
6. Si un tableau est sélectionné (aucun par défaut, aucun message sinon) :
   - `st.dataframe(df.head(APERCU_LIGNES), hide_index=True)` ;
   - `st.caption("T : N premières lignes sur L. Aperçu en lecture seule.")` (N = min(`APERCU_LIGNES`, L), L = lignes du tableau).
7. `st.divider()`.
8. `st.expander("Inventaire des fichiers")` (fermé), contenant :
   - `st.dataframe` des colonnes Fichier, Statut, Taille, Contenu (SPEC § 2.2), `hide_index=True` ;
   - pour chaque document texte : `if st.button("Lire : <chemin>", key=f"lire_<c>_<i>"):` ouvre la boîte de dialogue.
9. **Tout en bas de la page**, si N propositions > 0 (N = cartes d'association en attente + propositions de valeurs invalides en attente), un encadré `st.container(border=True)` contenant `texte, action = st.columns([4, 1], vertical_alignment="center")` :
   - `texte.markdown("**N proposition(s) à examiner** · association de tableaux ou valeur invalide.")` ;
   - `if action.button("Examiner les propositions", type="primary", width="stretch"):` ouvre Préparer (le bouton est dans l'encadré, tout à droite).
10. Boîte de dialogue : `@st.dialog("Document", width="large")` contenant `st.caption(<chemin>)` puis `st.code(texte, language=None, wrap_lines=True)`. Aucun expander imbriqué.

**Textes exacts**

| Élément | Texte |
|---|---|
| help Documents | « Notices, images et PDF : consultables, jamais source d'analyse. » |
| help Données disponibles | « Fichiers .csv ou .txt lus comme tableau (au moins 2 colonnes et 1 ligne). » |
| help Lignes | « Somme des lignes des tableaux exploitables. » |
| help Erreurs de lecture | « Fichiers vides ou illisibles. Les autres fichiers restent utilisables. » |
| légende fichiers racine | « Les fichiers posés directement dans `donnees/` sont ignorés : seuls les sous-dossiers sont des campagnes. » |
| Taille (inventaire) | « N o » ; « x,y Ko » ; « x,y Mo » (une décimale, virgule) |

## 4. Page « Préparer les données » (`vues/preparer.py`)

**Ordre des blocs**
1. `st.title("Préparer les données", anchor=False)`.
2. Si des décisions sont ignorées : `st.info` (SPEC § 3.4).
3. **Associations de tables** (seulement avec au moins deux tableaux exploitables) :
   1. `st.subheader("Associations de tables", anchor=False, help=…)`.
   2. Associations confirmées (si elles existent), petit tableau `[3, 2, 3, 2, 2, 1, 1]` :
      - en-têtes : une ligne `colonnes = st.columns([3, 2, 3, 2, 2, 1, 1])`, `colonnes[i].markdown("**Titre**")` : Table principale · Colonne clé · Table secondaire · Colonne clé · Relation · (vide) · (vide) ;
      - une ligne par association : `colonnes = st.columns([3, 2, 3, 2, 2, 1, 1], vertical_alignment="center")`, cellules `colonnes[0].write(P)` à `colonnes[3].write(<clé secondaire>)` ;
      - Relation = `colonnes[4].markdown(":blue-badge[un-à-un]", help=…)` ou `:blue-badge[un-à-plusieurs]`, avec `help` d'origine ;
      - `colonnes[5].button(":material/edit:")` (ouvre le formulaire prérempli) et `colonnes[6].button(":material/close:")` (annule l'association).
   3. Une carte par proposition (SPEC § 3.1), dans l'ordre :
      1. s'il y a plusieurs clés : `st.segmented_control("Clé de rapprochement", libellés, default=None)` (libellé = nom de la clé si les deux clés ont le même nom, sinon `f"{clé principale} ↔ {clé secondaire}"`) ;
      2. ligne de titre `titre, refuser = st.columns([20, 1], vertical_alignment="center")` :
         - `titre.markdown("**Proposition de rapprochement** · table P + table S (relation R)")`, R = « un-à-un » ou « un-à-plusieurs » ;
         - la parenthèse, **mot « relation » compris**, n'apparaît qu'une fois la clé connue ;
         - exemples exacts : « Proposition de rapprochement · table table_a + table table_b (relation un-à-plusieurs) » ; « Proposition de rapprochement · table table_a + table table_c (relation un-à-un) » ;
         - `refuser.button(":material/close:")` (refuser) à droite ;
      3. petit tableau `[3, 2, 3, 2, 2]` : mêmes en-têtes et mêmes cellules (`colonnes[0]` à `colonnes[4]`) que les associations confirmées, sans les deux boutons ;
         - Relation = `colonnes[4].markdown(":blue-badge[un-à-plusieurs]", help="Proposition détectée automatiquement.")` (ou `un-à-un`) ;
         - « — » dans chaque cellule tant qu'aucune clé n'est choisie, avec `st.caption("Choisissez la clé de rapprochement pour afficher le détail.")` sous le tableau ;
      4. `st.expander("Détails du rapprochement")` (fermé) :
         - phrase de relation (`st.markdown`, textes ci-dessous) ;
         - `m1, m2, m3 = st.columns(3)` : `m1.metric("Lignes conservées")`, `m2.metric("Associées")`, `m3.metric("Sans correspondance")` ;
         - `st.write` des clés, `st.write` des valeurs absentes ;
         - sans clé choisie : `st.caption("Aucune clé choisie.")` ;
      5. `st.button("Associer ces tableaux", type="primary", disabled=<aucune clé choisie>)`.
   4. Sans proposition ni association : `st.caption("Aucune association évidente n'a été détectée. Vous pouvez en créer une.")`.
   5. Formulaire ouvert → carte du formulaire ; sinon `st.button("＋ Créer une association")`.
   6. Carte du formulaire, dans l'ordre :
      1. ligne de titre `titre, fermer = st.columns([20, 1], vertical_alignment="center")` : `titre.markdown("**Créer une association**")` (ou « **Modifier l'association** ») et `fermer.button(":material/close:", help="Annuler")` (ferme la carte) ;
      2. `st.container()` réservé aux erreurs, rempli après le calcul :
         - `st.error("Ces tableaux sont déjà associés.")` si la paire est déjà associée (autre association) ;
         - sinon `st.error(<message SPEC § 3.1>)` et, pour `INVERSER`, `st.button("Inverser les tables")` ;
      3. une ligne `c1, c2, c3, c4 = st.columns([3, 2, 3, 2], vertical_alignment="bottom")` :
         - `c1.selectbox("Table principale")`, `c2.selectbox("Colonne clé")`, `c3.selectbox("Table secondaire")`, `c4.selectbox("Colonne clé")` ;
         - tableaux triés par nom court (affiché), défaut le premier et le deuxième ; toutes les colonnes proposées ;
      4. si l'association est possible : `st.success("Relation R · N lignes conservées · M associées · K sans correspondance")`, suivi de « · V valeur(s) de S absente(s) de P » seulement si V > 0 (V = valeurs distinctes de la clé secondaire absentes de la principale) ;
      5. `st.button("Créer l'association", type="primary")` (ou « Enregistrer la modification »), désactivé en cas d'erreur ; la validation ferme la carte.
4. **Valeurs invalides** (toujours affichée) :
   1. `st.subheader("Valeurs invalides", anchor=False, help=…)`.
   2. Corrections actives, petit tableau `[3, 4, 2, 2, 2, 1]` :
      - en-têtes `colonnes[i].markdown("**Titre**")`, puis une ligne `colonnes = st.columns(…, vertical_alignment="center")` par correction ;
      - cellules : Tableau · Colonnes (séparées par « , ») · Valeur · Cellules (`colonnes[0]` à `colonnes[3]`) ;
      - Origine : `colonnes[4].markdown(":blue-badge[proposée]")` ou `:blue-badge[manuelle]`, avec `help` ;
      - `colonnes[5].button(":material/close:")` (retirer).
   3. Une carte par proposition (valeur de la liste des sentinelles présente dans un tableau, SPEC § 3.2) :
      1. ligne de titre `titre, ignorer = st.columns([20, 1], vertical_alignment="center")` : `titre.markdown("**Proposition de valeur invalide** · table T (valeur V)")` et `ignorer.button(":material/close:")` (ignorer) ;
      2. petit tableau `[3, 4, 2, 2]` (même construction, `colonnes[0]` à `colonnes[3]`) : Tableau · Colonnes · Valeur · Cellules concernées ;
      3. `st.button("Appliquer aux données corrigées", type="primary")`.
   4. Sans proposition ni correction : `st.caption("Aucune valeur invalide déclarée.")`.
   5. Carte ouverte (`decl_ouvert_<c>`) → carte de déclaration ; sinon `st.button("＋ Déclarer une valeur invalide")`.
   6. Carte de déclaration :
      1. ligne de titre `titre, fermer = st.columns([20, 1], vertical_alignment="center")` : `titre.markdown("**Déclarer une valeur invalide**")` et `fermer.button(":material/close:", help="Annuler")` ;
      2. sans tableau à colonne numérique : `st.caption("Aucune colonne numérique disponible.")` et fin de la carte ;
      3. une ligne `c1, c2, c3 = st.columns([3, 3, 2], vertical_alignment="bottom")` : `c1.selectbox("Tableau")` (tableaux ayant une colonne numérique), `c2.selectbox("Colonne numérique")`, `c3.number_input("Valeur", value=0.0, format="%g")` ;
      4. `st.success("N cellule(s) concernée(s) dans T (colonne).")`, ou `st.caption("Aucune cellule concernée par cette valeur.")` ;
      5. `st.button("Ajouter la règle", type="primary", disabled=<0 cellule>)` ; l'ajout ferme la carte.
   7. Si une proposition ou une correction existe : `if st.button("Vérifier la qualité"):` (bouton seul, sans icône ni info-bulle) écrit `st.session_state["onglet_<c>"] = "Qualité"` puis ouvre Explorer.
5. **Identifiants d'essais** :
   1. `st.subheader("Identifiants d'essais", anchor=False, help=…)`.
   2. Identifiants définis, petit tableau `[4, 4, 2]` (même construction) :
      - cellules : Tableau · Identifiant (`colonnes[0]`, `colonnes[1]`) ;
      - Origine : `colonnes[2].markdown(":blue-badge[association]")` ou `:blue-badge[déclaré]`, avec `help` ; aucun bouton de retrait ;
      - sans identifiant : `st.caption("Aucun identifiant d'essai défini.")`.
   3. Carte ouverte (`ident_ouvert_<c>`) → carte ; sinon `st.button("＋ Ajouter un identifiant d'essai")`.
   4. Carte :
      1. ligne de titre `titre, fermer = st.columns([20, 1], vertical_alignment="center")` : `titre.markdown("**Définir un identifiant d'essai**")` et `fermer.button(":material/close:", help="Annuler")` ;
      2. sans candidat : `st.caption("Aucune colonne à valeurs uniques disponible.")` et fin de la carte ;
      3. une ligne `c1, c2 = st.columns([4, 4], vertical_alignment="bottom")` : `c1.selectbox("Tableau")`, `c2.selectbox("Colonne à valeurs uniques")` ;
      4. `st.button("Définir", type="primary")` (ferme la carte).
6. **Propositions écartées** (seulement s'il y en a) : `st.subheader("Propositions écartées", anchor=False)` ; petit tableau `[2, 7, 1]` (même construction) :
   - `colonnes[0].write` du type (« Association » ou « Valeur invalide ») ;
   - `colonnes[1].write` de la proposition (« P + S » ou « V dans T ») ;
   - `colonnes[2].button(":material/undo:")` (réexaminer).
7. `st.divider()` puis `st.expander("Historique des décisions")` (fermé) : une ligne `st.write("<date> — <texte>")` par décision, la plus récente en premier ; vide : `st.caption("Aucune décision enregistrée.")`.
8. `if st.button("Explorer les données", type="primary"):` ouvre Explorer.

**Textes exacts**

| Élément | Texte |
|---|---|
| help « Associations de tables » | « Une association rapproche deux tableaux par une colonne commune. Aucune ligne de la table principale n'est supprimée ni dupliquée. » |
| help badge relation confirmée | « Origine : proposition acceptée. » ou « Origine : créée manuellement. » |
| help modifier / annuler | « Modifier cette association » / « Annuler ce rapprochement (les tableaux ne sont plus associés) » |
| help croix d'une proposition | « Ne pas associer ces tableaux » |
| help badge d'une proposition | « Proposition détectée automatiquement. » |
| phrase des détails | « Table principale **P** (clé k) · table secondaire **S** (clé k). » suivi de « Une ligne de S par ligne de P. » (un-à-un) ou « Jusqu'à M lignes de S par k : mesures répétées, aucune ligne de P n'est dupliquée. » (un-à-plusieurs) — voir sous le tableau |
| help Lignes conservées | « Lignes de la table principale : aucune n'est supprimée ni dupliquée. » |
| help Associées | « Lignes de la table principale dont la clé existe dans la table secondaire. » |
| help Sans correspondance | « Lignes de la table principale sans ligne correspondante : leurs colonnes associées restent vides. » |
| clés / valeurs absentes | « Clés : P.k ↔ S.k » / « Valeurs de S absentes de P : N » (N = valeurs distinctes de la clé secondaire absentes de la principale) |
| help « Valeurs invalides » | « Une valeur invalide (par exemple un code « pas de mesure ») est remplacée par une cellule vide dans les données corrigées uniquement. Les données d'origine ne sont jamais modifiées. » |
| help badge correction | « Appliquée aux données corrigées uniquement. » |
| help croix correction / proposition | « Retirer cette correction » / « Ignorer cette proposition » |
| help « Identifiants d'essais » | « L'identifiant d'un tableau est une colonne à valeurs uniques (un essai par ligne). Il sert au Comparateur et au masquage des identifiants dans Questionner. » |
| help badge identifiant | « Issu d'une association confirmée. » ou « Défini à la main. » |
| help réexaminer | « Réexaminer cette proposition » |
| notifications | « Tableaux associés. » · « Association enregistrée. » · « Rapprochement annulé. » · « Proposition écartée. » · « Correction appliquée. » · « Proposition ignorée. » · « Règle ajoutée. » · « Correction retirée. » · « Identifiant défini. » |
| notification de « Réexaminer » | « Proposition à nouveau proposée. » (association comme valeur invalide) |
| notifications d'erreur (`ValueError`) | association refusée : message `evaluer_association` (SPEC § 3.1) ou « Ces tableaux sont déjà associés : utilisez « Modifier ». » |
| | déclaration : « Choisissez une colonne numérique. » ou « Aucune cellule concernée : la règle n'est pas ajoutée. » |
| | identifiant : « Un identifiant est une colonne entière ou texte à valeurs uniques. » |
| journal (`<date>` = `AAAA-MM-JJ HH:MM`) | « Association confirmée : P + S (clé k) » ou « Association modifiée : P + S (clé k) » (k = clé principale) |
| | « Association annulée : P + S » · « Proposition d'association écartée : P + S » · « Proposition d'association réexaminée » |
| | « Valeur invalide V confirmée dans T » · « Valeur invalide V ignorée dans T » · « Valeur invalide V déclarée dans T (colonne) » |
| | « Correction retirée : V dans T » · « Valeur invalide réexaminée » · « Identifiant défini : colonne pour T » |

Phrase des détails : dans la première phrase, chaque k est la clé de sa table ; dans « Jusqu'à M lignes de S par k », k = clé principale et M = nombre maximal de lignes de S pour une même valeur de clé.
Exemples exacts (table principale `table_a`, table secondaire `table_b`, clé `cle` des deux côtés) :
- un-à-un : « Table principale **table_a** (clé cle) · table secondaire **table_b** (clé cle). Une ligne de table_b par ligne de table_a. » ;
- un-à-plusieurs : « Table principale **table_a** (clé cle) · table secondaire **table_b** (clé cle). Jusqu'à 24 lignes de table_b par cle : mesures répétées, aucune ligne de table_a n'est dupliquée. ».

## 5. Page « Explorer les données » (`vues/explorer.py`)

**Ordre des blocs**
1. `st.title("Explorer les données", anchor=False)` ; sans tableau : `st.info("Aucun tableau exploitable dans cette campagne.")`.
2. Une ligne `colonnes = st.columns([4, 2, 2, 1, 1, 1], vertical_alignment="bottom")`, **chaque composant étant créé dans sa colonne** (aucun composant de cette ligne en dehors des colonnes) :
   1. `colonnes[0].selectbox("Quelles données analyser ?", sources, index=<source par défaut, SPEC § 3.5>, format_func=<libellé>, key="source_<c>")` ;
   2. `colonnes[1].segmented_control("Type de données", ["Données d'origine", "Données corrigées"], default="Données corrigées", format_func=→ « Origine » / « Corrigées », help=…, key="version_<c>")` (désélection → Données d'origine) ;
   3. vue résumée seulement : `colonnes[2].selectbox("Comment résumer les mesures répétées ?", ["Moyenne", "Médiane", "Minimum", "Maximum"])` ; sinon colonne vide ;
   4. à 6. `colonnes[3].metric("Lignes")`, `colonnes[4].metric("Variables")`, `colonnes[5].metric("Cellules vides")` (version affichée), avec `help`.
3. Source associée seulement : `st.caption(<synthèse SPEC § 3.5>)`.
4. Type « Corrigées » et aucune correction confirmée sur les tableaux de la source (toute source) : `st.caption("Aucune correction confirmée : version identique aux données d'origine.")`.
5. `st.tabs(["Tableaux", "Graphiques X/Y", "Distributions", "Comparateur", "Corrélations", "Agrégations", "Qualité"], key="onglet_<c>", on_change="rerun", default=<valeur mémorisée si elle est un nom d'onglet, sinon None>)`.

**Onglets** : composants empilés verticalement dans l'ordre, sauf `st.columns` indiqué ; aucun `vertical_alignment` hors indication.

- **Tableaux**
  1. `champ, export = st.columns([30, 1], vertical_alignment="bottom")` ;
  2. à gauche `champ.text_input("Rechercher", placeholder="Rechercher", icon=":material/search:", label_visibility="collapsed")` ;
  3. à droite `export.download_button("", <CSV>, icon=":material/download:", width="content", help=…, file_name="export.csv", mime="text/csv")` ;
  4. `st.dataframe(lignes_filtrees.head(TABLEAU_MAX_LIGNES), hide_index=True)` ;
  5. `st.caption` de comptage.
- **Graphiques X/Y**
  1. `g, c, d, e = st.columns(4)`, chaque widget dans sa colonne :
     - `g.selectbox("Axe horizontal (X)")`, `c.selectbox("Axe vertical (Y)")` (défauts SPEC § 4) ;
     - `d.selectbox("Couleur / séries", ["Aucune"] + colonnes de couleur, disabled=<aucune colonne de couleur>)` ;
     - `e.segmented_control("Tracé", ["Points", "Courbe"], default="Points")` (désélection → « Points ») ;
  2. graphique : « Points » = `px.scatter`, « Courbe » = `px.line(..., markers=True)` ; `color` = série si choisie ; `update_layout(xaxis_title=X, yaxis_title=Y, legend_title_text=<série ou "">)` ;
  3. `st.caption` de comptage (même sans point).
  - Moins de deux mesures : `st.info` (état vide) à la place de tout l'onglet ; aucun point : `st.info` à la place du graphique.
- **Distributions**
  1. `st.selectbox("Variable", mesures, index=<variable présélectionnée SPEC § 4>)` ;
  2. histogramme `px.bar(classes, x="centre", y="effectif", labels={"centre": variable, "effectif": "Effectif"})` puis `figure.update_traces(width=<largeur moyenne d'une classe>)` (barres jointives ; absent si aucune valeur) ;
  3. `colonnes = st.columns(7)` : `colonnes[0].metric("Effectif")` à `colonnes[6].metric("Écart-type")` dans l'ordre Effectif, Manquantes, Minimum, Médiane, Moyenne, Maximum, Écart-type (`help` sur Écart-type seulement) ;
  4. `st.caption` des atypiques.
- **Comparateur**
  1. `colonnes = st.columns([2, 2, 3, 3])`, les quatre choix sur une seule ligne, chacun dans sa colonne :
     - `colonnes[0].selectbox("Identifiant")`, `colonnes[1].selectbox("Essai de référence")` (valeurs de l'identifiant) ;
     - `colonnes[2].multiselect("Essais comparés")` (autres valeurs), `colonnes[3].multiselect("Mesures")` (défauts SPEC § 4) ;
  2. `st.dataframe` Essai, Mesure, Valeur, Référence, Écart, Écart relatif (%) ;
  3. `px.bar(x="Essai", y="Écart relatif (%)", title="Écart relatif · <première mesure>")` (essais en texte) ;
  4. `st.caption` de la formule.
- **Corrélations**
  1. `st.multiselect("Mesures à afficher", mesures variables, default=<CORRELATIONS_AFFICHEES premières>)` ;
  2. au moins deux mesures sélectionnées : `px.imshow(matrice, zmin=-1, zmax=1, color_continuous_scale="RdBu_r", text_auto=".2f", aspect="auto")` ; sinon `st.info("Sélectionnez au moins deux mesures à afficher.")` ;
  3. `st.subheader("Paires les plus corrélées", anchor=False, help=…)` ;
  4. `st.dataframe` Variables (`f"{colonne 1} ↔ {colonne 2}"`), Coefficient, Paires utilisées (SPEC § 4, indépendant de la sélection).
- **Agrégations**
  1. `st.selectbox("Regrouper par")` ;
  2. `st.selectbox("Mesure")` ;
  3. `st.dataframe` Groupe, Effectif, Moyenne, Médiane, Minimum, Maximum, Écart-type ;
  4. `px.bar(x="Groupe", y="Moyenne", labels={"Moyenne": "Moyenne · <mesure>"})` (groupes en texte).
- **Qualité**
  1. `a, b, c = st.columns(3)` : `a.metric("Lignes")` (sans `help`), `b.metric("Lignes en double")`, `c.metric("Valeurs invalidées")` ;
  2. si des valeurs sentinelles sont présentes (SPEC § 4) :
     - `st.warning` (texte ci-dessous) ;
     - puis `st.container(horizontal=True, vertical_alignment="center")` contenant `st.markdown("Si elles sont invalides, déclarez-les comme")` et `if st.button("valeurs invalides", type="tertiary", help=…):` ;
     - le clic écrit `decl_ouvert_<c> = True` puis ouvre Préparer ;
  3. `st.caption` des corrections confirmées de la source, ou « Aucune règle de nettoyage confirmée. » ;
  4. `st.dataframe` Colonne, Type, Renseignées, Vides, Distinctes, Minimum, Maximum, Atypiques ;
  5. `st.caption("Valeurs atypiques selon la règle de Tukey : information seulement, aucune exclusion.")`.

**Textes exacts**

| Élément | Texte |
|---|---|
| help « Type de données » | texte ci-dessous le tableau |
| help Lignes / Variables / Cellules vides | « Nombre de lignes de la source affichée. » / « Nombre de colonnes de la source affichée. » / « Cellules sans valeur dans la version affichée. » |
| help export CSV | « Télécharger le CSV (toutes les lignes filtrées) » |
| légende Tableaux | « N ligne(s) filtrée(s) · export : toutes les lignes filtrées, version données corrigées » (ou « données d'origine ») + « · affichage limité aux 50 000 premières lignes » si dépassé |
| légende X/Y | « N points tracés · M ligne(s) ignorée(s) (valeur manquante sur X ou Y) » + « · affichage échantillonné : 5 000 points sur N, statistiques calculées sur toutes les lignes » si échantillonné |
| help Écart-type | « Écart-type de l'échantillon (n − 1). » |
| légende Distributions | « N valeur(s) atypique(s) selon la règle de Tukey : information seulement, aucune exclusion. » |
| légende Comparateur | « Écart = valeur − référence · écart relatif = écart / \|référence\| × 100 ; cellule vide si la référence vaut 0 ou manque. » (voir la remarque sous le tableau) |
| help « Paires les plus corrélées » | « Corrélation de Pearson, calculée sur les paires de valeurs renseignées. Une corrélation ne prouve pas une causalité. » |
| help Lignes en double | « Lignes dont toutes les colonnes sont égales à celles d'une ligne précédente. » |
| help Valeurs invalidées | « Cellules vidées par les corrections confirmées (version corrigée). » |
| avertissement sentinelles | « Valeurs à vérifier (souvent utilisées pour « pas de mesure ») : V dans colonne (N cellule(s)) ; V dans colonne (N cellule(s)). » (V au format `:g`, N avec séparateur de milliers ; voir la remarque sous le tableau) |
| help « valeurs invalides » | « Ouvre Préparer › Valeurs invalides, formulaire de déclaration ouvert. » |
| corrections confirmées | « Corrections confirmées : valeur V dans T (colonnes) ; valeur V dans T (colonnes) » (sans point final ; colonnes séparées par « , ») |

Remarques sur ces textes :
- légende du Comparateur : le texte affiché contient des barres verticales simples `|référence|` ; les `\|` du tableau ci-dessus ne sont qu'un échappement Markdown ;
- avertissement sentinelles et corrections confirmées : un élément par couple (colonne, valeur) ou par correction, éléments séparés par « ␣;␣ » (espace, point-virgule, espace, `" ; ".join(…)`) ;
- l'avertissement se termine par un point collé au dernier élément, p. ex. « … : -999 dans pression (12 cellule(s)) ; -999 dans debit (1 250 cellule(s)). ».

help « Type de données » (un seul paragraphe ; les retours à la ligne ci-dessous ne sont que de mise en page : phrases séparées par une espace) :
« Données d'origine : les fichiers lus tels quels.
Données corrigées : les mêmes données, où les valeurs invalides confirmées dans Préparer sont remplacées par des cellules vides et donc ignorées des calculs.
Aucune ligne n'est supprimée ni aucun fichier modifié.
Sans correction confirmée, les deux versions sont identiques. »

**États vides** (`st.info`, à la place du contenu de l'onglet)

| Situation | Texte |
|---|---|
| Moins de deux mesures (X/Y) | « Au moins deux variables numériques sont nécessaires. Choisissez une autre source ou associez des tableaux dans Préparer. » |
| Aucune paire X/Y | « Aucun point exploitable pour les axes choisis. » |
| Aucune mesure (Distributions, Agrégations) | « Aucune variable numérique dans cette source. » |
| Comparateur sans identifiant, vue détaillée | « Aucun identifiant unique dans cette source. La vue détaillée contient plusieurs lignes par essai : utilisez la vue « une ligne par… (mesures résumées) » ou l'onglet Agrégations. » |
| Comparateur sans identifiant, autre source | « Aucun identifiant unique dans cette source. Déclarez une colonne identifiant dans Préparer › Identifiants d'essais. » |
| Comparateur sans essai ou sans mesure choisis | « Ajoutez au moins un essai et une mesure. » |
| Corrélations impossibles | « Au moins deux mesures numériques variables sont nécessaires. » |
| Agrégations impossibles | « Aucune colonne de regroupement. Un regroupement nécessite une colonne texte (50 valeurs au plus) ou entière (20 valeurs au plus), par exemple une configuration ou un capteur. » (limites interpolées depuis `config`) |

## 6. Page « Questionner l'IA sur les données » (`vues/questionner.py`)

**Préalable du rendu :** vérifier la CLI une fois (`_cli`), restaurer le brouillon (SPEC § 5.4), composer le texte (`composer`). Erreurs bloquantes du composeur : SPEC § 5.4.

**Ordre des blocs**
1. Ligne de titre `titre, effacer, export = st.columns([24, 1, 1], vertical_alignment="bottom")` :
   1. `titre.title("Questionner l'IA sur les données", anchor=False)` ;
   2. s'il existe des messages : `effacer.popover("", icon=":material/delete:", help="Effacer la conversation", width="content")` contenant `st.button("Confirmer l'effacement", on_click=…)` ;
   3. `export.download_button("", <export Markdown>, file_name="conversation_<c>.md", mime="text/markdown", icon=":material/download:", help="Exporter la conversation (Markdown)", disabled=<aucun message>, on_click="ignore", width="content")`.
2. Si un message contenait des lignes : `st.caption("L'export Markdown contient les prompts complets, y compris les lignes de données transmises.")`.
3. `st.container(height=520, border=True, autoscroll=True)` contenant :
   - conversation vide et aucune demande, dans `st.chat_message("assistant")` :
     - `st.subheader("Posez-moi vos questions", anchor=False)`, `st.caption(…)` ;
     - puis `colonnes = st.columns(n)` avec un `colonnes[i].button(…, on_click=…)` par suggestion (« Pistes d'analyse », « Contrôle qualité », « Facteurs d'influence », SPEC § 5.2) ;
   - chaque message conservé :
     1. `st.chat_message("user", avatar=AVATAR_UTILISATEUR)` : `st.markdown(question)`, `st.caption(<parties jointes par « · »>)` si non vide ;
        puis `st.expander("Données et prompt transmis · N octets")` (ou « Prompt transmis · N octets » sans tableau) contenant `st.code(texte, language=None, wrap_lines=True)` ;
     2. `st.chat_message("assistant")` : `st.markdown(réponse)` avec les titres `#` à `####` ramenés à `#####` hors blocs de code (affichage seulement) ;
        puis `st.popover("⧉ Copier")` contenant `st.code(réponse, language=None, wrap_lines=True)` ;
   - demande en attente : exécutée ici (mécanique ci-dessous).
4. Composeur dans `st.chat_message("user", avatar=AVATAR_UTILISATEUR)` :
   1. `st.text_area("Votre message", placeholder="Posez une question ou poursuivez l'échange…", key="q_msg_<c>")` ;
   2. s'il existe des messages : `st.checkbox("Inclure l'historique (N derniers messages)")`, N = min(nombre d'entrées de l'historique, `HISTORIQUE_MAX_MESSAGES`), chaque question transmise et chaque réponse comptant pour une entrée ;
   3. `st.expander("＋ Ajouter ou modifier les données à partager · <indicateur>", key="q_donnees_<c>")` (fermé par défaut), contenu ci-dessous ;
   4. `st.error(<première erreur bloquante>)` s'il y en a ;
   5. `st.error(<message d'échec du dernier envoi>)` s'il y en a ;
   6. CLI indisponible : `st.warning(<diagnostic SPEC § 5.5>)` ;
   7. `st.container(horizontal=True)` : `st.button("Aperçu de l'envoi")` puis `st.button("Envoyer à Claude Code", type="primary", disabled=<erreur bloquante ou CLI indisponible>)`, côte à côte, sans légende.
5. Contenu de l'expander des données :
   1. `st.multiselect("Tableaux", format_func=→ « T · L lignes »)` ;
   2. pour chaque tableau choisi : `st.multiselect("Colonnes · T")` ;
   3. si un tableau est choisi :
      - `st.segmented_control("Contenu à transmettre", ["Résumé uniquement", "Résumé + plage de lignes", "Résumé + toutes les lignes"])` (désélection → « Résumé uniquement ») ;
      - en mode plage, `a, b = st.columns(2)` : `a.number_input("Première ligne", min_value=1, step=1)`, `b.number_input("Dernière ligne incluse", min_value=1, step=1)` ;
      - `st.caption` des limites ;
   4. sinon `st.caption("Aucun tableau sélectionné : seul votre message (et l'historique s'il est inclus) sera transmis.")` ;
   5. `st.subheader("Confidentialité", anchor=False, help=…)` ;
   6. `st.checkbox` « Masquer les noms de fichiers et de campagne », « Masquer les noms de colonnes », « Remplacer les identifiants » (SPEC § 5.3) ;
   7. `st.caption("Identifiants concernés : T.colonne, …")` (identifiant et clés d'association des tableaux choisis, ou « aucun ») ;
   8. `st.progress(min(1.0, octets / PROMPT_MAX_OCTETS))` ;
   9. `st.caption` de taille ;
   10. si un tableau est choisi : `st.button("Retirer les données", on_click=…)` (vide la sélection, mode « Résumé uniquement »).

**Aperçu de l'envoi** : `@st.dialog("Aperçu de l'envoi", width="large")`, dans l'ordre :
1. `st.caption("T tableau(x) · C colonne(s) · L ligne(s) brute(s) · H message(s) d'historique · N octets")` (N avec séparateur de milliers) ;
2. `st.write("Texte exact transmis à Claude Code. Une modification ici s'applique uniquement à un envoi depuis cette fenêtre ; la fermer l'abandonne.")` ;
3. `st.text_area("Texte transmis", value=<texte>, height=400, key="q_apercu_<c>_<nonce>")` ;
4. `st.expander("Consignes fixes ajoutées par l'application")` contenant `st.write(config.CONSIGNES_CLAUDE)` ;
5. `st.error(<première erreur de l'aperçu>)` s'il y en a (liste recalculée, SPEC § 5.4) ;
6. `gauche, milieu, fermer, envoyer = st.columns([2, 2, 1, 2])` :
   - `gauche.popover("⧉ Copier le prompt")` contenant `st.code(texte, language=None, wrap_lines=True)` ;
   - `milieu.download_button("↓ Télécharger", texte, file_name="prompt.txt", mime="text/plain", on_click="ignore")` ;
   - `if fermer.button("Fermer"): st.rerun()` ;
   - `envoyer.button("Envoyer à Claude Code", type="primary", disabled=<erreur ou CLI indisponible>)`.

**Mécanique d'envoi en deux temps**
1. Clic sur « Envoyer à Claude Code » :
   - composeur, message vide (SPEC § 5.4) : `st.toast("Saisissez un message.")` et rien d'autre ;
   - sinon : enregistrer `demande_<c>` = `{texte, modifie, question, question_transmise, tableaux, colonnes, lignes, historique, aliases}`, effacer `erreur_<c>`, puis `st.rerun()` ;
   - depuis l'aperçu : même chose avec le texte de l'aperçu (`modifie` = texte différent du texte composé).
2. Rendu suivant, **dans le conteneur de la conversation, après les messages et avant les widgets du composeur** :
   - `st.chat_message("user", avatar=AVATAR_UTILISATEUR)` avec la question ;
   - `st.chat_message("assistant")` avec `st.spinner("Claude Code rédige sa réponse…")` pendant l'appel ;
   - effacer `demande_<c>` ; succès : ajouter le message, enregistrer les alias, vider le brouillon ; échec : `erreur_<c>` = message, notification « Envoi impossible : le message est conservé. » ;
   - `st.rerun()`.

**Textes exacts**

| Élément | Texte |
|---|---|
| `AVATAR_UTILISATEUR` (constante du module, passée à `avatar=` de tous les `st.chat_message("user")`) | `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect width="32" height="32" rx="6" fill="#2563EB"/><circle cx="16" cy="12" r="5" fill="#fff"/><path d="M6 27c1-6 5-9 10-9s9 3 10 9z" fill="#fff"/></svg>` |
| légende de l'accueil | « Les analyses restent locales. Rien n'est transmis tant que vous ne cliquez pas sur « Envoyer à Claude Code ». » |
| parties de la légende d'un message | « Résumé de N tableau(x) » ou « N tableau(x) · K lignes brutes » · « H message(s) d'historique » · « Texte modifié dans l'aperçu » |
| indicateur de l'expander | « Aucune donnée jointe » · « :blue[Résumé de N tableau(x)] » · « :orange[N tableau(x) · K lignes brutes] » |
| légende des limites | « Limites : 500 lignes au maximum par tableau en mode plage · 2 000 lignes au maximum au total en mode « toutes les lignes » · message limité à 200 000 octets. » (constantes interpolées) |
| help « Confidentialité » | « Le masquage remplace des libellés par des alias stables pendant toute la conversation. Il ne garantit pas l'anonymat des valeurs mesurées. » |
| légende de taille | « N / 200 000 octets · T tableau(x) · C colonne(s) · L ligne(s) brute(s) » (N avec séparateur de milliers) |
| notifications | « Conversation effacée. » · « Envoi impossible : le message est conservé. » · « Saisissez un message. » |
