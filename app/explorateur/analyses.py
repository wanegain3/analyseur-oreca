"""Calculs des sept analyses, fonctions pures sur DataFrame (SPEC § 4)."""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from explorateur import config
from explorateur.inventaire import ProfilColonne, profil_colonne

TYPES_NUMERIQUES = ("entier", "décimal")
SERIE_VIDE = "(vide)"
COLONNES_COMPARATEUR = ("Essai", "Mesure", "Valeur", "Référence", "Écart", "Écart relatif (%)")
COLONNES_PAIRES = ("Variables", "Coefficient", "Paires utilisées")


@dataclass
class Points:
    """Points d'un graphique X/Y ; colonnes `x`, `y` et, avec une série, `serie`."""

    donnees: pd.DataFrame  # points affichés
    paires: int  # lignes où X et Y sont renseignés
    ignorees: int
    echantillonne: bool


@dataclass
class Distribution:
    effectif: int
    manquantes: int
    minimum: float | None
    mediane: float | None
    moyenne: float | None
    maximum: float | None
    ecart_type: float | None
    atypiques: int
    classes: pd.DataFrame  # colonnes `centre` et `effectif`, vide sans valeur
    largeur: float  # largeur moyenne d'une classe


def texte_cellule(valeur) -> str:
    """Valeur écrite comme libellé : un nombre entier perd son « .0 »."""
    if isinstance(valeur, float) and valeur.is_integer():
        return str(int(valeur))
    return str(valeur)


# --- Définitions communes ----------------------------------------------------


def profils(df: pd.DataFrame) -> dict[str, ProfilColonne]:
    return {colonne: profil_colonne(df[colonne]) for colonne in df.columns}


def mesures(profils: dict, hors: set = frozenset()) -> list[str]:
    """Colonnes numériques hors identifiants et clés d'association."""
    return [c for c, p in profils.items() if p.type in TYPES_NUMERIQUES and c not in hors]


def mesures_variables(profils: dict, hors: set = frozenset()) -> list[str]:
    return [c for c in mesures(profils, hors) if profils[c].distinctes >= 2]


def identifiants_possibles(profils: dict, confirmes: list = ()) -> list[str]:
    """Colonnes uniques entier ou texte ; les identifiants confirmés viennent en premier."""
    uniques = [c for c, p in profils.items() if p.unique and p.type in ("entier", "texte")]
    return [c for c in confirmes if c in uniques] + [c for c in uniques if c not in confirmes]


def colonnes_regroupement(profils: dict, effectifs: str | None = None) -> list[str]:
    """Colonnes à valeurs répétées utilisables pour former des groupes ou des séries."""
    plafonds = {"texte": config.REGROUPEMENT_TEXTE_MAX, "entier": config.REGROUPEMENT_ENTIER_MAX}
    return [
        c
        for c, p in profils.items()
        if c != effectifs and p.type in plafonds and 2 <= p.distinctes <= plafonds[p.type] and p.distinctes < p.renseignees
    ]


def colonnes_couleur(profils: dict, effectifs: str | None = None) -> list[str]:
    return [c for c in colonnes_regroupement(profils, effectifs) if profils[c].distinctes <= config.COULEUR_MAX]


# --- Tableaux ----------------------------------------------------------------


def filtrer_lignes(df: pd.DataFrame, texte: str) -> pd.DataFrame:
    """Lignes dont au moins une cellule contient le texte, sans tenir compte de la casse."""
    if not texte:
        return df
    cherche = texte.casefold()
    retenues = np.zeros(len(df), dtype=bool)
    for _, serie in df.items():
        retenues |= np.array(
            [present and cherche in str(v).casefold() for v, present in zip(serie.tolist(), serie.notna())], dtype=bool
        )
    return df[retenues]


def export_csv(df: pd.DataFrame) -> bytes:
    """CSV lisible par un tableur français : BOM, « ; », virgule décimale, CRLF."""
    return df.to_csv(index=False, sep=";", decimal=",", lineterminator="\r\n").encode("utf-8-sig")


# --- Graphiques X/Y ----------------------------------------------------------


def axes_par_defaut(
    profils: dict,
    hors: set = frozenset(),
    tables: dict | None = None,
    principale: str | None = None,
    secondaire: str | None = None,
) -> tuple[str, str]:
    """Axes X et Y présélectionnés ; il faut au moins deux mesures.

    Pour une source associée, `tables` indique le tableau d'origine de chaque colonne.
    """
    variables = mesures_variables(profils, hors)
    candidates = sorted(variables, key=lambda c: profils[c].type != "décimal")  # tri stable
    if len(candidates) < 2:
        premiere, seconde = mesures(profils, hors)[:2]
        return premiere, seconde
    if secondaire:
        x = next((c for c in candidates if tables[c] == secondaire), None)
        y = next((c for c in candidates if tables[c] == principale), None)
        if x and y:
            return x, y
    return candidates[0], candidates[1]


def points_xy(df: pd.DataFrame, x: str, y: str, serie: str | None = None, courbe: bool = False) -> Points:
    """Paires tracées et comptes des points et des lignes ignorées."""
    donnees = pd.DataFrame({"x": df[x].astype("float64"), "y": df[y].astype("float64")})
    if serie:
        donnees["serie"] = [SERIE_VIDE if pd.isna(v) else texte_cellule(v) for v in df[serie].tolist()]
    donnees = donnees[donnees["x"].notna() & donnees["y"].notna()]
    paires = len(donnees)
    echantillonne = paires > config.GRAPHIQUE_MAX_POINTS
    if echantillonne:
        rangs = np.linspace(0, paires - 1, config.GRAPHIQUE_MAX_POINTS).round().astype(int)
        donnees = donnees.iloc[rangs]
    if courbe:
        donnees = donnees.sort_values(["serie", "x"] if serie else ["x"], kind="stable")
    return Points(donnees.reset_index(drop=True), paires, len(df) - paires, echantillonne)


