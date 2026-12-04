"""Page « Questionner l'IA sur les données » (interface.md § 6)."""

from copy import copy

import streamlit as st

from explorateur import config, preparation
from explorateur import questionner as moteur
from vues import donnees, entete

TITRE = "Questionner l'IA sur les données"

AVATAR_UTILISATEUR = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">'
    '<rect width="32" height="32" rx="6" fill="#2563EB"/>'
    '<circle cx="16" cy="12" r="5" fill="#fff"/>'
    '<path d="M6 27c1-6 5-9 10-9s9 3 10 9z" fill="#fff"/></svg>'
)

# Widgets du composeur (`q_<nom>_<campagne>`) et leurs valeurs par défaut.
DEFAUTS = {
    "msg": "",
    "tabs": [],
    "mode": moteur.MODE_RESUME,
    "debut": 1,
    "fin": 20,
    "noms": False,
    "colonnes": False,
    "ids": True,
    "hist": True,
}
# Remis à zéro après un envoi réussi ; les options de masquage et d'historique restent.
VIDES_APRES_ENVOI = ("msg", "tabs", "mode", "debut", "fin")


def render(campagne: str | None) -> None:
    if campagne is None:
        entete(TITRE, campagne)
        return
    if "_cli" not in st.session_state:
        st.session_state["_cli"] = moteur.verifier_cli()
    prep = preparation.charger_preparation(donnees.charger(campagne))
    if st.session_state.pop(f"q_reafficher_{campagne}", False):
        # Valeurs réécrites dans ce même affichage, pour que le navigateur les reprenne après un envoi.
        for cle, valeur in st.session_state.get(f"q_sauv_{campagne}", {}).items():
            st.session_state[cle] = copy(valeur)
    _restaurer(campagne, prep)
    resultat = moteur.composer(_etat(campagne), prep)
    messages = st.session_state.get(f"conv_{campagne}", [])

    _titre(campagne, messages)
    if any(m["lignes"] for m in messages):
        st.caption("L'export Markdown contient les prompts complets, y compris les lignes de données transmises.")
    _conversation(campagne, prep, messages)
    _composeur(campagne, prep, resultat, messages)


# --- Brouillon ---------------------------------------------------------------


def _cle(nom: str, campagne: str) -> str:
    return f"q_{nom}_{campagne}"


def _cle_colonnes(campagne: str, chemin: str) -> str:
    return f"q_cols_{campagne}_{chemin}"


def _restaurer(campagne: str, prep) -> None:
    """Rend aux widgets effacés par Streamlit leur valeur sauvegardée (SPEC § 5.4)."""
    sauvegarde = st.session_state.get(f"q_sauv_{campagne}", {})

    def restaurer(cle: str, defaut) -> None:
        if cle not in st.session_state:
            st.session_state[cle] = copy(sauvegarde.get(cle, defaut))

    for nom, defaut in DEFAUTS.items():
        restaurer(_cle(nom, campagne), defaut)
    _retirer_disparus(_cle("tabs", campagne), [t.chemin for t in prep.tableaux])
    for chemin in st.session_state[_cle("tabs", campagne)]:
        colonnes = list(prep.table(chemin).donnees.columns)
        restaurer(_cle_colonnes(campagne, chemin), colonnes)
        _retirer_disparus(_cle_colonnes(campagne, chemin), colonnes)


def _retirer_disparus(cle: str, existants: list) -> None:
    valides = [v for v in st.session_state[cle] if v in existants]
    if len(valides) != len(st.session_state[cle]):
        st.session_state[cle] = valides


def _sauvegarder(campagne: str) -> None:
    cles = [_cle(nom, campagne) for nom in DEFAUTS]
    cles += [_cle_colonnes(campagne, c) for c in st.session_state[_cle("tabs", campagne)]]
    st.session_state[f"q_sauv_{campagne}"] = {c: copy(st.session_state[c]) for c in cles if c in st.session_state}


def _fixer_brouillon(campagne: str, valeurs: dict, colonnes: dict | None = None) -> None:
    """Écrit des valeurs du composeur et remplace la sélection des colonnes.

    À appeler avant la création des widgets (callback ou début de page).
    """
    sauvegarde = dict(st.session_state.get(f"q_sauv_{campagne}", {}))
    prefixe = _cle_colonnes(campagne, "")
    anciennes = [c for c in sauvegarde if c.startswith(prefixe)]
    anciennes += [_cle_colonnes(campagne, c) for c in st.session_state.get(_cle("tabs", campagne), [])]
    for cle in anciennes:
        sauvegarde.pop(cle, None)
        st.session_state.pop(cle, None)
    nouvelles = {_cle(nom, campagne): valeur for nom, valeur in valeurs.items()}
    nouvelles |= {_cle_colonnes(campagne, chemin): noms for chemin, noms in (colonnes or {}).items()}
    for cle, valeur in nouvelles.items():
        sauvegarde[cle] = copy(valeur)
        st.session_state[cle] = copy(valeur)
    st.session_state[f"q_sauv_{campagne}"] = sauvegarde


