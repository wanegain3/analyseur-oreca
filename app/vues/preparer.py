"""Page « Préparer les données » (interface.md § 4)."""

import streamlit as st

from explorateur import preparation
from explorateur.preparation import RELATIONS, texte_valeur
from vues import donnees, entete, ouvrir

TITRE = "Préparer les données"

COLONNES_ASSOCIATION = ("Table principale", "Colonne clé", "Table secondaire", "Colonne clé", "Relation")


def render(campagne: str | None) -> None:
    if not entete(TITRE, campagne):
        return
    prep = _charger(campagne)
    ignorees = prep.nombre_ignorees()
    if ignorees:
        st.info(f"{ignorees} décision(s) enregistrée(s) ne correspondent plus aux fichiers actuels et sont ignorées.")
    if len(prep.tableaux) >= 2:
        _associations(campagne, prep)
    _valeurs_invalides(campagne, prep)
    _identifiants(campagne, prep)
    _ecartees(campagne, prep)
    st.divider()
    _historique(prep)
    if st.button("Explorer les données", type="primary"):
        ouvrir("explorer")


# --- Outils ------------------------------------------------------------------


def _charger(campagne: str) -> preparation.Preparation:
    return preparation.charger_preparation(donnees.charger(campagne))


def _decider(campagne: str, notification: str, methode: str, *arguments) -> bool:
    """Applique une décision et prépare la notification ; une `ValueError` devient la notification."""
    try:
        getattr(_charger(campagne), methode)(*arguments)
    except ValueError as erreur:
        st.session_state["_toast"] = str(erreur)
        return False
    st.session_state["_toast"] = notification
    return True


def _fixer(cle: str, valeur) -> None:
    st.session_state[cle] = valeur


def _effacer(cle: str) -> None:
    st.session_state.pop(cle, None)


def _assurer(cle: str, options: list, defaut: int = 0) -> None:
    """Une sélection absente ou devenue invalide revient au choix par défaut."""
    if st.session_state.get(cle) not in options:
        st.session_state[cle] = options[min(defaut, len(options) - 1)]


def _entetes(largeurs: list, titres: tuple) -> None:
    colonnes = st.columns(largeurs)
    for i, titre in enumerate(titres):
        if titre:
            colonnes[i].markdown(f"**{titre}**")


def _ligne(largeurs: list, cellules: tuple = ()):
    colonnes = st.columns(largeurs, vertical_alignment="center")
    for i, cellule in enumerate(cellules):
        colonnes[i].write(cellule)
    return colonnes


def _titre_carte(titre: str, cle: str, aide: str, action, *arguments) -> None:
    texte, croix = st.columns([20, 1], vertical_alignment="center")
    texte.markdown(titre)
    croix.button(":material/close:", help=aide, key=cle, on_click=action, args=arguments)


# --- Associations ------------------------------------------------------------


def _associations(campagne: str, prep) -> None:
    st.subheader(
        "Associations de tables",
        anchor=False,
        help="Une association rapproche deux tableaux par une colonne commune. "
        "Aucune ligne de la table principale n'est supprimée ni dupliquée.",
    )
    confirmees = prep.associations_actives()
    if confirmees:
        _associations_confirmees(campagne, prep, confirmees)
    propositions = prep.propositions_association()
    for proposition in propositions:
        _carte_proposition(campagne, prep, proposition)
    if not propositions and not confirmees:
        st.caption("Aucune association évidente n'a été détectée. Vous pouvez en créer une.")

    cle = f"formulaire_{campagne}"
    ouvert = st.session_state.get(cle)
    if ouvert and prep.association(ouvert) is None:
        _effacer(cle)
        ouvert = None
    if ouvert is None:
        st.button("＋ Créer une association", key=f"creer_{campagne}", on_click=_ouvrir_creation, args=(campagne,))
    else:
        _formulaire(campagne, prep, ouvert)


def _associations_confirmees(campagne: str, prep, associations: list) -> None:
    largeurs = [3, 2, 3, 2, 2, 1, 1]
    _entetes(largeurs, (*COLONNES_ASSOCIATION, "", ""))
    for a in associations:
        colonnes = _ligne(
            largeurs,
            (prep.nom(a["principale"]), a["cle_principale"], prep.nom(a["secondaire"]), a["cle_secondaire"]),
        )
        origine = "proposition acceptée" if a["origine"] == "suggérée" else "créée manuellement"
        colonnes[4].markdown(f":blue-badge[{RELATIONS[prep.evaluation(a).relation]}]", help=f"Origine : {origine}.")
        colonnes[5].button(
            ":material/edit:",
            help="Modifier cette association",
            key=f"modifier_{campagne}_{a['id']}",
            on_click=_ouvrir_modification,
            args=(campagne, a),
        )
        colonnes[6].button(
            ":material/close:",
            help="Annuler ce rapprochement (les tableaux ne sont plus associés)",
            key=f"annuler_{campagne}_{a['id']}",
            on_click=_decider,
            args=(campagne, "Rapprochement annulé.", "annuler", a["id"]),
        )


