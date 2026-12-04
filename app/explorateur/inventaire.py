"""Découverte des campagnes, lecture des fichiers, statuts et profils (SPEC § 2).

`python -m explorateur.inventaire` affiche le résumé de chaque campagne.
"""

import csv
import io
import os
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from itertools import islice
from pathlib import Path, PurePosixPath

import pandas as pd

from explorateur import config

EXPLOITABLE = "Exploitable"
DOCUMENT = "Document"
METADONNEES = "Métadonnées seules"
NON_PRIS_EN_CHARGE = "Non pris en charge"
ERREUR = "Erreur de lecture"
STATUTS = (EXPLOITABLE, DOCUMENT, METADONNEES, NON_PRIS_EN_CHARGE, ERREUR)

DOCUMENT_TEXTE = "Document texte"

EXTENSIONS_TABLEAU = (".csv", ".txt")
EXTENSIONS_TEXTE = (".md",)
EXTENSIONS_DOCUMENT = (".png", ".jpg", ".jpeg", ".gif", ".svg", ".pdf")
EXTENSIONS_VTK = (".vtp", ".vtk")
SEPARATEURS = ",;\t|"

ENCODAGE_REMPLACEMENT = "Encodage de remplacement (Windows-1252)"
SEPARATEUR_INCONNU = "Séparateur non reconnu : fichier non tabulaire"
TROP_PETIT = "Moins de 2 colonnes ou aucune ligne de données"

NOMBRE_VIRGULE = r"-?[0-9]+(,[0-9]+)?"


@dataclass
class ProfilColonne:
    """Profil d'une colonne (SPEC § 2.3). Les statistiques ne concernent que les colonnes numériques."""

    type: str  # "entier", "décimal", "texte" ou "vide"
    renseignees: int
    vides: int
    distinctes: int
    unique: bool  # aucune cellule vide et toutes les valeurs distinctes
    minimum: float | None = None
    maximum: float | None = None
    moyenne: float | None = None
    mediane: float | None = None
    ecart_type: float | None = None
    atypiques: int | None = None


@dataclass
class Fichier:
    """Une ligne de l'inventaire."""

    chemin: str  # relatif à la campagne, avec des « / »
    statut: str
    taille: int | None  # en octets ; None si inaccessible
    contenu: str
    avertissements: tuple[str, ...] = ()


@dataclass
class Tableau:
    """Un fichier lu comme tableau."""

    chemin: str
    nom: str  # nom court
    donnees: pd.DataFrame
    profils: dict[str, ProfilColonne]
    avertissements: tuple[str, ...] = ()


@dataclass
class Campagne:
    nom: str
    fichiers: list[Fichier] = field(default_factory=list)
    tableaux: list[Tableau] = field(default_factory=list)  # ordre des chemins relatifs

    def nombre(self, statut: str) -> int:
        return sum(f.statut == statut for f in self.fichiers)

    def lignes(self) -> int:
        return sum(len(t.donnees) for t in self.tableaux)


class _NonTabulaire(Exception):
    """Le contenu ne forme pas un tableau ; le message est celui d'un `.csv` en erreur."""


# --- Découverte --------------------------------------------------------------


def est_ignore(nom: str) -> bool:
    """Indique si un fichier ou dossier est caché ou est un verrou Office (SPEC § 2.1)."""
    return nom.startswith((".", "~$"))


def lister_campagnes(dossier: Path) -> list[str]:
    """Noms des sous-dossiers immédiats de `dossier`, par ordre alphabétique.

    Les fichiers posés directement dans `dossier` sont ignorés. Un dossier
    absent ne contient aucune campagne.
    """
    if not dossier.is_dir():
        return []
    return sorted(e.name for e in dossier.iterdir() if e.is_dir() and not est_ignore(e.name))


def a_des_fichiers_racine(dossier: Path) -> bool:
    """Indique si des fichiers sont posés directement dans `dossier`."""
    if not dossier.is_dir():
        return False
    return any(e.is_file() and not est_ignore(e.name) for e in dossier.iterdir())


