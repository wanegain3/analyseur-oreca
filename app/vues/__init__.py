"""Affichage Streamlit : une fonction render(campagne) par page."""

import streamlit as st


def ouvrir(nom: str) -> None:
    """Passe à une autre page de l'application."""
    st.switch_page(st.session_state["_pages"][nom])


def entete(titre: str, campagne: str | None) -> bool:
    """Affiche le titre de la page ; sans campagne, le message prévu. Renvoie True si une campagne est choisie."""
    st.title(titre, anchor=False)
    if campagne is None:
        st.info("Aucune campagne trouvée. Ajoutez un dossier de résultats dans `donnees/` puis cliquez sur Actualiser.")
        return False
    return True
