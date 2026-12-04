import subprocess

import pytest

from explorateur import config, questionner
from outils import preparer

SENTINELLE = config.VALEURS_SENTINELLES[0]


@pytest.fixture(autouse=True)
def profils(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "PROFILS", tmp_path / "profils")


@pytest.fixture
def prep(tmp_path):
    return preparer(
        tmp_path,
        {
            "essais.csv": "repere,effort\nP-a,1.5\nP-b,2.5\nP-c,3.5\n",
            "sondes.csv": f"essai,pression\nP-b,10\nP-b,20\nP-a,{SENTINELLE}\n",
        },
    )


def associer(prep):
    prep.confirmer("essais.csv", "repere", "sondes.csv", "essai", "suggérée")


def test_modele_resume(prep):
    resultat = questionner.composer({"question": " Que voir ? ", "tableaux": ["essais.csv"]}, prep)

    assert resultat["erreurs"] == []
    assert resultat["texte"] == (
        "CONTEXTE\nCampagne : campagne_a\n\n"
        "QUESTION\nQue voir ?\n\n"
        "DONNÉES JOINTES À CE MESSAGE\n"
        "Profils calculés localement. Les tableaux sont indépendants : aucun rapprochement implicite.\n\n"
        "### essais — 3 lignes au total\n"
        "Version : données d'origine (aucune correction confirmée)\n"
        "Résumé des colonnes :\n"
        "- repere (texte) : 3/3 renseignées, 3 distinctes, valeurs uniques\n"
        "- effort (décimal) : 3/3 renseignées, 3 distinctes, min 1.5, max 3.5, moyenne 2.5"
    )
    assert resultat["octets"] == len(resultat["texte"].encode("utf-8"))
    assert (resultat["tableaux"], resultat["colonnes"], resultat["lignes"], resultat["historique"]) == (1, 2, 0, 0)


def test_message_seul(prep):
    assert questionner.composer({"question": "Bonjour"}, prep)["texte"] == (
        "CONTEXTE\nCampagne : campagne_a\n\nQUESTION\nBonjour"
    )
    assert questionner.composer({}, prep)["erreurs"] == ["Saisissez un message."]


def test_plage_sur_donnees_corrigees(prep):
    prep.appliquer("sondes.csv", SENTINELLE)
    etat = {"question": "q", "tableaux": ["sondes.csv"], "mode": questionner.MODE_PLAGE, "debut": 2, "fin": 50}

    resultat = questionner.composer(etat, prep)

    assert resultat["erreurs"] == []
    assert "Version : données corrigées (valeurs invalides confirmées remplacées par des cellules vides)" in resultat["texte"]
    assert resultat["texte"].endswith("Lignes 2 à 3 incluses (2) au format CSV :\n```csv\nessai,pression\nP-b,20\nP-a,\n```")
    assert resultat["lignes"] == 2


def test_toutes_les_lignes_et_colonne_unique(prep):
    prep.appliquer("sondes.csv", SENTINELLE)
    etat = {
        "question": "q",
        "tableaux": ["sondes.csv"],
        "colonnes": {"sondes.csv": ["pression"]},
        "mode": questionner.MODE_TOUTES,
    }

    resultat = questionner.composer(etat, prep)

    assert resultat["texte"].endswith('Toutes les lignes (3) au format CSV :\n```csv\npression\n10\n20\n""\n```')


@pytest.mark.parametrize(
    "modifications, message",
    [
        (
            {"mode": questionner.MODE_PLAGE, "debut": 3, "fin": 2},
            "Plage invalide : indiquez une première ligne ≥ 1 et une dernière ligne ≥ première.",
        ),
        ({"mode": questionner.MODE_PLAGE, "debut": 1, "fin": 501}, "Plage trop longue : 500 lignes au maximum par tableau."),
        ({"mode": questionner.MODE_PLAGE, "debut": 9, "fin": 10}, "essais ne contient que 3 lignes."),
        ({"colonnes": {"essais.csv": []}}, "Sélectionnez au moins une colonne pour essais."),
    ],
)
def test_erreurs_de_selection(prep, modifications, message):
    etat = {"question": "q", "tableaux": ["essais.csv"]} | modifications

    assert questionner.composer(etat, prep)["erreurs"] == [message]


def test_plafonds_chiffres_sans_troncature(prep, monkeypatch):
    monkeypatch.setattr(config, "TOUTES_MAX_LIGNES", 2)
    monkeypatch.setattr(config, "PROMPT_MAX_OCTETS", 10)

    resultat = questionner.composer(
        {"question": "q", "tableaux": ["essais.csv"], "mode": questionner.MODE_TOUTES}, prep
    )

    assert resultat["erreurs"] == [
        "« Toutes les lignes » représente 3 lignes (maximum 2) : utilisez une plage, moins de tableaux ou le résumé.",
        f"Message trop volumineux : {resultat['octets']} octets sur 10. Retirez des colonnes ou des lignes.",
    ]
    assert "P-c,3.5" in resultat["texte"]


