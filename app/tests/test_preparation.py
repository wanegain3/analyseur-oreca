import json

import pytest

from explorateur import config, preparation
from outils import ecrire, preparer

SENTINELLE = config.VALEURS_SENTINELLES[0]


@pytest.fixture(autouse=True)
def profils(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "PROFILS", tmp_path / "profils")


def un_un(tmp_path):
    return preparer(
        tmp_path,
        {
            "essais.csv": "cle,x\n1,10\n2,20\n3,30\n4,40\n",
            "reglages.csv": "cle,y\n1,0.5\n2,1.5\n3,2.5\n",
        },
    )


def un_plusieurs(tmp_path):
    return preparer(
        tmp_path,
        {
            "essais.csv": "cle,x\n1,10\n2,20\n3,30\n",
            "mesures.csv": "cle,v\n1,1\n1,3\n2,5\n2,7\n2,9\n",
        },
    )


def test_association_un_un_et_effectifs(tmp_path):
    prep = un_un(tmp_path)

    [carte] = prep.propositions_association()
    [candidat] = carte.candidats
    e = candidat.evaluation

    assert carte.paire == "essais.csv + reglages.csv"
    assert (candidat.principale, candidat.secondaire) == ("essais.csv", "reglages.csv")
    assert (e.relation, e.lignes, e.associees, e.sans_correspondance, e.absentes) == ("1-1", 4, 3, 1, 0)
    assert not prep.fichier.exists()  # aucun profil tant qu'aucune décision n'est prise


def test_association_un_plusieurs(tmp_path):
    prep = un_plusieurs(tmp_path)

    [candidat] = prep.propositions_association()[0].candidats
    e = candidat.evaluation

    assert (candidat.principale, e.relation, e.max_par_cle, e.sans_correspondance) == ("essais.csv", "1-N", 3, 1)


def test_plusieurs_plusieurs_ni_suggeree_ni_creee(tmp_path):
    prep = preparer(tmp_path, {"a.csv": "k,x\n1,5\n1,5\n2,5\n", "b.csv": "k,y\n1,7\n1,7\n2,7\n"})

    assert prep.propositions_association() == []
    assert prep.evaluer("a.csv", "k", "b.csv", "k").code == "NN"
    with pytest.raises(ValueError, match="l'une des deux doit être unique"):
        prep.confirmer("a.csv", "k", "b.csv", "k", "manuelle")


@pytest.mark.parametrize(
    "arguments, code, message",
    [
        (("mesures.csv", "cle", "essais.csv", "cle"), "INVERSER", "La clé est unique dans essais, pas dans mesures : inversez les tables."),
        (("essais.csv", "cle", "essais.csv", "cle"), "MEME_TABLE", "Choisissez deux tableaux différents."),
        (("essais.csv", "d", "mesures.csv", "cle"), "TYPE", "« d » (essais) est de type décimal : une clé doit contenir des entiers ou du texte."),
        (("essais.csv", "t", "mesures.csv", "cle"), "TYPE", "Types différents : « t » (texte) et « cle » (entier)."),
        (("essais.csv", "n", "mesures.csv", "cle"), "AUCUNE_VALEUR", "Aucune valeur commune entre les deux clés."),
    ],
)
def test_refus_du_moteur(tmp_path, arguments, code, message):
    prep = preparer(
        tmp_path,
        {"essais.csv": "cle,d,t,n\n1,0.5,a,100\n2,1.5,b,200\n", "mesures.csv": "cle,v\n1,1\n1,3\n2,5\n"},
    )

    resultat = prep.evaluer(*arguments)

    assert (resultat.code, resultat.message) == (code, message)


def test_plusieurs_cles_sur_une_seule_carte(tmp_path):
    prep = preparer(tmp_path, {"a.csv": "k,m\n1,x\n2,y\n", "b.csv": "k,m\n1,x\n2,y\n"})

    [carte] = prep.propositions_association()

    assert [c.cle_principale for c in carte.candidats] == ["k", "m"]


def test_couverture_insuffisante(tmp_path):
    prep = preparer(tmp_path, {"a.csv": "k,x\n1,0.5\n2,0.5\n", "b.csv": "k,y\n1,0.5\n8,0.5\n9,0.5\n"})

    assert prep.propositions_association() == []