# --- Distributions -----------------------------------------------------------


def variable_par_defaut(profils: dict, hors: set = frozenset()) -> str | None:
    """Première mesure variable qui n'est pas un identifiant possible, sinon première mesure."""
    identifiants = set(identifiants_possibles(profils))
    candidates = [c for c in mesures_variables(profils, hors) if c not in identifiants]
    return next(iter(candidates or mesures(profils, hors)), None)


def distribution(serie: pd.Series) -> Distribution:
    """Classes de l'histogramme, statistiques et nombre de valeurs atypiques."""
    profil = profil_colonne(serie)
    valeurs = serie.dropna().astype("float64").to_numpy()
    valeurs = valeurs[np.isfinite(valeurs)]
    classes, largeur = pd.DataFrame({"centre": [], "effectif": []}), 0.0
    if len(valeurs):
        effectifs, bornes = np.histogram(valeurs, bins=config.CLASSES_HISTOGRAMME)
        classes = pd.DataFrame({"centre": (bornes[:-1] + bornes[1:]) / 2, "effectif": effectifs})
        largeur = float((bornes[-1] - bornes[0]) / len(effectifs))
    return Distribution(
        profil.renseignees,
        profil.vides,
        profil.minimum,
        profil.mediane,
        profil.moyenne,
        profil.maximum,
        profil.ecart_type,
        profil.atypiques or 0,
        classes,
        largeur,
    )


# --- Comparateur -------------------------------------------------------------


def essais_par_defaut(valeurs: list, reference) -> list:
    """Les valeurs qui suivent la référence, en reprenant au début si besoin."""
    rang = valeurs.index(reference)
    suivantes = valeurs[rang + 1 :] + valeurs[:rang]
    return suivantes[: config.COMPARATEUR_ESSAIS]


def comparer(df: pd.DataFrame, identifiant: str, reference, essais: list, mesures: list) -> pd.DataFrame:
    """Écarts et écarts relatifs de chaque essai à l'essai de référence."""
    rangs = {valeur: i for i, valeur in enumerate(df[identifiant].tolist())}
    colonnes = {m: df[m].astype("float64").to_numpy() for m in mesures}
    lignes = []
    for essai in essais:
        for mesure in mesures:
            valeur, base = colonnes[mesure][rangs[essai]], colonnes[mesure][rangs[reference]]
            ecart = valeur - base
            relatif = ecart / abs(base) * 100 if base != 0 else np.nan
            lignes.append((essai, mesure, valeur, base, ecart, relatif))
    return pd.DataFrame(lignes, columns=list(COLONNES_COMPARATEUR))


# --- Corrélations ------------------------------------------------------------


def correlations(df: pd.DataFrame, mesures: list) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Matrice de Pearson de toutes les mesures et paires les plus fortes en valeur absolue."""
    valeurs = df[mesures].astype("float64")
    matrice = valeurs.corr(min_periods=config.PAIRES_MIN)
    presentes = valeurs.notna().to_numpy().astype(int)
    effectifs = presentes.T @ presentes
    paires = [
        (f"{a} ↔ {b}", matrice.iat[i, j], int(effectifs[i, j]))
        for i, a in enumerate(mesures)
        for j, b in enumerate(mesures)
        if i < j and pd.notna(matrice.iat[i, j])
    ]
    # Tri stable : à égalité (aux erreurs d'arrondi près), l'ordre des colonnes est conservé.
    paires.sort(key=lambda p: -round(abs(p[1]), 12))
    return matrice, pd.DataFrame(paires[: config.CORRELATIONS_TOP], columns=list(COLONNES_PAIRES))


# --- Agrégations -------------------------------------------------------------


def agreger(df: pd.DataFrame, groupe: str, mesure: str) -> pd.DataFrame:
    """Statistiques de la mesure pour chaque valeur non vide de la colonne de regroupement."""
    donnees = pd.DataFrame({"Groupe": df[groupe], "valeur": df[mesure].astype("float64")})
    resultat = donnees.groupby("Groupe", sort=True, dropna=True)["valeur"].agg(
        ["count", "mean", "median", "min", "max", "std"]
    )
    resultat.columns = ["Effectif", "Moyenne", "Médiane", "Minimum", "Maximum", "Écart-type"]
    return resultat.reset_index()


# --- Qualité -----------------------------------------------------------------


def qualite(df: pd.DataFrame) -> tuple[int, pd.DataFrame]:
    """Nombre de lignes en double et résumé de chaque colonne."""
    lignes = []
    for colonne, p in profils(df).items():
        lignes.append(
            (colonne, p.type, p.renseignees, p.vides, p.distinctes, p.minimum, p.maximum, p.atypiques)
        )
    resume = pd.DataFrame(
        lignes,
        columns=["Colonne", "Type", "Renseignées", "Vides", "Distinctes", "Minimum", "Maximum", "Atypiques"],
    )
    resume = resume.astype({"Minimum": "float64", "Maximum": "float64", "Atypiques": "Int64"})
    return int(df.duplicated().sum()), resume


def sentinelles(df: pd.DataFrame) -> list[tuple]:
    """Triplets (colonne, valeur, cellules) des valeurs sentinelles présentes, sans rien modifier."""
    presentes = []
    for colonne, serie in df.items():
        if not pd.api.types.is_numeric_dtype(serie) or pd.api.types.is_bool_dtype(serie):
            continue
        for valeur in config.VALEURS_SENTINELLES:
            cellules = int((serie == valeur).fillna(False).sum())
            if cellules:
                presentes.append((colonne, valeur, cellules))
    return presentes