def test_masquage_des_cles_et_alias_stables(prep):
    associer(prep)
    etat = {
        "question": "Comparer Effort de essais.csv et sondes dans campagne a, effort_total exclu",
        "tableaux": ["sondes.csv", "essais.csv"],
        "mode": questionner.MODE_TOUTES,
        "masquer_noms": True,
        "masquer_colonnes": True,
    }

    premier = questionner.composer(etat, prep)

    assert premier["question_transmise"] == (
        "Comparer Colonne 1 de Tableau A et Tableau B dans (nom masqué), effort_total exclu"
    )
    texte = premier["texte"]
    for nom in ("essais", "sondes", "campagne", "repere", "pression", "P-a", "P-b", "P-c"):
        assert nom not in texte
    assert "Campagne : (nom masqué)" in texte
    # P-b puis P-a dans la table secondaire, mêmes alias dans la principale.
    assert "ID-001,10\nID-001,20\nID-002," in texte
    assert "ID-002,1.5\nID-001,2.5\nID-003,3.5" in texte

    suivant = questionner.composer(etat | {"aliases": premier["aliases"], "tableaux": ["essais.csv"]}, prep)
    assert "### Tableau A — 3 lignes au total" in suivant["texte"]
    assert "ID-002,1.5\nID-001,2.5\nID-003,3.5" in suivant["texte"]
    assert suivant["aliases"] == premier["aliases"]


def test_cle_numerique_sans_statistiques_si_remplacee(tmp_path):
    prep = preparer(tmp_path, {"a.csv": "n,x\n1,5\n2,6\n", "b.csv": "n,y\n1,7\n1,8\n"})
    prep.confirmer("a.csv", "n", "b.csv", "n", "suggérée")
    etat = {"question": "q", "tableaux": ["a.csv", "b.csv"]}

    remplacee = questionner.composer(etat, prep)["texte"]
    en_clair = questionner.composer(etat | {"remplacer_ids": False}, prep)["texte"]

    assert "- n (entier) : 2/2 renseignées, 2 distinctes, identifiant" in remplacee
    assert "- n (entier) : 2/2 renseignées, 1 distinctes\n" in remplacee
    assert "- n (entier) : 2/2 renseignées, 1 distinctes, min 1, max 1, moyenne 1" in en_clair


def test_historique_sans_donnees(prep):
    messages = [{"question_transmise": f"q{i}", "reponse": f"r{i}"} for i in range(8)]

    resultat = questionner.composer({"question": "suite", "messages": messages}, prep)

    assert resultat["historique"] == config.HISTORIQUE_MAX_MESSAGES
    assert "HISTORIQUE (10 derniers messages, sans les données jointes précédemment)\nUtilisateur : q3\nClaude : r3" in resultat["texte"]
    assert "DONNÉES JOINTES" not in resultat["texte"]
    assert questionner.composer({"question": "s", "messages": messages, "inclure_historique": False}, prep)["historique"] == 0


class Executeur:
    """Remplace `subprocess.run` : aucun appel réel."""

    def __init__(self, sortie=b"", code=0, erreurs=b"", exception=None):
        self.resultat = subprocess.CompletedProcess([], code, sortie, erreurs)
        self.exception = exception
        self.appels = []

    def __call__(self, commande, **options):
        self.appels.append((commande, options))
        if self.exception:
            raise self.exception
        return self.resultat


def test_commande_exacte():
    executeur = Executeur(sortie="  Réponse é\r\nsuite \n".encode("utf-8"))

    retour = questionner.envoyer("ligne 1\nligne é", executeur=executeur, exe="claude-simule")

    assert retour == {"reponse": "Réponse é\nsuite", "erreur": None}
    [(commande, options)] = executeur.appels
    assert commande == [
        "claude-simule", "-p", "--safe-mode", "--tools", "", "--strict-mcp-config", "--no-session-persistence",
        "--output-format", "text", "--system-prompt", config.CONSIGNES_CLAUDE,
    ]  # fmt: skip
    assert options["input"] == "ligne 1\nligne é".encode("utf-8")
    assert options["shell"] is False and options["capture_output"] is True
    assert options["timeout"] == config.CLAUDE_TIMEOUT_S
    dossier = options["cwd"].resolve()
    assert dossier.name == "explorateur-claude"
    assert not dossier.is_relative_to(config.APP_DIR)


@pytest.mark.parametrize(
    "executeur, message",
    [
        (Executeur(code=1, erreurs=b"connexion requise " + b"x" * 300), "Claude Code a renvoyé une erreur : connexion requise " + "x" * 182),
        (Executeur(exception=subprocess.TimeoutExpired("claude", 1)), f"Claude Code n'a pas répondu en {config.CLAUDE_TIMEOUT_S} s"),
        (Executeur(sortie=b" \n "), "Claude Code a renvoyé une réponse vide."),
        (Executeur(exception=FileNotFoundError()), questionner.INDISPONIBLE),
    ],
)
def test_echecs_sans_reponse(executeur, message):
    assert questionner.envoyer("q", executeur=executeur, exe="claude-simule") == {"reponse": None, "erreur": message}