def _etat(campagne: str) -> dict:
    """Demande décrite par les widgets du composeur."""
    lire = lambda nom: st.session_state[_cle(nom, campagne)]
    chemins = lire("tabs")
    return {
        "question": lire("msg"),
        "tableaux": chemins,
        "colonnes": {c: st.session_state[_cle_colonnes(campagne, c)] for c in chemins},
        "mode": lire("mode") or moteur.MODE_RESUME,
        "debut": lire("debut") or 0,
        "fin": lire("fin") or 0,
        "masquer_noms": lire("noms"),
        "masquer_colonnes": lire("colonnes"),
        "remplacer_ids": lire("ids"),
        "inclure_historique": lire("hist"),
        "messages": st.session_state.get(f"conv_{campagne}", []),
        "aliases": st.session_state.get(f"aliases_{campagne}"),
    }


# --- Titre et conversation ---------------------------------------------------


def _effacer(campagne: str) -> None:
    _fixer_brouillon(campagne, DEFAUTS)
    for nom in ("conv", "aliases", "demande", "erreur", "q_sauv"):
        st.session_state.pop(f"{nom}_{campagne}", None)
    st.session_state["_toast"] = "Conversation effacée."


def _titre(campagne: str, messages: list) -> None:
    titre, effacer, export = st.columns([24, 1, 1], vertical_alignment="bottom")
    titre.title(TITRE, anchor=False)
    if messages:
        menu = effacer.popover("", icon=":material/delete:", help="Effacer la conversation", width="content")
        menu.button("Confirmer l'effacement", on_click=_effacer, args=(campagne,), key=f"q_effacer_{campagne}")
    export.download_button(
        "",
        moteur.exporter_markdown(campagne, messages),
        file_name=f"conversation_{campagne}.md",
        mime="text/markdown",
        icon=":material/download:",
        help="Exporter la conversation (Markdown)",
        disabled=not messages,
        on_click="ignore",
        width="content",
        key=f"q_export_{campagne}",
    )


def _conversation(campagne: str, prep, messages: list) -> None:
    demande = st.session_state.get(f"demande_{campagne}")
    with st.container(height=520, border=True, autoscroll=True):
        if not messages and not demande:
            _accueil(campagne, prep)
        for message in messages:
            _message(message)
        if demande:
            _executer(campagne, demande)


def _choisir_suggestion(campagne: str, prep, question: str, chemins: list) -> None:
    """Remplit le brouillon en mode résumé, sans rien envoyer."""
    _fixer_brouillon(
        campagne,
        {"msg": question, "tabs": chemins, "mode": moteur.MODE_RESUME},
        {c: list(prep.table(c).donnees.columns) for c in chemins},
    )


def _accueil(campagne: str, prep) -> None:
    with st.chat_message("assistant"):
        st.subheader("Posez-moi vos questions", anchor=False)
        st.caption(
            "Les analyses restent locales. Rien n'est transmis tant que vous ne cliquez pas sur "
            "« Envoyer à Claude Code »."
        )
        propositions = moteur.suggestions(prep)
        if not propositions:
            return
        colonnes = st.columns(len(propositions))
        for i, (libelle, question, chemins) in enumerate(propositions):
            colonnes[i].button(
                libelle,
                key=f"q_suggestion_{campagne}_{i}",
                on_click=_choisir_suggestion,
                args=(campagne, prep, question, chemins),
            )


def _legende(message: dict) -> str:
    parties = []
    if message["lignes"]:
        parties.append(f"{message['tableaux']} tableau(x) · {message['lignes']} lignes brutes")
    elif message["tableaux"]:
        parties.append(f"Résumé de {message['tableaux']} tableau(x)")
    if message["historique"]:
        parties.append(f"{message['historique']} message(s) d'historique")
    if message["modifie"]:
        parties.append("Texte modifié dans l'aperçu")
    return " · ".join(parties)


def _message(message: dict) -> None:
    with st.chat_message("user", avatar=AVATAR_UTILISATEUR):
        st.markdown(message["question"])
        legende = _legende(message)
        if legende:
            st.caption(legende)
        titre = "Données et prompt transmis" if message["tableaux"] else "Prompt transmis"
        with st.expander(f"{titre} · {message['octets']} octets"):
            st.code(message["texte"], language=None, wrap_lines=True)
    with st.chat_message("assistant"):
        st.markdown(moteur.markdown_affichable(message["reponse"]))
        with st.popover("⧉ Copier"):
            st.code(message["reponse"], language=None, wrap_lines=True)