def _libelle_cle(candidat) -> str:
    if candidat.cle_principale == candidat.cle_secondaire:
        return candidat.cle_principale
    return f"{candidat.cle_principale} ↔ {candidat.cle_secondaire}"


def _associer(campagne: str, candidat) -> None:
    _decider(
        campagne,
        "Tableaux associés.",
        "confirmer",
        candidat.principale,
        candidat.cle_principale,
        candidat.secondaire,
        candidat.cle_secondaire,
        "suggérée",
    )


def _carte_proposition(campagne: str, prep, proposition) -> None:
    candidats = {c.reference: c for c in proposition.candidats}
    with st.container(border=True):
        choix = proposition.candidats[0] if len(candidats) == 1 else None
        if len(candidats) > 1:
            cle = f"cle_{campagne}_{proposition.paire}"
            if st.session_state.get(cle) not in candidats:
                _effacer(cle)
            reference = st.segmented_control(
                "Clé de rapprochement",
                list(candidats),
                format_func=lambda r: _libelle_cle(candidats[r]),
                default=None,
                key=cle,
            )
            choix = candidats.get(reference)

        affiche = choix or proposition.candidats[0]
        titre = (
            f"**Proposition de rapprochement** · table {prep.nom(affiche.principale)} "
            f"+ table {prep.nom(affiche.secondaire)}"
        )
        if choix:
            titre += f" (relation {RELATIONS[choix.evaluation.relation]})"
        _titre_carte(
            titre,
            f"refuser_{campagne}_{proposition.paire}",
            "Ne pas associer ces tableaux",
            _decider,
            campagne,
            "Proposition écartée.",
            "refuser",
            proposition.paire,
        )

        largeurs = [3, 2, 3, 2, 2]
        _entetes(largeurs, COLONNES_ASSOCIATION)
        if choix:
            colonnes = _ligne(
                largeurs,
                (prep.nom(choix.principale), choix.cle_principale, prep.nom(choix.secondaire), choix.cle_secondaire),
            )
            colonnes[4].markdown(
                f":blue-badge[{RELATIONS[choix.evaluation.relation]}]", help="Proposition détectée automatiquement."
            )
        else:
            _ligne(largeurs, ("—",) * 5)
            st.caption("Choisissez la clé de rapprochement pour afficher le détail.")

        with st.expander("Détails du rapprochement"):
            if choix:
                _details(prep, choix)
            else:
                st.caption("Aucune clé choisie.")
        st.button(
            "Associer ces tableaux",
            type="primary",
            disabled=choix is None,
            key=f"associer_{campagne}_{proposition.paire}",
            on_click=_associer,
            args=(campagne, choix),
        )


def _details(prep, candidat) -> None:
    p, s = prep.nom(candidat.principale), prep.nom(candidat.secondaire)
    cle_p, cle_s = candidat.cle_principale, candidat.cle_secondaire
    e = candidat.evaluation
    if e.relation == "1-1":
        suite = f"Une ligne de {s} par ligne de {p}."
    else:
        suite = f"Jusqu'à {e.max_par_cle} lignes de {s} par {cle_p} : mesures répétées, aucune ligne de {p} n'est dupliquée."
    st.markdown(f"Table principale **{p}** (clé {cle_p}) · table secondaire **{s}** (clé {cle_s}). {suite}")
    m1, m2, m3 = st.columns(3)
    m1.metric("Lignes conservées", e.lignes, help="Lignes de la table principale : aucune n'est supprimée ni dupliquée.")
    m2.metric("Associées", e.associees, help="Lignes de la table principale dont la clé existe dans la table secondaire.")
    m3.metric(
        "Sans correspondance",
        e.sans_correspondance,
        help="Lignes de la table principale sans ligne correspondante : leurs colonnes associées restent vides.",
    )
    st.write(f"Clés : {p}.{cle_p} ↔ {s}.{cle_s}")
    st.write(f"Valeurs de {s} absentes de {p} : {e.absentes}")