def lister_fichiers(chemin: Path) -> list[str]:
    """Chemins relatifs des fichiers d'une campagne, parcourue récursivement et triée."""
    relatifs = []
    for racine, dossiers, noms in os.walk(chemin):
        dossiers[:] = [d for d in dossiers if not est_ignore(d)]
        relatifs += [(Path(racine) / n).relative_to(chemin).as_posix() for n in noms if not est_ignore(n)]
    return sorted(relatifs)


def signature(chemin: Path) -> tuple:
    """Tuple (chemin relatif, taille, date de modification) de chaque fichier (SPEC § 2.4)."""
    elements = []
    for relatif in lister_fichiers(chemin):
        try:
            etat = (chemin / relatif).stat()
            elements.append((relatif, etat.st_size, etat.st_mtime_ns))
        except OSError:
            elements.append((relatif, None, None))
    return tuple(elements)


# --- Lecture -----------------------------------------------------------------


def _decoder(octets: bytes) -> tuple[str, str]:
    """Texte et encodage : `utf-8-sig`, sinon `cp1252`."""
    try:
        return octets.decode("utf-8-sig"), "utf-8-sig"
    except UnicodeDecodeError:
        return octets.decode("cp1252"), "cp1252"


def lire_texte(chemin: Path) -> str:
    """Contenu d'un document texte, pour la consultation."""
    octets = chemin.read_bytes()
    try:
        return octets.decode("utf-8-sig")
    except UnicodeDecodeError:
        return octets.decode("cp1252", errors="replace")


def _enregistrements(texte: str, separateur: str):
    """Lignes non vides découpées en champs (un champ entre guillemets peut s'étendre sur plusieurs lignes)."""
    lecteur = csv.reader(io.StringIO(texte, newline=""), delimiter=separateur, skipinitialspace=True)
    for champs in lecteur:
        if len(champs) > 1 or (champs and champs[0].strip()):
            yield champs


def _separateur(octets: bytes, texte: str, encodage: str) -> str:
    """Séparateur détecté puis contrôlé (SPEC § 2.2, points 2 et 3)."""
    echantillon = octets[: config.SNIFF_OCTETS]
    if len(octets) > config.SNIFF_OCTETS:
        fin = max(echantillon.rfind(b"\n"), echantillon.rfind(b"\r"))
        if fin >= 0:
            echantillon = echantillon[: fin + 1]
    echantillon = echantillon.decode(encodage, errors="ignore").replace("\r\n", "\n").replace("\r", "\n")
    try:
        separateur = csv.Sniffer().sniff(echantillon, delimiters=SEPARATEURS).delimiter
        nombres = [len(c) for c in islice(_enregistrements(texte, separateur), config.SEPARATEUR_LIGNES)]
    except csv.Error:
        raise _NonTabulaire(SEPARATEUR_INCONNU) from None
    if not nombres:
        raise _NonTabulaire(SEPARATEUR_INCONNU)
    champs, lignes = Counter(nombres).most_common(1)[0]
    if champs < 2 or lignes / len(nombres) < config.SEPARATEUR_COHERENCE:
        raise _NonTabulaire(SEPARATEUR_INCONNU)
    return separateur


def _noms_sans_bords(colonnes) -> list[str]:
    """En-têtes sans espaces de bord, rendus distincts si le retrait crée un doublon."""
    noms: list[str] = []
    for colonne in colonnes:
        base = nom = str(colonne).strip()
        rang = 0
        while nom in noms:
            rang += 1
            nom = f"{base}.{rang}"
        noms.append(nom)
    return noms


def convertir_virgule_decimale(serie: pd.Series) -> pd.Series:
    """Convertit en nombres une colonne texte au format « 1,25 » (SPEC § 2.2, point 5)."""
    if pd.api.types.is_numeric_dtype(serie):
        return serie
    valeurs = serie.dropna()
    if valeurs.empty or not all(isinstance(v, str) for v in valeurs):
        return serie
    valeurs = valeurs.astype(object).str.strip()
    conformes = valeurs.str.fullmatch(NOMBRE_VIRGULE).astype(bool)
    if conformes.mean() < config.DECIMALE_SEUIL or not valeurs[conformes].str.contains(",").any():
        return serie
    nombres = pd.to_numeric(valeurs[conformes].str.replace(",", ".", regex=False))
    return nombres.reindex(serie.index)