# --- Envoi en deux temps -----------------------------------------------------


def _demander(campagne: str, resultat: dict, texte: str) -> None:
    """Premier temps : mémorise exactement ce qui sera transmis, puis relance la page."""
    st.session_state[f"demande_{campagne}"] = {
        "texte": texte,
        "modifie": texte != resultat["texte"],
        "question": st.session_state[f"q_sauv_{campagne}"][_cle("msg", campagne)],
        **{c: resultat[c] for c in ("question_transmise", "tableaux", "colonnes", "lignes", "historique", "aliases")},
    }
    st.session_state.pop(f"erreur_{campagne}", None)
    st.rerun()


def _executer(campagne: str, demande: dict) -> None:
    """Second temps : un seul appel par clic, la demande étant retirée avant de l'effectuer."""
    del st.session_state[f"demande_{campagne}"]
    with st.chat_message("user", avatar=AVATAR_UTILISATEUR):
        st.markdown(demande["question"])
    with st.chat_message("assistant"):
        with st.spinner("Claude Code rédige sa réponse…"):
            retour = moteur.envoyer(demande["texte"], exe=st.session_state["_cli"])
            # Enregistré avant tout nouvel affichage : une interaction pendant l'attente ne perd rien.
            _conclure(campagne, demande, retour)
    st.rerun()


def _conclure(campagne: str, demande: dict, retour: dict) -> None:
    st.session_state[f"q_reafficher_{campagne}"] = True
    if retour["erreur"]:
        st.session_state[f"erreur_{campagne}"] = retour["erreur"]
        st.session_state["_toast"] = "Envoi impossible : le message est conservé."
        return
    message = {c: v for c, v in demande.items() if c != "aliases"}
    message["octets"] = len(demande["texte"].encode("utf-8"))
    message["reponse"] = retour["reponse"]
    st.session_state[f"conv_{campagne}"] = [*st.session_state.get(f"conv_{campagne}", []), message]
    st.session_state[f"aliases_{campagne}"] = demande["aliases"]
    _fixer_brouillon(campagne, {nom: DEFAUTS[nom] for nom in VIDES_APRES_ENVOI})


# --- Composeur ---------------------------------------------------------------


def _composeur(campagne: str, prep, resultat: dict, messages: list) -> None:
    bloquantes = [e for e in resultat["erreurs"] if e != moteur.MESSAGE_VIDE]
    indisponible = st.session_state["_cli"] is None
    with st.chat_message("user", avatar=AVATAR_UTILISATEUR):
        st.text_area("Votre message", placeholder="Posez une question ou poursuivez l'échange…", key=_cle("msg", campagne))
        if messages:
            entrees = min(2 * len(messages), config.HISTORIQUE_MAX_MESSAGES)
            st.checkbox(f"Inclure l'historique ({entrees} derniers messages)", key=_cle("hist", campagne))
        _donnees_a_partager(campagne, prep, resultat)
        _sauvegarder(campagne)
        if bloquantes:
            st.error(bloquantes[0])
        echec = st.session_state.get(f"erreur_{campagne}")
        if echec:
            st.error(echec)
        if indisponible:
            st.warning(moteur.INDISPONIBLE)
        with st.container(horizontal=True):
            if st.button("Aperçu de l'envoi", key=f"q_voir_{campagne}"):
                nonce = st.session_state.get(f"q_nonce_{campagne}", 0) + 1
                st.session_state[f"q_nonce_{campagne}"] = nonce
                _apercu(campagne, resultat, nonce)
            if st.button(
                "Envoyer à Claude Code",
                type="primary",
                disabled=bool(bloquantes) or indisponible,
                key=f"q_envoyer_{campagne}",
            ):
                if moteur.MESSAGE_VIDE in resultat["erreurs"]:
                    st.toast(moteur.MESSAGE_VIDE)
                else:
                    _demander(campagne, resultat, resultat["texte"])


def _indicateur(nombre: int, lignes: int) -> str:
    if not nombre:
        return "Aucune donnée jointe"
    if lignes:
        return f":orange[{nombre} tableau(x) · {lignes} lignes brutes]"
    return f":blue[Résumé de {nombre} tableau(x)]"


def _retirer_donnees(campagne: str) -> None:
    _fixer_brouillon(campagne, {"tabs": [], "mode": moteur.MODE_RESUME})


def _milliers(n: int) -> str:
    return f"{n:,}".replace(",", " ")