def test_confirmer_recharger_annuler(tmp_path):
    prep = un_un(tmp_path)
    prep.confirmer("essais.csv", "cle", "reglages.csv", "cle", "suggérée")

    relue = preparation.Preparation(prep.campagne, prep.tableaux, preparation.charger_profil(prep.fichier), prep.fichier)

    [association] = relue.associations_actives()
    assert (association["id"], association["relation"], association["origine"]) == ("A1", "1-1", "suggérée")
    assert relue.identifiants_actifs() == {"essais.csv": {"colonne": "cle", "origine": "association:A1"}}
    assert relue.propositions_association() == []
    with pytest.raises(ValueError, match="déjà associés"):
        relue.confirmer("essais.csv", "cle", "reglages.csv", "cle", "manuelle")

    relue.annuler("A1")

    final = preparation.charger_profil(prep.fichier)
    assert final["associations"] == [] and final["identifiants"] == {}
    assert [e["texte"] for e in final["journal"]] == [
        "Association confirmée : essais + reglages (clé cle)",
        "Association annulée : essais + reglages",
    ]


def test_modifier_garde_l_identifiant_et_annuler_garde_le_manuel(tmp_path):
    prep = un_un(tmp_path)
    prep.definir_identifiant("essais.csv", "x")
    prep.confirmer("essais.csv", "cle", "reglages.csv", "cle", "suggérée")

    assert prep.confirmer("essais.csv", "cle", "reglages.csv", "cle", "manuelle", "A1") == "A1"
    prep.annuler("A1")

    assert prep.identifiants_actifs() == {"essais.csv": {"colonne": "x", "origine": "manuelle"}}


def test_refuser_et_reexaminer(tmp_path):
    prep = un_un(tmp_path)

    prep.refuser("essais.csv + reglages.csv")

    assert prep.propositions_association() == []
    [ecartee] = prep.ecartees()
    assert (ecartee.type, ecartee.libelle) == ("Association", "essais + reglages")
    prep.reexaminer_association(ecartee.reference)
    assert len(prep.propositions_association()) == 1


def test_decisions_disparues_ignorees_mais_conservees(tmp_path):
    un_un(tmp_path).confirmer("essais.csv", "cle", "reglages.csv", "cle", "suggérée")
    (tmp_path / "campagne_a" / "reglages.csv").unlink()

    prep = preparer(tmp_path, {})

    assert prep.associations_actives() == []
    assert prep.nombre_ignorees() == 1
    assert len(prep.profil["associations"]) == 1


def test_profil_corrompu_mis_de_cote(tmp_path):
    ecrire(config.PROFILS / "campagne_a.json", "{pas du json")

    prep = un_un(tmp_path)

    assert prep.profil == preparation.profil_vide()
    assert (config.PROFILS / "campagne_a.corrompu.json").exists()
    assert not prep.fichier.exists()


def avec_sentinelles(tmp_path, sentinelle=SENTINELLE):
    return preparer(
        tmp_path,
        {
            "a.csv": f"i,x,y,t\n1,{sentinelle},2,u\n2,3,{sentinelle},v\n3,5000,{sentinelle},w\n",
            "b.csv": f"j,z\n10,1.5\n11,{sentinelle}\n",
        },
    )


def test_une_proposition_par_tableau_et_par_valeur(tmp_path):
    prep = avec_sentinelles(tmp_path)

    propositions = prep.propositions_correction()

    assert [(p.tableau, p.valeur, p.colonnes, p.cellules) for p in propositions] == [
        ("a.csv", SENTINELLE, ["x", "y"], 3),
        ("b.csv", SENTINELLE, ["z"], 1),
    ]


def test_liste_des_sentinelles_personnalisable(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "VALEURS_SENTINELLES", (5000,))

    [proposition] = avec_sentinelles(tmp_path).propositions_correction()

    assert (proposition.valeur, proposition.colonnes, proposition.cellules) == (5000, ["x"], 1)


def test_correction_en_version_corrigee_seulement(tmp_path):
    prep = avec_sentinelles(tmp_path)

    prep.appliquer("a.csv", SENTINELLE)

    assert prep.donnees("a.csv", False)["y"].isna().sum() == 0
    corrigees = prep.donnees("a.csv", True)
    assert corrigees["y"].isna().tolist() == [False, True, True]
    assert corrigees["y"].dtype == "Int64"
    assert prep.profils("a.csv", True)["y"].type == "entier"
    assert len(corrigees) == 3
    assert [p.tableau for p in prep.propositions_correction()] == ["b.csv"]

    prep.retirer("a.csv", SENTINELLE, ["x", "y"])
    assert prep.donnees("a.csv", True)["y"].isna().sum() == 0