def lire_tableau(chemin: Path) -> tuple[pd.DataFrame, tuple[str, ...]]:
    """Données et avertissements d'un `.csv` ou `.txt` (SPEC § 2.2).

    Lève `_NonTabulaire` si le contenu ne forme pas un tableau ; une erreur
    d'accès ou de décodage est propagée telle quelle.
    """
    octets = chemin.read_bytes()
    texte, encodage = _decoder(octets)
    separateur = _separateur(octets, texte, encodage)
    try:
        donnees = pd.read_csv(
            chemin,
            sep=separateur,
            encoding=encodage,
            skipinitialspace=True,
            na_values=list(config.VALEURS_MANQUANTES_TEXTE),
            keep_default_na=False,
            on_bad_lines="skip",
            low_memory=False,
            index_col=False,  # un séparateur en fin de ligne ne doit pas décaler les colonnes
        )
    except Exception as erreur:
        raise _NonTabulaire(_lecture_impossible(erreur)) from erreur
    donnees.columns = _noms_sans_bords(donnees.columns)
    for colonne in donnees.columns:
        donnees[colonne] = convertir_virgule_decimale(donnees[colonne])
    if donnees.shape[1] < 2 or donnees.shape[0] < 1:
        raise _NonTabulaire(TROP_PETIT)

    avertissements = []
    if encodage == "cp1252":
        avertissements.append(ENCODAGE_REMPLACEMENT)
    try:
        non_vides = sum(1 for _ in _enregistrements(texte, separateur))
    except csv.Error:
        non_vides = sum(1 for ligne in texte.splitlines() if ligne.strip())
    ignorees = non_vides - 1 - len(donnees)
    if ignorees > 0:
        avertissements.append(f"Lecture partielle : {ignorees} lignes ignorées")
    return donnees, tuple(avertissements)


def _lecture_impossible(erreur: Exception) -> str:
    return f"Lecture impossible ({type(erreur).__name__}: {erreur})"


def _entete_vtk(chemin: Path) -> str:
    """Description tirée du seul en-tête XML d'un fichier VTK."""
    with chemin.open("rb") as flux:
        entete = flux.read(config.VTK_ENTETE_OCTETS).decode("utf-8", errors="replace")
    type_vtk = re.search(r"""<VTKFile\b[^>]*?\btype\s*=\s*["']([^"']+)["']""", entete)
    points = re.search(r"""\bNumberOfPoints\s*=\s*["'](\d+)["']""", entete)
    description = f"VTK {type_vtk.group(1) if type_vtk else 'PolyData'}"
    return f"{description} · {points.group(1)} points" if points else description


def lire_fichier(chemin: Path, relatif: str) -> tuple[Fichier, Tableau | None]:
    """Lit un fichier et lui attribue un statut unique (SPEC § 2.2).

    Le tableau renvoyé porte provisoirement le nom de fichier sans extension.
    """
    try:
        taille = chemin.stat().st_size
    except OSError as erreur:
        return Fichier(relatif, ERREUR, None, f"Fichier illisible ({type(erreur).__name__})"), None

    def resultat(statut: str, contenu: str, avertissements: tuple[str, ...] = ()):
        return Fichier(relatif, statut, taille, contenu, avertissements), None

    if taille == 0:
        return resultat(ERREUR, "Fichier vide")
    if taille > config.FICHIER_MAX_MO * 1024 * 1024:
        return resultat(NON_PRIS_EN_CHARGE, "fichier trop volumineux pour cette version")

    extension = chemin.suffix.lower()
    try:
        if extension in EXTENSIONS_TEXTE:
            return resultat(DOCUMENT, DOCUMENT_TEXTE)
        if extension in EXTENSIONS_DOCUMENT:
            return resultat(DOCUMENT, "Document")
        if extension in EXTENSIONS_VTK:
            return resultat(METADONNEES, _entete_vtk(chemin))
        if extension not in EXTENSIONS_TABLEAU:
            return resultat(NON_PRIS_EN_CHARGE, "Extension non prise en charge")
        try:
            donnees, avertissements = lire_tableau(chemin)
        except _NonTabulaire as erreur:
            if extension == ".txt":
                return resultat(DOCUMENT, DOCUMENT_TEXTE)
            return resultat(ERREUR, str(erreur))
        profils = {colonne: profil_colonne(donnees[colonne]) for colonne in donnees.columns}
    except Exception as erreur:  # un fichier en erreur n'empêche pas la lecture des autres
        return resultat(ERREUR, _lecture_impossible(erreur))

    contenu = " · ".join((f"{len(donnees)} lignes × {donnees.shape[1]} colonnes", *avertissements))
    fichier = Fichier(relatif, EXPLOITABLE, taille, contenu, avertissements)
    return fichier, Tableau(relatif, PurePosixPath(relatif).stem, donnees, profils, avertissements)