# --- Formulaire d'association ------------------------------------------------


def _ouvrir_creation(campagne: str) -> None:
    prefixes = (f"form_p_{campagne}", f"form_s_{campagne}", f"form_cp_{campagne}_", f"form_cs_{campagne}_")
    for cle in [c for c in st.session_state if str(c).startswith(prefixes)]:
        del st.session_state[cle]
    st.session_state[f"formulaire_{campagne}"] = ""


def _ouvrir_modification(campagne: str, a: dict) -> None:
    st.session_state[f"formulaire_{campagne}"] = a["id"]
    st.session_state[f"form_p_{campagne}"] = a["principale"]
    st.session_state[f"form_s_{campagne}"] = a["secondaire"]
    st.session_state[f"form_cp_{campagne}_{a['principale']}"] = a["cle_principale"]
    st.session_state[f"form_cs_{campagne}_{a['secondaire']}"] = a["cle_secondaire"]


def _inverser(campagne: str, principale: str, cle_p: str, secondaire: str, cle_s: str) -> None:
    st.session_state[f"form_p_{campagne}"] = secondaire
    st.session_state[f"form_s_{campagne}"] = principale
    st.session_state[f"form_cp_{campagne}_{secondaire}"] = cle_s
    st.session_state[f"form_cs_{campagne}_{principale}"] = cle_p


def _valider_formulaire(campagne: str, principale: str, cle_p: str, secondaire: str, cle_s: str) -> None:
    cle = f"formulaire_{campagne}"
    remplace = st.session_state.get(cle) or None
    if _decider(
        campagne, "Association enregistrée.", "confirmer", principale, cle_p, secondaire, cle_s, "manuelle", remplace
    ):
        _effacer(cle)


def _formulaire(campagne: str, prep, modifiee: str) -> None:
    with st.container(border=True):
        _titre_carte(
            "**Modifier l'association**" if modifiee else "**Créer une association**",
            f"fermer_formulaire_{campagne}",
            "Annuler",
            _effacer,
            f"formulaire_{campagne}",
        )
        erreurs = st.container()
        chemins = [t.chemin for t in sorted(prep.tableaux, key=lambda t: t.nom)]
        c1, c2, c3, c4 = st.columns([3, 2, 3, 2], vertical_alignment="bottom")
        principale = _choisir_table(c1, "Table principale", f"form_p_{campagne}", prep, chemins, 0)
        cle_p = _choisir_colonne(c2, f"form_cp_{campagne}_{principale}", prep, principale)
        secondaire = _choisir_table(c3, "Table secondaire", f"form_s_{campagne}", prep, chemins, 1)
        cle_s = _choisir_colonne(c4, f"form_cs_{campagne}_{secondaire}", prep, secondaire)
        choix = (principale, cle_p, secondaire, cle_s)

        evaluation = prep.evaluer(*choix)
        deja = prep.association_de_paire(principale, secondaire, sauf=modifiee or None)
        possible = not deja and evaluation.code == "OK"
        if deja:
            erreurs.error("Ces tableaux sont déjà associés.")
        elif evaluation.code != "OK":
            erreurs.error(evaluation.message)
            if evaluation.code == "INVERSER":
                erreurs.button(
                    "Inverser les tables", key=f"inverser_{campagne}", on_click=_inverser, args=(campagne, *choix)
                )
        if possible:
            message = (
                f"Relation {RELATIONS[evaluation.relation]} · {evaluation.lignes} lignes conservées · "
                f"{evaluation.associees} associées · {evaluation.sans_correspondance} sans correspondance"
            )
            if evaluation.absentes > 0:
                message += f" · {evaluation.absentes} valeur(s) de {prep.nom(secondaire)} absente(s) de {prep.nom(principale)}"
            st.success(message)
        st.button(
            "Enregistrer la modification" if modifiee else "Créer l'association",
            type="primary",
            disabled=not possible,
            key=f"valider_formulaire_{campagne}",
            on_click=_valider_formulaire,
            args=(campagne, *choix),
        )


def _choisir_table(colonne, libelle: str, cle: str, prep, chemins: list, defaut: int) -> str:
    _assurer(cle, chemins, defaut)
    return colonne.selectbox(libelle, chemins, format_func=prep.nom, key=cle)


def _choisir_colonne(colonne, cle: str, prep, chemin: str) -> str:
    options = list(prep.table(chemin).donnees.columns)
    _assurer(cle, options)
    return colonne.selectbox("Colonne clé", options, key=cle)