def test_cli_introuvable_ou_trop_ancienne(monkeypatch):
    monkeypatch.setattr(questionner.shutil, "which", lambda nom: None)
    assert questionner.verifier_cli(Executeur()) is None
    assert questionner.envoyer("q", executeur=Executeur())["erreur"] == questionner.INDISPONIBLE

    monkeypatch.setattr(questionner.shutil, "which", lambda nom: "claude-simule")
    complete = " ".join(questionner.OPTIONS_REQUISES).encode()
    assert questionner.verifier_cli(Executeur(sortie=complete)) == "claude-simule"
    assert questionner.verifier_cli(Executeur(sortie=b"--tools --system-prompt")) is None
    assert questionner.verifier_cli(Executeur(exception=OSError())) is None


def echange(prep, etat, reponse):
    resultat = questionner.composer(etat, prep)
    assert resultat["erreurs"] == []
    message = {
        "question": etat["question"],
        "question_transmise": resultat["question_transmise"],
        "texte": resultat["texte"],
        "octets": resultat["octets"],
        "lignes": resultat["lignes"],
        "reponse": reponse,
    }
    return resultat, message


def test_deux_tours_puis_export(prep):
    associer(prep)
    etat = {
        "question": "Analyse essais",
        "tableaux": ["essais.csv"],
        "mode": questionner.MODE_TOUTES,
        "masquer_noms": True,
    }
    premier, message = echange(prep, etat, "Avis ```code```")

    second, suite = echange(
        prep,
        {"question": "Et sondes ?", "masquer_noms": True, "messages": [message], "aliases": premier["aliases"]},
        "Suite",
    )

    assert "Utilisateur : Analyse Tableau A\nClaude : Avis" in second["texte"]
    for interdit in ("essais", "sondes", "campagne_a", "DONNÉES JOINTES", "ID-001,"):
        assert interdit not in second["texte"]

    export = questionner.exporter_markdown("campagne_a", [message, suite])

    assert export.startswith("# Conversation · campagne_a\n\n## Échange 1\n\n**Question**\n\nAnalyse essais\n\n<details>\n")
    assert f"<summary>Prompt transmis · {premier['octets']} octets · contient des lignes de données</summary>" in export
    # Le bloc CSV du premier échange contient trois backticks : la clôture en compte un de plus.
    assert f"````text\n{message['texte']}\n````\n\n</details>\n\n**Réponse**\n\nAvis ```code```" in export
    assert f"````text\n{suite['texte']}\n````" in export  # la réponse reprise contient trois backticks
    assert export.endswith("**Réponse**\n\nSuite\n")


@pytest.mark.parametrize("texte, cloture", [("sans repère", "```"), ("a ````` b", "``````")])
def test_cloture_de_l_export(texte, cloture):
    message = {"question": "q", "texte": texte, "octets": 1, "lignes": 0, "reponse": "r"}

    export = questionner.exporter_markdown("c", [message])

    assert f"<summary>Prompt transmis · 1 octets</summary>\n\n{cloture}text\n{texte}\n{cloture}\n\n</details>" in export


def test_erreurs_de_l_apercu(prep, monkeypatch):
    resultat = questionner.composer({}, prep)

    assert questionner.erreurs_apercu(resultat, resultat["texte"]) == ["Saisissez un message."]
    assert questionner.erreurs_apercu(resultat, "texte ajouté") == ["Saisissez un message."]
    assert questionner.erreurs_apercu(resultat, "  ") == ["Saisissez un message."] * 2

    monkeypatch.setattr(config, "PROMPT_MAX_OCTETS", 10)
    long = questionner.composer({"question": "une question"}, prep)
    assert questionner.erreurs_apercu(long, "court") == []
    assert questionner.erreurs_apercu(long, "é" * 6) == [
        "Message trop volumineux : 12 octets sur 10. Retirez des colonnes ou des lignes."
    ]


def test_suggestions(prep):
    associer(prep)

    pistes, qualite, facteurs = questionner.suggestions(prep)

    assert pistes[2] == ["essais.csv", "sondes.csv"]
    assert qualite[1] == "Quels contrôles qualité appliquer au tableau essais avant de l'analyser ?"
    assert facteurs[1] == "Quelles variables semblent influencer effort et comment le vérifier ?"
    assert facteurs[2] == ["essais.csv", "sondes.csv"]


def test_affichage_sans_image_ni_grand_titre():
    reponse = "# Titre\n![x](http://exemple.invalid/a.png)\n```\n# commentaire\n```\n#### Fin"

    assert questionner.markdown_affichable(reponse) == (
        "##### Titre\n\\![x](http://exemple.invalid/a.png)\n```\n# commentaire\n```\n##### Fin"
    )