# --- Profils et campagnes ----------------------------------------------------


def profil_colonne(serie: pd.Series) -> ProfilColonne:
    """Type, effectifs, valeurs uniques et statistiques d'une colonne (SPEC § 2.3)."""
    valeurs = serie.dropna()
    renseignees = len(valeurs)
    vides = len(serie) - renseignees
    distinctes = int(valeurs.nunique())
    unique = vides == 0 and distinctes == renseignees

    if renseignees == 0:
        return ProfilColonne("vide", renseignees, vides, distinctes, unique)
    if not pd.api.types.is_numeric_dtype(serie) or pd.api.types.is_bool_dtype(serie):
        return ProfilColonne("texte", renseignees, vides, distinctes, unique)

    type_colonne = "entier" if (valeurs % 1 == 0).all() else "décimal"
    q1, q3 = valeurs.quantile(0.25), valeurs.quantile(0.75)
    marge = 1.5 * (q3 - q1)
    return ProfilColonne(
        type_colonne,
        renseignees,
        vides,
        distinctes,
        unique,
        minimum=float(valeurs.min()),
        maximum=float(valeurs.max()),
        moyenne=float(valeurs.mean()),
        mediane=float(valeurs.median()),
        ecart_type=float(valeurs.std()) if renseignees > 1 else None,
        atypiques=int(((valeurs < q1 - marge) | (valeurs > q3 + marge)).sum()),
    )


def _nommer(tableaux: list[Tableau]) -> None:
    """Noms courts : le chemin sans extension départage les homonymes (SPEC § 2.1)."""
    homonymes = Counter(t.nom for t in tableaux)
    for tableau in tableaux:
        if homonymes[tableau.nom] > 1:
            tableau.nom = PurePosixPath(tableau.chemin).with_suffix("").as_posix()
    # Deux fichiers ne différant que par l'extension : seul le chemin complet les distingue.
    restants = Counter(t.nom for t in tableaux)
    for tableau in tableaux:
        if restants[tableau.nom] > 1:
            tableau.nom = tableau.chemin


def charger_campagne(chemin: Path, signature: tuple) -> Campagne:
    """Inventaire, tableaux et profils d'une campagne (SPEC § 2).

    `signature` décrit les fichiers à lire ; elle sert aussi de clé de cache à
    la couche d'affichage.
    """
    campagne = Campagne(chemin.name)
    for relatif, _taille, _date in signature:
        fichier, tableau = lire_fichier(chemin / relatif, relatif)
        campagne.fichiers.append(fichier)
        if tableau is not None:
            campagne.tableaux.append(tableau)
    _nommer(campagne.tableaux)
    return campagne


def main() -> None:
    """Résumé en console de chaque campagne (`python -m explorateur.inventaire`)."""
    sys.stdout.reconfigure(errors="replace")
    noms = lister_campagnes(config.DONNEES)
    if not noms:
        print("Aucune campagne trouvée.")
    for nom in noms:
        chemin = config.DONNEES / nom
        campagne = charger_campagne(chemin, signature(chemin))
        print(f"\n=== {nom} ===")
        for statut in STATUTS:
            print(f"  {statut} : {campagne.nombre(statut)}")
        if campagne.tableaux:
            print("  Tableaux :")
            for t in campagne.tableaux:
                print(f"    {t.nom} ({t.chemin}) : {len(t.donnees)} lignes × {t.donnees.shape[1]} colonnes")
        a_signaler = [f for f in campagne.fichiers if f.statut != EXPLOITABLE or f.avertissements]
        if a_signaler:
            print("  Fichiers non exploitables ou avec avertissement :")
            for f in a_signaler:
                print(f"    {f.chemin} : {f.statut} · {f.contenu}")


if __name__ == "__main__":
    main()
