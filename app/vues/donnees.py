"""Page « Récupérer les données » (interface.md § 3)."""

from pathlib import Path

import pandas as pd
import streamlit as st

from explorateur import config, inventaire, preparation
from vues import entete, ouvrir

TITRE = "Récupérer les données"

CARTES_PAR_LIGNE = 6


@st.cache_data(show_spinner="Lecture de la campagne…")
def _lire_campagne(chemin: Path, signature: tuple) -> inventaire.Campagne:
    return inventaire.charger_campagne(chemin, signature)


def charger(campagne: str) -> inventaire.Campagne:
    """Campagne lue depuis le cache ; relue dès qu'un fichier change (SPEC § 2.4)."""
    chemin = config.DONNEES / campagne
    return _lire_campagne(chemin, inventaire.signature(chemin))


def render(campagne: str | None) -> None:
    if not entete(TITRE, campagne):
        return
    contenu = charger(campagne)
    _indicateurs(contenu)
    if inventaire.a_des_fichiers_racine(config.DONNEES):
        st.caption(
            "Les fichiers posés directement dans `donnees/` sont ignorés : seuls les sous-dossiers sont des campagnes."
        )
    st.subheader("Données disponibles", anchor=False)
    if contenu.tableaux:
        _cartes(campagne, contenu.tableaux)
        _apercu(campagne, contenu.tableaux)
    else:
        st.info("Aucun tableau exploitable dans cette campagne.")
    st.divider()
    _inventaire(campagne, contenu.fichiers)
    _propositions(contenu)


def _indicateurs(contenu: inventaire.Campagne) -> None:
    colonnes = st.columns(4)
    colonnes[0].metric(
        "Documents",
        contenu.nombre(inventaire.DOCUMENT),
        help="Notices, images et PDF : consultables, jamais source d'analyse.",
    )
    colonnes[1].metric(
        "Données disponibles",
        len(contenu.tableaux),
        help="Fichiers .csv ou .txt lus comme tableau (au moins 2 colonnes et 1 ligne).",
    )
    colonnes[2].metric("Lignes", contenu.lignes(), help="Somme des lignes des tableaux exploitables.")
    colonnes[3].metric(
        "Erreurs de lecture",
        contenu.nombre(inventaire.ERREUR),
        help="Fichiers vides ou illisibles. Les autres fichiers restent utilisables.",
    )


def _propositions(contenu: inventaire.Campagne) -> None:
    attente = preparation.charger_preparation(contenu).nombre_propositions()
    if not attente:
        return
    with st.container(border=True):
        texte, action = st.columns([4, 1], vertical_alignment="center")
        texte.markdown(f"**{attente} proposition(s) à examiner** · association de tableaux ou valeur invalide.")
        if action.button("Examiner les propositions", type="primary", width="stretch"):
            ouvrir("preparer")


def _choisir_apercu(campagne: str, chemin: str) -> None:
    st.session_state[f"apercu_tableau_{campagne}"] = chemin


def _cartes(campagne: str, tableaux: list[inventaire.Tableau]) -> None:
    selection = st.session_state.get(f"apercu_tableau_{campagne}")
    par_ligne = min(len(tableaux), CARTES_PAR_LIGNE)
    for debut in range(0, len(tableaux), par_ligne):
        colonnes = st.columns(par_ligne)
        for i, tableau in enumerate(tableaux[debut : debut + par_ligne]):
            with colonnes[i].container(border=True):
                lignes, nombre_colonnes = tableau.donnees.shape
                st.markdown(f"**{tableau.nom}**")
                st.caption(f"{tableau.chemin}  \n{lignes} lignes · {nombre_colonnes} colonnes")
                st.button(
                    "Aperçu",
                    icon=":material/visibility:",
                    width="stretch",
                    type="primary" if tableau.chemin == selection else "secondary",
                    key=f"voir_{campagne}_{tableau.nom}",
                    on_click=_choisir_apercu,
                    args=(campagne, tableau.chemin),
                )


def _apercu(campagne: str, tableaux: list[inventaire.Tableau]) -> None:
    selection = st.session_state.get(f"apercu_tableau_{campagne}")
    tableau = next((t for t in tableaux if t.chemin == selection), None)
    if tableau is None:
        return
    lignes = len(tableau.donnees)
    st.dataframe(tableau.donnees.head(config.APERCU_LIGNES), hide_index=True)
    st.caption(f"{tableau.nom} : {min(config.APERCU_LIGNES, lignes)} premières lignes sur {lignes}. Aperçu en lecture seule.")


def _taille(octets: int | None) -> str | None:
    if octets is None:
        return None
    if octets < 1024:
        return f"{octets} o"
    valeur, unite = (octets / 1024, "Ko") if octets < 1024**2 else (octets / 1024**2, "Mo")
    return f"{valeur:.1f} {unite}".replace(".", ",")


@st.dialog("Document", width="large")
def _document(campagne: str, chemin: str) -> None:
    st.caption(chemin)
    try:
        texte = inventaire.lire_texte(config.DONNEES / campagne / chemin)
    except OSError as erreur:
        st.error(f"Lecture impossible ({type(erreur).__name__}: {erreur})")
        return
    st.code(texte, language=None, wrap_lines=True)


def _inventaire(campagne: str, fichiers: list[inventaire.Fichier]) -> None:
    with st.expander("Inventaire des fichiers"):
        st.dataframe(
            pd.DataFrame(
                {
                    "Fichier": [f.chemin for f in fichiers],
                    "Statut": [f.statut for f in fichiers],
                    "Taille": [_taille(f.taille) for f in fichiers],
                    "Contenu": [f.contenu for f in fichiers],
                }
            ),
            hide_index=True,
        )
        for i, fichier in enumerate(fichiers):
            if fichier.contenu == inventaire.DOCUMENT_TEXTE:
                if st.button(f"Lire : {fichier.chemin}", key=f"lire_{campagne}_{i}"):
                    _document(campagne, fichier.chemin)
