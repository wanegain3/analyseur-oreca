"""Point d'entrée : configuration de la page, barre latérale et navigation (interface.md § 2)."""

from functools import partial

import streamlit as st

from explorateur import config, inventaire, preparation
from vues import donnees, explorer, ouvrir, preparer, questionner, theme


def creer_page(vue, nom: str, **options):
    """Page Streamlit qui transmet la campagne courante à la vue."""
    afficher = partial(lambda v: v.render(st.session_state.get("campagne")), vue)
    return st.Page(afficher, title=vue.TITRE, url_path=nom, **options)


st.set_page_config(page_title="Explorateur de données", layout="wide")

pages = {
    "donnees": creer_page(donnees, "donnees", default=True),
    "preparer": creer_page(preparer, "preparer"),
    "explorer": creer_page(explorer, "explorer"),
    "questionner": creer_page(questionner, "questionner"),
}
st.session_state["_pages"] = pages

navigation = st.navigation(list(pages.values()), position="top")

message = st.session_state.pop("_toast", None)
if message:
    st.toast(message)

campagnes = inventaire.lister_campagnes(config.DONNEES)

with st.sidebar:
    st.title("Explorateur de données", anchor=False)

    # La campagne choisie est restaurée après un st.switch_page.
    if "campagne" not in st.session_state and st.session_state.get("_campagne_memorisee") in campagnes:
        st.session_state["campagne"] = st.session_state["_campagne_memorisee"]
    if st.session_state.get("campagne") not in campagnes:
        st.session_state.pop("campagne", None)
    st.selectbox(
        "Campagne",
        campagnes,
        key="campagne",
        format_func=lambda n: n.replace("_", " "),
        placeholder="Aucune campagne",
    )
    st.session_state["_campagne_memorisee"] = st.session_state.get("campagne")

    if st.button("↻ Actualiser"):
        st.cache_data.clear()
        st.rerun()

    campagne = st.session_state.get("campagne")
    attente = preparation.charger_preparation(donnees.charger(campagne)).nombre_propositions() if campagne else 0
    if attente:
        st.markdown(f"**{attente} proposition(s) à examiner**")
        if st.button("Examiner"):
            ouvrir("preparer")
    else:
        st.markdown("Prêt pour l'exploration")

    theme.bouton()

navigation.run()
