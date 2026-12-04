import numpy as np
import pandas as pd
import pytest

from explorateur import analyses, config

SENTINELLE = config.VALEURS_SENTINELLES[0]


def test_definitions_communes():
    df = pd.DataFrame(
        {
            "num": [1, 2, 3, 4],
            "x": [0.5, 1.5, 2.5, 3.5],
            "groupe": ["a", "a", "b", "b"],
            "fixe": [7, 7, 7, 7],
            "nom": ["p", "q", "r", "s"],
        }
    )
    profils = analyses.profils(df)

    assert analyses.mesures(profils, {"num"}) == ["x", "fixe"]
    assert analyses.mesures_variables(profils) == ["num", "x"]
    assert analyses.identifiants_possibles(profils, ["nom"]) == ["nom", "num"]
    assert analyses.colonnes_regroupement(profils) == ["groupe"]
    assert analyses.colonnes_couleur(profils, effectifs="groupe") == []


def test_recherche_litterale_sans_casse():
    df = pd.DataFrame({"t": ["Alpha", "b.c", None], "n": [10, 20, 30]})

    assert analyses.filtrer_lignes(df, "ALPH")["n"].tolist() == [10]
    assert analyses.filtrer_lignes(df, ".")["n"].tolist() == [20]
    assert analyses.filtrer_lignes(df, "30")["n"].tolist() == [30]
    assert analyses.filtrer_lignes(df, "nan").empty
    assert len(analyses.filtrer_lignes(df, "")) == 3


def test_export_csv():
    df = pd.DataFrame({"é [t]": [1.5, np.nan], "n": pd.array([2, None], dtype="Int64")})

    assert analyses.export_csv(df) == "﻿é [t];n\r\n1,5;2\r\n;\r\n".encode("utf-8")


def test_points_traces_et_ignores():
    df = pd.DataFrame({"x": [3.0, 1.0, np.nan, 2.0], "y": [1, 2, 3, 4], "s": ["a", None, "a", "a"]})

    points = analyses.points_xy(df, "x", "y", "s", courbe=True)

    assert (points.paires, points.ignorees, points.echantillonne) == (3, 1, False)
    assert points.donnees["serie"].tolist() == ["(vide)", "a", "a"]
    assert points.donnees["x"].tolist() == [1.0, 2.0, 3.0]


def test_echantillon_au_dela_du_plafond(monkeypatch):
    monkeypatch.setattr(config, "GRAPHIQUE_MAX_POINTS", 5)
    df = pd.DataFrame({"x": range(101), "y": range(101)})

    points = analyses.points_xy(df, "x", "x")

    assert (points.paires, points.echantillonne) == (101, True)
    assert points.donnees["x"].tolist() == [0, 25, 50, 75, 100]


def test_axes_par_defaut():
    df = pd.DataFrame({"n": [1, 2, 3], "p": [0.5, 1.5, 2.5], "s": [3.5, 4.5, 6.5]})
    profils = analyses.profils(df)
    tables = {"n": "principale", "p": "principale", "s": "secondaire"}

    assert analyses.axes_par_defaut(profils) == ("p", "s")
    assert analyses.axes_par_defaut(profils, set(), tables, "principale", "secondaire") == ("s", "p")
    assert analyses.axes_par_defaut(analyses.profils(df.assign(p=1, s=2))) == ("n", "p")


def test_variable_par_defaut_jamais_un_identifiant():
    df = pd.DataFrame({"rang": [1, 2, 3, 4], "x": [0.5, 0.5, 1.5, 1.5]})

    assert analyses.variable_par_defaut(analyses.profils(df)) == "x"
    assert analyses.variable_par_defaut(analyses.profils(df[["rang"]])) == "rang"


def test_distribution():
    resultat = analyses.distribution(pd.Series([1.0, 2.0, 3.0, np.nan]))

    assert (resultat.effectif, resultat.manquantes, resultat.mediane, resultat.ecart_type) == (3, 1, 2.0, 1.0)
    assert len(resultat.classes) == config.CLASSES_HISTOGRAMME
    assert resultat.classes["effectif"].sum() == 3
    assert resultat.largeur == pytest.approx(2 / config.CLASSES_HISTOGRAMME)

    vide = analyses.distribution(pd.Series([np.nan, np.nan]))
    assert vide.classes.empty and vide.moyenne is None


def test_comparateur():
    df = pd.DataFrame({"id": ["r", "a", "b"], "x": [-10.0, -5.0, np.nan], "z": [0, 4, 2]})

    ecarts = analyses.comparer(df, "id", "r", ["a", "b"], ["x", "z"])

    premier = ecarts.iloc[0]
    assert (premier["Écart"], premier["Écart relatif (%)"]) == (5.0, 50.0)
    nulle = ecarts.iloc[1]
    assert nulle["Écart"] == 4 and np.isnan(nulle["Écart relatif (%)"])
    assert np.isnan(ecarts.iloc[2]["Écart"])


def test_essais_par_defaut_reprennent_au_debut():
    assert analyses.essais_par_defaut(list("abcde"), "d") == ["e", "a", "b"]


def test_correlations_sur_toutes_les_mesures():
    n = config.CORRELATIONS_AFFICHEES + 3
    generateur = np.random.default_rng(0)
    df = pd.DataFrame({f"m{i}": generateur.normal(size=30) for i in range(n)})
    df[f"m{n - 1}"] = -2 * df[f"m{n - 2}"]

    matrice, paires = analyses.correlations(df, list(df.columns))

    assert matrice.shape == (n, n)
    assert len(paires) == config.CORRELATIONS_TOP
    assert paires.iloc[0]["Variables"] == f"m{n - 2} ↔ m{n - 1}"
    assert paires.iloc[0]["Coefficient"] == pytest.approx(-1)
    assert paires.iloc[0]["Paires utilisées"] == 30


def test_correlation_non_calculee_sans_assez_de_paires():
    df = pd.DataFrame({"a": [1.0, 2.0, np.nan, np.nan], "b": [2.0, 4.0, 1.0, 3.0]})

    matrice, paires = analyses.correlations(df, ["a", "b"])

    assert np.isnan(matrice.loc["a", "b"]) and paires.empty


def test_agregations():
    df = pd.DataFrame({"g": ["b", "a", "b", None, "c"], "v": [1.0, 5.0, 3.0, 9.0, np.nan]})

    resultat = analyses.agreger(df, "g", "v")

    assert resultat["Groupe"].tolist() == ["a", "b", "c"]
    assert resultat["Effectif"].tolist() == [1, 2, 0]
    assert resultat["Moyenne"].tolist()[:2] == [5.0, 2.0]
    assert resultat.loc[1, "Écart-type"] == pytest.approx(1.41421, abs=1e-5)


def test_qualite_et_sentinelles_sans_modification():
    df = pd.DataFrame(
        {"x": [SENTINELLE, SENTINELLE, 3], "t": [str(SENTINELLE), str(SENTINELLE), "a"]}
    )
    copie = df.copy()

    doublons, resume = analyses.qualite(df)

    assert doublons == 1
    assert resume["Colonne"].tolist() == ["x", "t"]
    assert pd.isna(resume.loc[1, "Minimum"])
    assert analyses.sentinelles(df) == [("x", SENTINELLE, 2)]
    pd.testing.assert_frame_equal(df, copie)