# --- Valeurs invalides -------------------------------------------------------


def _valeurs_invalides(campagne: str, prep) -> None:
    st.subheader(
        "Valeurs invalides",
        anchor=False,
        help="Une valeur invalide (par exemple un code « pas de mesure ») est remplacée par une cellule vide "
        "dans les données corrigées uniquement. Les données d'origine ne sont jamais modifiées.",
    )
    corrections = prep.corrections_actives()
    if corrections:
        _corrections(campagne, prep, corrections)
    propositions = prep.propositions_correction()
    for proposition in propositions:
        _carte_correction(campagne, prep, proposition)
    if not propositions and not corrections:
        st.caption("Aucune valeur invalide déclarée.")

    cle = f"decl_ouvert_{campagne}"
    if st.session_state.get(cle):
        _declaration(campagne, prep)
    else:
        st.button("＋ Déclarer une valeur invalide", key=f"declarer_{campagne}", on_click=_fixer, args=(cle, True))
    if propositions or corrections:
        if st.button("Vérifier la qualité"):
            st.session_state[f"onglet_{campagne}"] = "Qualité"
            ouvrir("explorer")


def _corrections(campagne: str, prep, corrections: list) -> None:
    largeurs = [3, 4, 2, 2, 2, 1]
    _entetes(largeurs, ("Tableau", "Colonnes", "Valeur", "Cellules", "Origine", ""))
    for i, c in enumerate(corrections):
        colonnes = _ligne(
            largeurs,
            (
                prep.nom(c["tableau"]),
                ", ".join(c["colonnes"]),
                texte_valeur(c["valeur"]),
                str(prep.cellules(c["tableau"], c["colonnes"], c["valeur"])),
            ),
        )
        origine = "proposée" if c["origine"] == "proposée" else "manuelle"
        colonnes[4].markdown(f":blue-badge[{origine}]", help="Appliquée aux données corrigées uniquement.")
        colonnes[5].button(
            ":material/close:",
            help="Retirer cette correction",
            key=f"retirer_{campagne}_{i}",
            on_click=_decider,
            args=(campagne, "Correction retirée.", "retirer", c["tableau"], c["valeur"], c["colonnes"]),
        )


def _carte_correction(campagne: str, prep, p) -> None:
    suffixe = f"{campagne}_{p.tableau}_{texte_valeur(p.valeur)}"
    with st.container(border=True):
        _titre_carte(
            f"**Proposition de valeur invalide** · table {prep.nom(p.tableau)} (valeur {texte_valeur(p.valeur)})",
            f"ignorer_{suffixe}",
            "Ignorer cette proposition",
            _decider,
            campagne,
            "Proposition ignorée.",
            "ignorer",
            p.tableau,
            p.valeur,
        )
        largeurs = [3, 4, 2, 2]
        _entetes(largeurs, ("Tableau", "Colonnes", "Valeur", "Cellules concernées"))
        _ligne(largeurs, (prep.nom(p.tableau), ", ".join(p.colonnes), texte_valeur(p.valeur), str(p.cellules)))
        st.button(
            "Appliquer aux données corrigées",
            type="primary",
            key=f"appliquer_{suffixe}",
            on_click=_decider,
            args=(campagne, "Correction appliquée.", "appliquer", p.tableau, p.valeur),
        )


def _ajouter_regle(campagne: str, chemin: str, colonne: str, valeur: float) -> None:
    if _decider(campagne, "Règle ajoutée.", "declarer", chemin, colonne, valeur):
        _effacer(f"decl_ouvert_{campagne}")


def _declaration(campagne: str, prep) -> None:
    with st.container(border=True):
        _titre_carte(
            "**Déclarer une valeur invalide**",
            f"fermer_declaration_{campagne}",
            "Annuler",
            _effacer,
            f"decl_ouvert_{campagne}",
        )
        numeriques = {
            t.chemin: [c for c, p in t.profils.items() if p.type in preparation.TYPES_NUMERIQUES]
            for t in sorted(prep.tableaux, key=lambda t: t.nom)
        }
        chemins = [c for c, colonnes in numeriques.items() if colonnes]
        if not chemins:
            st.caption("Aucune colonne numérique disponible.")
            return
        c1, c2, c3 = st.columns([3, 3, 2], vertical_alignment="bottom")
        chemin = _choisir_table(c1, "Tableau", f"decl_t_{campagne}", prep, chemins, 0)
        cle = f"decl_col_{campagne}_{chemin}"
        _assurer(cle, numeriques[chemin])
        colonne = c2.selectbox("Colonne numérique", numeriques[chemin], key=cle)
        valeur = c3.number_input("Valeur", value=0.0, format="%g", key=f"decl_v_{campagne}")
        cellules = prep.compter(chemin, colonne, valeur) if valeur is not None else 0
        if cellules:
            st.success(f"{cellules} cellule(s) concernée(s) dans {prep.nom(chemin)} ({colonne}).")
        else:
            st.caption("Aucune cellule concernée par cette valeur.")
        st.button(
            "Ajouter la règle",
            type="primary",
            disabled=cellules == 0,
            key=f"ajouter_regle_{campagne}",
            on_click=_ajouter_regle,
            args=(campagne, chemin, colonne, valeur),
        )


