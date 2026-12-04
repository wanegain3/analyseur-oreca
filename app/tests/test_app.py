import pytest
from streamlit import config as options_streamlit
from streamlit.testing.v1 import AppTest

from explorateur import config
from outils import ecrire

SANS_CAMPAGNE = "Aucune campagne trouvée."


@pytest.fixture
def dossiers(tmp_path, monkeypatch):
    donnees = tmp_path / "donnees"
    donnees.mkdir()
    monkeypatch.setattr(config, "DONNEES", donnees)
    monkeypatch.setattr(config, "PROFILS", tmp_path / "profils")
    return donnees


def lancer():
    return AppTest.from_file("../app.py", default_timeout=30).run()


def test_application_sans_campagne(dossiers):
    app = lancer()

    assert not app.exception
    assert app.sidebar.title[0].value == "Explorateur de données"
    assert app.main.title[0].value == "Récupérer les données"
    assert app.info[0].value.startswith(SANS_CAMPAGNE)
    assert app.sidebar.selectbox(key="campagne").options == []


def test_application_avec_campagne(dossiers):
    ecrire(dossiers / "campagne_a" / "table.csv")

    app = lancer()

    assert not app.exception
    assert app.main.title[0].value == "Récupérer les données"
    assert not app.info
    selection = app.sidebar.selectbox(key="campagne")
    assert selection.options == ["campagne a"]
    assert selection.value == "campagne_a"
    assert app.sidebar.button[0].label == "↻ Actualiser"
    assert app.sidebar.markdown[-1].value == "Prêt pour l'exploration"


@pytest.mark.parametrize(
    "module, titre",
    [
        ("donnees", "Récupérer les données"),
        ("preparer", "Préparer les données"),
        ("explorer", "Explorer les données"),
        ("questionner", "Questionner l'IA sur les données"),
    ],
)
def test_vue_sans_campagne(module, titre):
    def script(nom):
        from importlib import import_module

        import_module(f"vues.{nom}").render(None)

    app = AppTest.from_function(script, args=(module,), default_timeout=30).run()

    assert not app.exception
    assert app.title[0].value == titre
    assert app.info[0].value.startswith(SANS_CAMPAGNE)


def test_bouton_theme(dossiers):
    initiales = {option: options_streamlit.get_option(option) for option in config.THEMES["light"]}
    try:
        options_streamlit.set_option("theme.base", "light")
        app = lancer()

        app.sidebar.button(key="bouton_theme").click().run()

        assert not app.exception
        assert options_streamlit.get_option("theme.base") == "dark"
        assert app.sidebar.button(key="bouton_theme").label == "Mode clair"

        app.sidebar.button(key="bouton_theme").click().run()

        assert options_streamlit.get_option("theme.base") == "light"
        assert app.sidebar.button(key="bouton_theme").label == "Mode sombre"
    finally:
        for option, valeur in initiales.items():
            options_streamlit.set_option(option, valeur)