def test_ignorer_reexaminer_et_declarer(tmp_path):
    prep = avec_sentinelles(tmp_path)

    prep.ignorer("b.csv", SENTINELLE)
    assert [p.tableau for p in prep.propositions_correction()] == ["a.csv"]
    prep.reexaminer_correction(prep.ecartees()[0].reference)
    assert len(prep.propositions_correction()) == 2

    with pytest.raises(ValueError, match="Choisissez une colonne numérique."):
        prep.declarer("a.csv", "t", 1)
    with pytest.raises(ValueError, match="Aucune cellule concernée"):
        prep.declarer("a.csv", "x", 123456)
    prep.declarer("a.csv", "x", 5000.0)
    assert prep.compter("a.csv", "x", 5000.0) == 0
    assert prep.profil["corrections"][0]["valeur"] == 5000
    assert json.loads(prep.fichier.read_text(encoding="utf-8"))["corrections"][0]["origine"] == "manuelle"


def test_identifiant_invalide(tmp_path):
    prep = un_plusieurs(tmp_path)

    with pytest.raises(ValueError, match="à valeurs uniques"):
        prep.definir_identifiant("mesures.csv", "cle")


def test_sources_un_plusieurs(tmp_path):
    prep = un_plusieurs(tmp_path)
    prep.confirmer("essais.csv", "cle", "mesures.csv", "cle", "suggérée")

    sources = prep.sources()

    assert [s.libelle for s in sources] == [
        "essais · 3 lignes",
        "mesures · 5 lignes",
        "essais + mesures · une ligne par cle (mesures résumées)",
        "essais + mesures · une ligne par mesure (détail)",
    ]
    assert prep.source_par_defaut(sources) == sources[2]

    resumee = prep.construire(sources[2], corrigees=True, resume="Moyenne")
    assert list(resumee.donnees.columns) == ["cle [essais]", "x [essais]", "v [mesures]", "Nombre de mesures [mesures]"]
    assert len(resumee.donnees) == 3
    assert resumee.donnees["v [mesures]"].tolist()[:2] == [2.0, 7.0]
    assert resumee.donnees["Nombre de mesures [mesures]"].tolist() == [2, 3, 0]
    assert resumee.synthese == "3 lignes conservées · 2 associées · 1 sans correspondance"
    assert resumee.identifiants == ["cle [essais]"]

    detail = prep.construire(sources[3], corrigees=False)
    assert list(detail.donnees.columns) == ["cle [mesures]", "v [mesures]", "cle [essais]", "x [essais]"]
    assert len(detail.donnees) == 5
    assert detail.synthese == "5 mesures · 5 rattachées à essais · 0 sans correspondance"
    assert detail.hors_mesures == {"cle [essais]", "cle [mesures]"}


def test_source_un_un_conserve_la_principale(tmp_path):
    prep = un_un(tmp_path)
    prep.confirmer("essais.csv", "cle", "reglages.csv", "cle", "suggérée")
    source = prep.sources()[-1]

    resultat = prep.construire(source, corrigees=True)

    assert source.libelle == "essais + reglages · tableaux associés"
    assert resultat.donnees["x [essais]"].tolist() == [10, 20, 30, 40]
    assert resultat.donnees["y [reglages]"].isna().tolist() == [False, False, False, True]
    assert resultat.donnees["cle [reglages]"].dtype == "Int64"


def test_corrections_appliquees_avant_le_resume(tmp_path):
    prep = preparer(
        tmp_path,
        {"essais.csv": "cle\ttexte\n1\ta\n2\tb\n", "mesures.csv": f"cle,v\n1,4\n1,{SENTINELLE}\n2,6\n"},
    )
    prep.confirmer("essais.csv", "cle", "mesures.csv", "cle", "suggérée")
    prep.appliquer("mesures.csv", SENTINELLE)
    source = next(s for s in prep.sources() if s.genre == "resume")

    assert prep.construire(source, corrigees=True).donnees["v [mesures]"].tolist() == [4.0, 6.0]
    assert prep.construire(source, corrigees=False).donnees["v [mesures]"].tolist()[0] != 4.0