def _donnees_a_partager(campagne: str, prep, resultat: dict) -> None:
    chemins = st.session_state[_cle("tabs", campagne)]
    with st.expander(
        f"＋ Ajouter ou modifier les données à partager · {_indicateur(len(chemins), resultat['lignes'])}",
        key=f"q_donnees_{campagne}",
    ):
        st.multiselect(
            "Tableaux",
            [t.chemin for t in prep.tableaux],
            format_func=lambda c: f"{prep.nom(c)} · {len(prep.table(c).donnees)} lignes",
            key=_cle("tabs", campagne),
        )
        for chemin in chemins:
            st.multiselect(
                f"Colonnes · {prep.nom(chemin)}",
                list(prep.table(chemin).donnees.columns),
                key=_cle_colonnes(campagne, chemin),
            )
        if chemins:
            st.segmented_control("Contenu à transmettre", list(moteur.MODES), key=_cle("mode", campagne))
            if st.session_state[_cle("mode", campagne)] == moteur.MODE_PLAGE:
                a, b = st.columns(2)
                a.number_input("Première ligne", min_value=1, step=1, key=_cle("debut", campagne))
                b.number_input("Dernière ligne incluse", min_value=1, step=1, key=_cle("fin", campagne))
            st.caption(
                f"Limites : {config.PLAGE_MAX_LIGNES} lignes au maximum par tableau en mode plage · "
                f"{_milliers(config.TOUTES_MAX_LIGNES)} lignes au maximum au total en mode « toutes les lignes » · "
                f"message limité à {_milliers(config.PROMPT_MAX_OCTETS)} octets."
            )
        else:
            st.caption("Aucun tableau sélectionné : seul votre message (et l'historique s'il est inclus) sera transmis.")
        st.subheader(
            "Confidentialité",
            anchor=False,
            help="Le masquage remplace des libellés par des alias stables pendant toute la conversation. "
            "Il ne garantit pas l'anonymat des valeurs mesurées.",
        )
        st.checkbox("Masquer les noms de fichiers et de campagne", key=_cle("noms", campagne))
        st.checkbox("Masquer les noms de colonnes", key=_cle("colonnes", campagne))
        st.checkbox("Remplacer les identifiants", key=_cle("ids", campagne))
        concernes = [
            f"{prep.nom(chemin)}.{colonne}"
            for chemin in chemins
            for colonne in prep.table(chemin).donnees.columns
            if colonne in prep.colonnes_identifiantes(chemin)
        ]
        st.caption(f"Identifiants concernés : {', '.join(concernes) or 'aucun'}")
        st.progress(min(1.0, resultat["octets"] / config.PROMPT_MAX_OCTETS))
        st.caption(
            f"{_milliers(resultat['octets'])} / {_milliers(config.PROMPT_MAX_OCTETS)} octets · "
            f"{resultat['tableaux']} tableau(x) · {resultat['colonnes']} colonne(s) · "
            f"{resultat['lignes']} ligne(s) brute(s)"
        )
        if chemins:
            st.button("Retirer les données", on_click=_retirer_donnees, args=(campagne,), key=f"q_retirer_{campagne}")


# --- Aperçu ------------------------------------------------------------------


@st.dialog("Aperçu de l'envoi", width="large")
def _apercu(campagne: str, resultat: dict, nonce: int) -> None:
    emplacement_legende = st.empty()
    st.write(
        "Texte exact transmis à Claude Code. Une modification ici s'applique uniquement à un envoi depuis "
        "cette fenêtre ; la fermer l'abandonne."
    )
    texte = st.text_area("Texte transmis", value=resultat["texte"], height=400, key=f"q_apercu_{campagne}_{nonce}")
    emplacement_legende.caption(
        f"{resultat['tableaux']} tableau(x) · {resultat['colonnes']} colonne(s) · "
        f"{resultat['lignes']} ligne(s) brute(s) · {resultat['historique']} message(s) d'historique · "
        f"{_milliers(len(texte.encode('utf-8')))} octets"
    )
    with st.expander("Consignes fixes ajoutées par l'application"):
        st.write(config.CONSIGNES_CLAUDE)
    erreurs = moteur.erreurs_apercu(resultat, texte)
    if erreurs:
        st.error(erreurs[0])
    gauche, milieu, fermer, envoyer = st.columns([2, 2, 1, 2])
    gauche.popover("⧉ Copier le prompt").code(texte, language=None, wrap_lines=True)
    milieu.download_button(
        "↓ Télécharger",
        texte,
        file_name="prompt.txt",
        mime="text/plain",
        on_click="ignore",
        key=f"q_telecharger_{campagne}",
    )
    if fermer.button("Fermer", key=f"q_fermer_{campagne}"):
        st.rerun()
    if envoyer.button(
        "Envoyer à Claude Code",
        type="primary",
        disabled=bool(erreurs) or st.session_state["_cli"] is None,
        key=f"q_apercu_envoyer_{campagne}",
    ):
        _demander(campagne, resultat, texte)
