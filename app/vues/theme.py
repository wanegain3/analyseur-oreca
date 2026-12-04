"""Bouton clair / sombre de la barre latérale."""

import streamlit as st
from streamlit import config as options_streamlit

from explorateur import config


def bouton() -> None:
    """Bascule le thème natif.

    `st.set_option` refuse les options de thème : on passe par la configuration interne de Streamlit.
    Le réglage vaut pour tout le serveur (application locale) et revient au clair à son redémarrage.
    """
    sombre = options_streamlit.get_option("theme.base") == "dark"
    libelle, icone = ("Mode clair", ":material/light_mode:") if sombre else ("Mode sombre", ":material/dark_mode:")
    if st.button(libelle, icon=icone, key="bouton_theme"):
        mode = "light" if sombre else "dark"
        for option, valeur in config.THEMES[mode].items():
            options_streamlit.set_option(option, valeur)
        # Le thème est envoyé au navigateur au début d'une exécution : il faut relancer.
        st.rerun()