# --- Identifiants ------------------------------------------------------------


def _definir(campagne: str, chemin: str, colonne: str) -> None:
    if _decider(campagne, "Identifiant défini.", "definir_identifiant", chemin, colonne):
        _effacer(f"ident_ouvert_{campagne}")


def _identifiants(campagne: str, prep) -> None:
    st.subheader(
        "Identifiants d'essais",
        anchor=False,
        help="L'identifiant d'un tableau est une colonne à valeurs uniques (un essai par ligne). "
        "Il sert au Comparateur et au masquage des identifiants dans Questionner.",
    )
    identifiants = prep.identifiants_actifs()
    if identifiants:
        largeurs = [4, 4, 2]
        _entetes(largeurs, ("Tableau", "Identifiant", "Origine"))
        for chemin, i in sorted(identifiants.items(), key=lambda e: prep.nom(e[0])):
            colonnes = _ligne(largeurs, (prep.nom(chemin), i["colonne"]))
            if i["origine"] == "manuelle":
                colonnes[2].markdown(":blue-badge[déclaré]", help="Défini à la main.")
            else:
                colonnes[2].markdown(":blue-badge[association]", help="Issu d'une association confirmée.")
    else:
        st.caption("Aucun identifiant d'essai défini.")

    cle = f"ident_ouvert_{campagne}"
    if not st.session_state.get(cle):
        st.button("＋ Ajouter un identifiant d'essai", key=f"identifiant_{campagne}", on_click=_fixer, args=(cle, True))
        return
    with st.container(border=True):
        _titre_carte(
            "**Définir un identifiant d'essai**", f"fermer_identifiant_{campagne}", "Annuler", _effacer, cle
        )
        chemins = [
            t.chemin for t in sorted(prep.tableaux, key=lambda t: t.nom) if prep.candidats_identifiant(t.chemin)
        ]
        if not chemins:
            st.caption("Aucune colonne à valeurs uniques disponible.")
            return
        c1, c2 = st.columns([4, 4], vertical_alignment="bottom")
        chemin = _choisir_table(c1, "Tableau", f"ident_t_{campagne}", prep, chemins, 0)
        cle_colonne = f"ident_col_{campagne}_{chemin}"
        candidats = prep.candidats_identifiant(chemin)
        _assurer(cle_colonne, candidats)
        colonne = c2.selectbox("Colonne à valeurs uniques", candidats, key=cle_colonne)
        st.button(
            "Définir", type="primary", key=f"definir_{campagne}", on_click=_definir, args=(campagne, chemin, colonne)
        )


# --- Suivi -------------------------------------------------------------------


def _ecartees(campagne: str, prep) -> None:
    ecartees = prep.ecartees()
    if not ecartees:
        return
    st.subheader("Propositions écartées", anchor=False)
    largeurs = [2, 7, 1]
    _entetes(largeurs, ("Type", "Proposition", ""))
    for i, e in enumerate(ecartees):
        colonnes = _ligne(largeurs, (e.type, e.libelle))
        methode = "reexaminer_association" if e.type == "Association" else "reexaminer_correction"
        colonnes[2].button(
            ":material/undo:",
            help="Réexaminer cette proposition",
            key=f"reexaminer_{campagne}_{i}",
            on_click=_decider,
            args=(campagne, "Proposition à nouveau proposée.", methode, e.reference),
        )


def _historique(prep) -> None:
    with st.expander("Historique des décisions"):
        for entree in reversed(prep.profil["journal"]):
            st.write(f"{entree['date']} — {entree['texte']}")
        if not prep.profil["journal"]:
            st.caption("Aucune décision enregistrée.")
