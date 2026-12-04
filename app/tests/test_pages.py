import pytest
from streamlit.testing.v1 import AppTest

from explorateur import config, inventaire, preparation, questionner
from outils import ecrire


@pytest.fixture
def campagne(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DONNEES", tmp_path / "donnees")
    monkeypatch.setattr(config, "PROFILS", tmp_path / "profils")
    dossier = tmp_path / "donnees" / "campagne_a"
    dossier.mkdir(parents=True)
    return dossier


def lancer():
    return AppTest.from_file("../app.py", default_timeout=30).run()


def test_page_donnees(campagne):
    lignes = "".join(f"{i},{i / 2}\n" for i in range(30))
    ecrire(campagne / "table.csv", "cle,valeur\n" + lignes)
    ecrire(campagne / "notice.md", "Notes de la nuit")
    ecrire(campagne / "vide.csv", "")
    ecrire(campagne.parent / "racine.txt")

    app = lancer()

    assert not app.exception
    assert [(m.label, m.value) for m in app.metric] == [
        ("Documents", "1"),
        ("Données disponibles", "1"),
        ("Lignes", "30"),
        ("Erreurs de lecture", "1"),
    ]
    assert any(c.value.startswith("Les fichiers posés directement") for c in app.caption)
    assert len(app.dataframe) == 1  # l'inventaire seul : aucun aperçu au départ

    app.button(key="voir_campagne_a_table").click().run()

    assert not app.exception
    assert len(app.dataframe[0].value) == config.APERCU_LIGNES
    assert any(c.value == "table : 20 premières lignes sur 30. Aperçu en lecture seule." for c in app.caption)

    app.button(key="lire_campagne_a_0").click().run()

    assert not app.exception
    assert app.code[0].value == "Notes de la nuit"


def test_page_donnees_sans_tableau(campagne):
    ecrire(campagne / "notice.md", "Notes")

    app = lancer()

    assert not app.exception
    assert app.info[0].value == "Aucun tableau exploitable dans cette campagne."


def page_preparer():
    def script():
        import streamlit as st

        from vues import preparer

        message = st.session_state.pop("_toast", None)
        if message:
            st.toast(message)
        preparer.render("campagne_a")

    return AppTest.from_function(script, default_timeout=30).run()


def sous_titres(app):
    return [s.value for s in app.subheader]


def test_preparer_associer_puis_annuler(campagne):
    ecrire(campagne / "essais.csv", "cle,x\n1,0.5\n2,1.5\n3,2.5\n")
    ecrire(campagne / "mesures.csv", "cle,v\n1,4.5\n1,5.5\n2,6.5\n")
    paire = "essais.csv + mesures.csv"

    app = page_preparer()

    assert not app.exception
    assert sous_titres(app) == ["Associations de tables", "Valeurs invalides", "Identifiants d'essais"]
    assert any(
        m.value == "**Proposition de rapprochement** · table essais + table mesures (relation un-à-plusieurs)"
        for m in app.markdown
    )

    app.button(key=f"associer_campagne_a_{paire}").click().run()

    assert not app.exception
    assert app.toast[0].value == "Tableaux associés."
    assert any(m.value == ":blue-badge[un-à-plusieurs]" for m in app.markdown)

    app.button(key="annuler_campagne_a_A1").click().run()

    assert not app.exception
    assert app.toast[0].value == "Rapprochement annulé."
    assert app.button(key=f"associer_campagne_a_{paire}")


def test_preparer_formulaire_cle_decimale_refusee(campagne):
    ecrire(campagne / "a.csv", "x,cle\n0.5,1\n1.5,2\n")
    ecrire(campagne / "b.csv", "cle,y\n1,4.5\n2,5.5\n")
    app = page_preparer()

    app.button(key="creer_campagne_a").click().run()

    assert not app.exception
    assert app.error[0].value == "« x » (a) est de type décimal : une clé doit contenir des entiers ou du texte."
    assert app.button(key="valider_formulaire_campagne_a").disabled

    app.selectbox(key="form_cp_campagne_a_a.csv").select("cle").run()

    assert not app.error
    assert app.success[0].value == "Relation un-à-un · 2 lignes conservées · 2 associées · 0 sans correspondance"

    app.button(key="valider_formulaire_campagne_a").click().run()

    assert not app.exception
    assert app.toast[0].value == "Association enregistrée."
    app.button(key="modifier_campagne_a_A1").click().run()
    assert not app.exception
    assert app.selectbox(key="form_cp_campagne_a_a.csv").value == "cle"
    assert app.button(key="valider_formulaire_campagne_a").label == "Enregistrer la modification"


def test_preparer_valeur_invalide_et_identifiant(campagne):
    valeur = config.VALEURS_SENTINELLES[0]
    ecrire(campagne / "table.csv", f"nom,x\na,1\nb,{valeur}\n")
    app = page_preparer()
    assert sous_titres(app) == ["Valeurs invalides", "Identifiants d'essais"]

    app.button(key=f"ignorer_campagne_a_table.csv_{valeur}").click().run()

    assert not app.exception
    assert "Propositions écartées" in sous_titres(app)
    app.button(key="reexaminer_campagne_a_0").click().run()
    app.button(key=f"appliquer_campagne_a_table.csv_{valeur}").click().run()
    assert not app.exception
    assert app.toast[0].value == "Correction appliquée."

    app.button(key="declarer_campagne_a").click().run()
    assert any(c.value == "Aucune cellule concernée par cette valeur." for c in app.caption)
    app.number_input(key="decl_v_campagne_a").set_value(1.0).run()
    assert app.success[0].value == "1 cellule(s) concernée(s) dans table (x)."
    app.button(key="ajouter_regle_campagne_a").click().run()
    assert app.toast[0].value == "Règle ajoutée."

    app.button(key="identifiant_campagne_a").click().run()
    app.button(key="definir_campagne_a").click().run()
    assert not app.exception
    assert app.toast[0].value == "Identifiant défini."


def test_compteur_de_propositions(campagne):
    ecrire(campagne / "a.csv", "cle,x\n1,0.5\n2,1.5\n")
    ecrire(campagne / "b.csv", "cle,y\n1,4.5\n2,5.5\n")

    app = lancer()

    assert not app.exception
    assert app.sidebar.markdown[-1].value == "**1 proposition(s) à examiner**"
    assert [b.label for b in app.sidebar.button] == ["↻ Actualiser", "Examiner", "Mode sombre"]
    assert any(b.label == "Examiner les propositions" for b in app.main.button)

    next(b for b in app.sidebar.button if b.label == "Examiner").click().run()

    assert not app.exception
    assert app.main.title[0].value == "Préparer les données"


ONGLETS = ["Tableaux", "Graphiques X/Y", "Distributions", "Comparateur", "Corrélations", "Agrégations", "Qualité"]


def page_explorer():
    def script():
        from vues import explorer

        explorer.render("campagne_a")

    return AppTest.from_function(script, default_timeout=30).run()


def ouvrir_onglet(app, nom):
    app.session_state["onglet_campagne_a"] = nom
    app.run()
    assert not app.exception, nom
    return app


def associer_campagne(campagne):
    valeur = config.VALEURS_SENTINELLES[0]
    ecrire(campagne / "essais.csv", "cle,x,config\n1,0.5,a\n2,1.5,a\n3,2.5,b\n4,3.5,b\n")
    ecrire(campagne / "mesures.csv", f"cle,v\n1,4.5\n1,5.5\n2,6.5\n3,8.5\n3,{valeur}\n")
    contenu = inventaire.charger_campagne(campagne, inventaire.signature(campagne))
    prep = preparation.charger_preparation(contenu)
    prep.confirmer("essais.csv", "cle", "mesures.csv", "cle", "suggérée")
    return prep


def test_explorer_sept_onglets_sur_une_source_associee(campagne):
    associer_campagne(campagne)

    app = page_explorer()

    assert not app.exception
    assert app.selectbox(key="source_campagne_a").value == "A1:resume"
    assert app.segmented_control(key="version_campagne_a").value == "Données corrigées"
    assert [t.label for t in app.tabs] == ONGLETS
    captions = [c.value for c in app.caption]
    assert "4 lignes conservées · 3 associées · 1 sans correspondance" in captions
    assert "Aucune correction confirmée : version identique aux données d'origine." in captions
    assert len(app.dataframe) == 1

    ouvrir_onglet(app, "Graphiques X/Y")
    assert app.selectbox(key="x_campagne_a_A1:resume").value == "v [mesures]"
    assert app.selectbox(key="y_campagne_a_A1:resume").value == "x [essais]"
    assert any(c.value.startswith("3 points tracés · 1 ligne(s) ignorée(s)") for c in app.caption)

    ouvrir_onglet(app, "Distributions")
    assert [m.label for m in app.metric][-7] == "Effectif"

    ouvrir_onglet(app, "Comparateur")
    assert app.selectbox(key="identifiant_campagne_a_A1:resume").value == "cle [essais]"
    assert len(app.dataframe) == 1

    ouvrir_onglet(app, "Corrélations")
    assert app.subheader[0].value == "Paires les plus corrélées"

    ouvrir_onglet(app, "Agrégations")
    assert app.selectbox(key="groupe_campagne_a_A1:resume").value == "config [essais]"

    ouvrir_onglet(app, "Qualité")
    assert [m.label for m in app.metric][-3:] == ["Lignes", "Lignes en double", "Valeurs invalidées"]
    assert "Aucune règle de nettoyage confirmée." in [c.value for c in app.caption]


def test_explorer_qualite_signale_puis_corrige(campagne):
    prep = associer_campagne(campagne)
    valeur = config.VALEURS_SENTINELLES[0]
    app = page_explorer()
    app.selectbox(key="source_campagne_a").select("mesures.csv").run()

    ouvrir_onglet(app, "Qualité")
    assert app.warning[0].value == (
        f"Valeurs à vérifier (souvent utilisées pour « pas de mesure ») : {valeur:g} dans v (1 cellule(s))."
    )

    prep.appliquer("mesures.csv", valeur)
    app.run()

    assert not app.exception
    assert not app.warning
    assert app.metric[-1].value == "1"
    assert f"Corrections confirmées : valeur {valeur} dans mesures (v)" in [c.value for c in app.caption]


def test_explorer_etats_vides(campagne):
    ecrire(campagne / "table.csv", "nom,groupe\na,u\nb,v\n")
    app = page_explorer()
    assert not app.exception

    attendus = {
        "Graphiques X/Y": "Au moins deux variables numériques sont nécessaires.",
        "Distributions": "Aucune variable numérique dans cette source.",
        "Corrélations": "Au moins deux mesures numériques variables sont nécessaires.",
        "Agrégations": "Aucune variable numérique dans cette source.",
    }
    for onglet, message in attendus.items():
        assert ouvrir_onglet(app, onglet).info[0].value.startswith(message)
    ouvrir_onglet(app, "Comparateur")
    assert app.info[0].value == "Ajoutez au moins un essai et une mesure."


def test_qualite_depuis_preparer_et_retour_vers_la_declaration(campagne):
    valeur = config.VALEURS_SENTINELLES[0]
    ecrire(campagne / "table.csv", f"nom,x\na,1\nb,{valeur}\n")
    app = lancer()
    next(b for b in app.sidebar.button if b.label == "Examiner").click().run()

    next(b for b in app.main.button if b.label == "Vérifier la qualité").click().run()

    assert not app.exception
    assert app.main.title[0].value == "Explorer les données"
    assert app.warning

    app.button(key="sentinelles_campagne_a_table.csv").click().run()

    assert not app.exception
    assert app.main.title[0].value == "Préparer les données"
    assert app.selectbox(key="decl_t_campagne_a").value == "table.csv"


@pytest.fixture
def claude(monkeypatch):
    """Claude simulé : mémorise les textes envoyés et renvoie `retour`."""

    class Simule:
        envois = []
        retour = {"reponse": "Réponse simulée", "erreur": None}

        def __call__(self, texte, **options):
            self.envois.append(texte)
            return self.retour

    simule = Simule()
    simule.envois = []
    monkeypatch.setattr(questionner, "envoyer", simule)
    monkeypatch.setattr(questionner, "verifier_cli", lambda: "claude-simule")
    return simule


def page_questionner():
    def script():
        import streamlit as st

        from vues import questionner

        message = st.session_state.pop("_toast", None)
        if message:
            st.toast(message)
        questionner.render("campagne_a")

    app = AppTest.from_function(script, default_timeout=30).run()
    assert not app.exception
    return app


def bouton(app, nom):
    return app.button(key=f"q_{nom}_campagne_a")


def saisir(app, texte):
    app.text_area(key="q_msg_campagne_a").input(texte).run()
    return app


@pytest.fixture
def essais(campagne):
    ecrire(campagne / "essais.csv", "cle,effort\n1,0.5\n2,1.5\n3,2.5\n")
    return campagne


def test_questionner_page_initiale_et_suggestion_sans_envoi(essais, claude):
    app = page_questionner()

    assert app.title[0].value == "Questionner l'IA sur les données"
    assert app.subheader[0].value == "Posez-moi vos questions"
    assert not bouton(app, "envoyer").disabled

    app.button(key="q_suggestion_campagne_a_1").click().run()

    assert not app.exception
    assert app.text_area(key="q_msg_campagne_a").value.startswith("Quels contrôles qualité appliquer au tableau essais")
    assert app.multiselect(key="q_tabs_campagne_a").value == ["essais.csv"]
    assert app.multiselect(key="q_cols_campagne_a_essais.csv").value == ["cle", "effort"]
    assert claude.envois == []


def test_questionner_envoi_reussi_vide_le_brouillon(essais, claude):
    app = saisir(page_questionner(), "Bonjour")
    app.multiselect(key="q_tabs_campagne_a").select("essais.csv").run()
    app.checkbox(key="q_noms_campagne_a").check().run()

    bouton(app, "envoyer").click().run()

    assert not app.exception
    assert len(claude.envois) == 1 and "### Tableau A" in claude.envois[0]
    assert app.session_state["conv_campagne_a"][0]["texte"] == claude.envois[0]
    assert app.session_state["aliases_campagne_a"]["tableaux"] == {"essais.csv": "Tableau A"}
    assert any(m.value == "Réponse simulée" for m in app.markdown)
    assert app.text_area(key="q_msg_campagne_a").value == ""
    assert app.multiselect(key="q_tabs_campagne_a").value == []
    assert app.checkbox(key="q_noms_campagne_a").value is True
    assert app.checkbox(key="q_hist_campagne_a").label == "Inclure l'historique (2 derniers messages)"

    saisir(app, "Et ensuite ?")
    bouton(app, "envoyer").click().run()
    assert "Utilisateur : Bonjour\nClaude : Réponse simulée" in claude.envois[1]


def test_questionner_echec_conserve_le_brouillon(essais, claude):
    claude.retour = {"reponse": None, "erreur": "Claude Code a renvoyé une réponse vide."}
    app = saisir(page_questionner(), "Bonjour")
    app.multiselect(key="q_tabs_campagne_a").select("essais.csv").run()

    bouton(app, "envoyer").click().run()

    assert not app.exception
    assert app.error[0].value == "Claude Code a renvoyé une réponse vide."
    assert app.toast[0].value == "Envoi impossible : le message est conservé."
    assert app.text_area(key="q_msg_campagne_a").value == "Bonjour"
    assert app.multiselect(key="q_tabs_campagne_a").value == ["essais.csv"]
    assert "conv_campagne_a" not in app.session_state
    app.run()
    assert len(claude.envois) == 1  # aucun renvoi sans nouveau clic


def test_questionner_message_vide(essais, claude):
    app = page_questionner()

    bouton(app, "envoyer").click().run()

    assert app.toast[0].value == "Saisissez un message."
    assert not app.error
    assert claude.envois == []


def test_questionner_plafond_depasse(essais, claude, monkeypatch):
    monkeypatch.setattr(config, "PROMPT_MAX_OCTETS", 10)

    app = saisir(page_questionner(), "Bonjour")

    assert app.error[0].value.startswith("Message trop volumineux :")
    assert bouton(app, "envoyer").disabled


def test_questionner_cli_absente(essais, claude, monkeypatch):
    monkeypatch.setattr(questionner, "verifier_cli", lambda: None)

    app = saisir(page_questionner(), "Bonjour")

    assert app.warning[0].value == questionner.INDISPONIBLE
    assert bouton(app, "envoyer").disabled
    bouton(app, "voir").click().run()
    assert not app.exception
    assert bouton(app, "apercu_envoyer").disabled


def test_questionner_apercu_identique_a_l_envoi_direct(essais, claude):
    app = saisir(page_questionner(), "Bonjour")

    bouton(app, "voir").click().run()

    apercu = app.text_area(key="q_apercu_campagne_a_1").value
    assert claude.envois == []
    bouton(app, "envoyer").click().run()
    assert claude.envois == [apercu]


def test_questionner_envoi_depuis_l_apercu_modifie(essais, claude):
    app = saisir(page_questionner(), "Bonjour")
    bouton(app, "voir").click().run()
    app.text_area(key="q_apercu_campagne_a_1").input("Texte retouché").run()

    bouton(app, "apercu_envoyer").click().run()

    assert not app.exception
    assert claude.envois == ["Texte retouché"]
    assert any(c.value == "Texte modifié dans l'aperçu" for c in app.caption)


def test_questionner_effacement(essais, claude):
    app = saisir(page_questionner(), "Bonjour")
    bouton(app, "envoyer").click().run()
    saisir(app, "brouillon")

    bouton(app, "effacer").click().run()

    assert not app.exception
    assert app.toast[0].value == "Conversation effacée."
    assert "conv_campagne_a" not in app.session_state
    assert app.text_area(key="q_msg_campagne_a").value == ""
    assert app.subheader[0].value == "Posez-moi vos questions"
