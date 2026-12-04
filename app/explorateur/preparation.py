"""Associations, corrections, identifiants, profils JSON et sources d'analyse (SPEC § 3).

`python -m explorateur.preparation` affiche les propositions et les décisions de chaque campagne.
"""

import json
import os
import sys
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from itertools import combinations
from pathlib import Path

import pandas as pd

from explorateur import config, inventaire
from explorateur.inventaire import ProfilColonne, Tableau

TYPES_CLE = ("entier", "texte")
TYPES_NUMERIQUES = ("entier", "décimal")
RELATIONS = {"1-1": "un-à-un", "1-N": "un-à-plusieurs"}
RESUMES = {"Moyenne": "mean", "Médiane": "median", "Minimum": "min", "Maximum": "max"}
DEJA_ASSOCIES = "Ces tableaux sont déjà associés : utilisez « Modifier »."


@dataclass
class Evaluation:
    """Résultat du moteur d'association (SPEC § 3.1) ; les effectifs ne valent que pour le code `OK`."""

    code: str
    message: str = ""
    relation: str = ""  # "1-1" ou "1-N"
    lignes: int = 0
    associees: int = 0
    sans_correspondance: int = 0
    absentes: int = 0  # valeurs distinctes de la secondaire absentes de la principale
    max_par_cle: int = 0
    couverture: float = 0.0  # part des valeurs distinctes de la secondaire présentes dans la principale


@dataclass
class Candidat:
    """Une clé possible d'une carte de rapprochement."""

    principale: str
    cle_principale: str
    secondaire: str
    cle_secondaire: str
    evaluation: Evaluation

    @property
    def reference(self) -> str:
        return " | ".join((self.principale, self.cle_principale, self.secondaire, self.cle_secondaire))


@dataclass
class Proposition:
    """Une carte : toutes les clés proposées pour une paire de tableaux."""

    paire: str  # chemins triés, joints par " + "
    candidats: list[Candidat]


@dataclass
class PropositionCorrection:
    tableau: str
    valeur: float
    colonnes: list[str]
    cellules: int


@dataclass
class Ecartee:
    """Une proposition refusée, qui peut être réexaminée."""

    type: str  # "Association" ou "Valeur invalide"
    libelle: str
    reference: str  # paire de chemins, ou entrée de `corrections_refusees`


@dataclass
class Source:
    """Source d'analyse (SPEC § 3.5)."""

    id: str
    libelle: str
    genre: str  # "tableau", "1-1", "resume" ou "detail"
    tables: tuple[str, ...]  # principale puis secondaire
    association: dict | None = None
    associees: int = 0  # lignes de la principale associées


@dataclass
class DonneesSource:
    donnees: pd.DataFrame
    tables: dict[str, str]  # libellé de colonne -> chemin du tableau d'origine
    hors_mesures: set[str] = field(default_factory=set)  # identifiants et clés d'association
    identifiants: list[str] = field(default_factory=list)  # identifiants confirmés présents
    synthese: str | None = None
    effectifs: str | None = None  # libellé de la colonne « Nombre de mesures » (vue résumée)


# --- Moteur d'association ----------------------------------------------------


def _valeurs(tableau: Tableau, colonne: str) -> list:
    return tableau.donnees[colonne].dropna().tolist()


def evaluer_association(principale: Tableau, cle_p: str, secondaire: Tableau, cle_s: str) -> Evaluation:
    """Code, message, relation et effectifs d'une association (SPEC § 3.1)."""
    if principale.chemin == secondaire.chemin:
        return Evaluation("MEME_TABLE", "Choisissez deux tableaux différents.")
    profil_p, profil_s = principale.profils[cle_p], secondaire.profils[cle_s]
    for tableau, colonne, profil in ((principale, cle_p, profil_p), (secondaire, cle_s, profil_s)):
        if profil.type not in TYPES_CLE:
            return Evaluation(
                "TYPE",
                f"« {colonne} » ({tableau.nom}) est de type {profil.type} : "
                "une clé doit contenir des entiers ou du texte.",
            )
    if profil_p.type != profil_s.type:
        return Evaluation("TYPE", f"Types différents : « {cle_p} » ({profil_p.type}) et « {cle_s} » ({profil_s.type}).")

    valeurs_p, valeurs_s = _valeurs(principale, cle_p), _valeurs(secondaire, cle_s)
    ensemble_p, ensemble_s = set(valeurs_p), set(valeurs_s)
    if not ensemble_p & ensemble_s:
        return Evaluation("AUCUNE_VALEUR", "Aucune valeur commune entre les deux clés.")
    if not profil_p.unique and not profil_s.unique:
        return Evaluation("NN", "Les deux clés ont des valeurs répétées : l'une des deux doit être unique.")
    if not profil_p.unique:
        return Evaluation(
            "INVERSER",
            f"La clé est unique dans {secondaire.nom}, pas dans {principale.nom} : inversez les tables.",
        )

    lignes = len(principale.donnees)
    associees = sum(v in ensemble_s for v in valeurs_p)
    return Evaluation(
        "OK",
        relation="1-1" if profil_s.unique else "1-N",
        lignes=lignes,
        associees=associees,
        sans_correspondance=lignes - associees,
        absentes=len(ensemble_s - ensemble_p),
        max_par_cle=max(Counter(valeurs_s).values()),
        couverture=len(ensemble_s & ensemble_p) / len(ensemble_s),
    )


# --- Valeurs -----------------------------------------------------------------


def nombre(valeur: float) -> int | float:
    """Entier si la valeur est entière (forme enregistrée dans le profil)."""
    return int(valeur) if float(valeur).is_integer() else float(valeur)


def texte_valeur(valeur: float) -> str:
    return str(nombre(valeur))


def _masque(serie: pd.Series, valeur: float) -> pd.Series:
    return (serie == valeur).fillna(False).astype(bool)


def _numeriques(tableau: Tableau) -> list[str]:
    return [c for c, p in tableau.profils.items() if p.type in TYPES_NUMERIQUES]


# --- Profil de campagne ------------------------------------------------------


def profil_vide() -> dict:
    return {
        "version": 1,
        "associations": [],
        "associations_refusees": [],
        "corrections": [],
        "corrections_refusees": [],
        "identifiants": {},
        "journal": [],
    }


def _valider_profil(profil) -> dict:
    """Complète les rubriques absentes et lève une exception si la structure est inattendue."""
    complet = profil_vide() | profil
    for rubrique, modele in profil_vide().items():
        if type(complet[rubrique]) is not type(modele):
            raise ValueError(rubrique)

    def exiger(element: dict, *cles: str) -> None:
        if not all(isinstance(element[c], str) for c in cles):
            raise ValueError(cles)

    for a in complet["associations"]:
        exiger(a, "id", "principale", "cle_principale", "secondaire", "cle_secondaire", "relation", "origine")
    for c in complet["corrections"]:
        exiger(c, "tableau", "origine")
        if not isinstance(c["valeur"], (int, float)) or not isinstance(c["colonnes"], list):
            raise ValueError("corrections")
    for i in complet["identifiants"].values():
        exiger(i, "colonne", "origine")
    for entree in complet["journal"]:
        exiger(entree, "date", "texte")
    if not all(isinstance(r, str) for r in complet["associations_refusees"] + complet["corrections_refusees"]):
        raise ValueError("refus")
    return complet


def charger_profil(chemin: Path) -> dict:
    """Profil de campagne ; un fichier illisible est mis de côté (SPEC § 3.4)."""
    if not chemin.exists():
        return profil_vide()
    try:
        return _valider_profil(json.loads(chemin.read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        os.replace(chemin, chemin.with_name(f"{chemin.stem}.corrompu.json"))
        return profil_vide()


def enregistrer_profil(chemin: Path, profil: dict) -> None:
    """Écrit le profil par fichier temporaire puis remplacement (SPEC § 3.4)."""
    chemin.parent.mkdir(parents=True, exist_ok=True)
    temporaire = chemin.with_name(f"{chemin.name}.tmp")
    temporaire.write_text(json.dumps(profil, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temporaire, chemin)


def charger_preparation(campagne: inventaire.Campagne) -> "Preparation":
    """Tableaux d'une campagne et décisions enregistrées."""
    fichier = config.PROFILS / f"{campagne.nom}.json"
    return Preparation(campagne.nom, campagne.tableaux, charger_profil(fichier), fichier)


# --- Préparation d'une campagne ----------------------------------------------


class Preparation:
    """Décisions d'une campagne ; chaque décision est aussitôt enregistrée dans le profil.

    Les éléments du profil qui ne correspondent plus aux fichiers actuels sont
    ignorés mais conservés.
    """

    def __init__(self, campagne: str, tableaux: list[Tableau], profil: dict, fichier: Path):
        self.campagne = campagne
        self.tableaux = tableaux
        self.profil = profil
        self.fichier = fichier
        self._par_chemin = {t.chemin: t for t in tableaux}

    def table(self, chemin: str) -> Tableau | None:
        return self._par_chemin.get(chemin)

    def nom(self, chemin: str) -> str:
        return self._par_chemin[chemin].nom

    def _colonne_existe(self, chemin: str, colonne: str) -> bool:
        tableau = self.table(chemin)
        return tableau is not None and colonne in tableau.profils

    def _decision(self, texte: str) -> None:
        self.profil["journal"].append({"date": datetime.now().strftime("%Y-%m-%d %H:%M"), "texte": texte})
        enregistrer_profil(self.fichier, self.profil)

    # Associations

    def evaluer(self, principale: str, cle_p: str, secondaire: str, cle_s: str) -> Evaluation:
        return evaluer_association(self.table(principale), cle_p, self.table(secondaire), cle_s)

    def evaluation(self, association: dict) -> Evaluation | None:
        """Évaluation actuelle d'une association enregistrée ; None si elle ne correspond plus aux fichiers."""
        a = association
        if not (
            self._colonne_existe(a["principale"], a["cle_principale"])
            and self._colonne_existe(a["secondaire"], a["cle_secondaire"])
        ):
            return None
        resultat = self.evaluer(a["principale"], a["cle_principale"], a["secondaire"], a["cle_secondaire"])
        return resultat if resultat.code == "OK" else None

    def associations_actives(self) -> list[dict]:
        return [a for a in self.profil["associations"] if self.evaluation(a)]

    def association(self, identifiant: str) -> dict | None:
        return next((a for a in self.associations_actives() if a["id"] == identifiant), None)

    def association_de_paire(self, premier: str, second: str, sauf: str | None = None) -> dict | None:
        return next(
            (
                a
                for a in self.associations_actives()
                if {a["principale"], a["secondaire"]} == {premier, second} and a["id"] != sauf
            ),
            None,
        )

    def propositions_association(self) -> list[Proposition]:
        """Cartes de rapprochement proposées, une par paire de tableaux (SPEC § 3.1)."""
        refusees = set(self.profil["associations_refusees"])
        associees = [{a["principale"], a["secondaire"]} for a in self.associations_actives()]
        cartes = []
        for premier, second in combinations(sorted(self.tableaux, key=lambda t: t.nom), 2):
            if {premier.chemin, second.chemin} in associees:
                continue
            candidats = []
            for colonne_1, profil_1 in premier.profils.items():
                for colonne_2, profil_2 in second.profils.items():
                    if profil_1.type != profil_2.type or profil_1.type not in TYPES_CLE:
                        continue
                    if not (profil_1.unique or profil_2.unique):
                        continue
                    cotes = [(premier, colonne_1), (second, colonne_2)]
                    # La principale est le côté unique ; sinon le plus long, puis le premier nom (déjà en tête).
                    if not profil_1.unique or (profil_2.unique and len(second.donnees) > len(premier.donnees)):
                        cotes.reverse()
                    (principale, cle_p), (secondaire, cle_s) = cotes
                    evaluation = evaluer_association(principale, cle_p, secondaire, cle_s)
                    if evaluation.code != "OK" or evaluation.couverture < config.SEUIL_SUGGESTION:
                        continue
                    candidat = Candidat(principale.chemin, cle_p, secondaire.chemin, cle_s, evaluation)
                    inverse = " | ".join((secondaire.chemin, cle_s, principale.chemin, cle_p))
                    if candidat.reference not in refusees and inverse not in refusees:
                        candidats.append(candidat)
            if candidats:
                candidats.sort(key=lambda c: (self.nom(c.principale), c.cle_principale, c.cle_secondaire))
                cartes.append(Proposition(" + ".join(sorted((premier.chemin, second.chemin))), candidats))
        return cartes

    def confirmer(
        self,
        principale: str,
        cle_p: str,
        secondaire: str,
        cle_s: str,
        origine: str,
        remplace: str | None = None,
    ) -> str:
        """Enregistre ou remplace (même `id`) une association et, au besoin, l'identifiant de la principale."""
        evaluation = self.evaluer(principale, cle_p, secondaire, cle_s)
        if evaluation.code != "OK":
            raise ValueError(evaluation.message)
        if self.association_de_paire(principale, secondaire, sauf=remplace):
            raise ValueError(DEJA_ASSOCIES)

        associations = self.profil["associations"]
        numeros = [int(a["id"][1:]) for a in associations if a["id"][1:].isdigit()]
        identifiant = remplace or f"A{max(numeros, default=0) + 1}"
        # Remplacées : l'association modifiée et d'éventuelles décisions devenues inactives sur la même paire.
        retirees = {
            a["id"]
            for a in associations
            if a["id"] == identifiant or {a["principale"], a["secondaire"]} == {principale, secondaire}
        }
        rang = next((i for i, a in enumerate(associations) if a["id"] == identifiant), len(associations))
        for ancien in retirees:
            self._retirer_identifiant(ancien)
        associations[:] = [a for a in associations if a["id"] not in retirees]
        associations.insert(
            rang,
            {
                "id": identifiant,
                "principale": principale,
                "cle_principale": cle_p,
                "secondaire": secondaire,
                "cle_secondaire": cle_s,
                "relation": evaluation.relation,
                "origine": origine,
            },
        )
        if principale not in self.identifiants_actifs():
            self.profil["identifiants"][principale] = {"colonne": cle_p, "origine": f"association:{identifiant}"}
        action = "modifiée" if remplace else "confirmée"
        self._decision(f"Association {action} : {self.nom(principale)} + {self.nom(secondaire)} (clé {cle_p})")
        return identifiant

    def _retirer_identifiant(self, association: str) -> None:
        identifiants = self.profil["identifiants"]
        for chemin in [c for c, i in identifiants.items() if i["origine"] == f"association:{association}"]:
            del identifiants[chemin]

    def annuler(self, identifiant: str) -> None:
        association = self.association(identifiant)
        if association is None:
            return
        self.profil["associations"].remove(association)
        self._retirer_identifiant(identifiant)
        self._decision(
            f"Association annulée : {self.nom(association['principale'])} + {self.nom(association['secondaire'])}"
        )

    def refuser(self, paire: str) -> None:
        """Mémorise toutes les clés de la carte."""
        carte = next((p for p in self.propositions_association() if p.paire == paire), None)
        if carte is None:
            return
        self.profil["associations_refusees"] += [c.reference for c in carte.candidats]
        premier = carte.candidats[0]
        self._decision(
            f"Proposition d'association écartée : {self.nom(premier.principale)} + {self.nom(premier.secondaire)}"
        )

    def _refus_association(self, reference: str) -> tuple[str, str] | None:
        """Tableaux d'un refus enregistré ; None s'il ne correspond plus aux fichiers."""
        parties = reference.split(" | ")
        if len(parties) != 4 or not (
            self._colonne_existe(parties[0], parties[1]) and self._colonne_existe(parties[2], parties[3])
        ):
            return None
        return parties[0], parties[2]

    def reexaminer_association(self, paire: str) -> None:
        refus = self.profil["associations_refusees"]
        gardes = []
        for reference in refus:
            tables = self._refus_association(reference)
            if tables is None or " + ".join(sorted(tables)) != paire:
                gardes.append(reference)
        if len(gardes) == len(refus):
            return
        refus[:] = gardes
        self._decision("Proposition d'association réexaminée")

    # Valeurs invalides

    def corrections_actives(self) -> list[dict]:
        return [
            c
            for c in self.profil["corrections"]
            if c["colonnes"] and all(self._colonne_existe(c["tableau"], col) for col in c["colonnes"])
        ]

    def cellules(self, chemin: str, colonnes: list[str], valeur: float) -> int:
        """Nombre de cellules d'origine égales à la valeur dans les colonnes."""
        donnees = self.table(chemin).donnees
        return sum(int(_masque(donnees[c], valeur).sum()) for c in colonnes)

    def compter(self, chemin: str, colonne: str, valeur: float) -> int:
        """Cellules qu'une déclaration manuelle viderait en plus des corrections actives."""
        deja = any(
            c["tableau"] == chemin and c["valeur"] == valeur and colonne in c["colonnes"]
            for c in self.corrections_actives()
        )
        if deja or colonne not in _numeriques(self.table(chemin)):
            return 0
        return self.cellules(chemin, [colonne], valeur)

    def propositions_correction(self) -> list[PropositionCorrection]:
        """Une proposition par sentinelle et par tableau (SPEC § 3.2)."""
        decidees = {(c["tableau"], c["valeur"]) for c in self.corrections_actives()}
        refusees = set(self.profil["corrections_refusees"])
        propositions = []
        for valeur in config.VALEURS_SENTINELLES:
            for tableau in sorted(self.tableaux, key=lambda t: t.nom):
                if (tableau.chemin, valeur) in decidees or f"{tableau.chemin} | {texte_valeur(valeur)}" in refusees:
                    continue
                colonnes = [c for c in _numeriques(tableau) if _masque(tableau.donnees[c], valeur).any()]
                if colonnes:
                    cellules = self.cellules(tableau.chemin, colonnes, valeur)
                    propositions.append(PropositionCorrection(tableau.chemin, nombre(valeur), colonnes, cellules))
        return propositions

    def _ajouter_correction(self, chemin: str, valeur: float, colonnes: list[str], origine: str) -> None:
        self.profil["corrections"].append(
            {"tableau": chemin, "valeur": nombre(valeur), "colonnes": colonnes, "origine": origine}
        )
        refus = f"{chemin} | {texte_valeur(valeur)}"
        self.profil["corrections_refusees"][:] = [r for r in self.profil["corrections_refusees"] if r != refus]

    def _proposition_correction(self, chemin: str, valeur: float) -> PropositionCorrection | None:
        return next(
            (p for p in self.propositions_correction() if p.tableau == chemin and p.valeur == valeur), None
        )

    def appliquer(self, chemin: str, valeur: float) -> None:
        proposition = self._proposition_correction(chemin, valeur)
        if proposition is None:
            return
        self._ajouter_correction(chemin, valeur, proposition.colonnes, "proposée")
        self._decision(f"Valeur invalide {texte_valeur(valeur)} confirmée dans {self.nom(chemin)}")

    def ignorer(self, chemin: str, valeur: float) -> None:
        if self._proposition_correction(chemin, valeur) is None:
            return
        self.profil["corrections_refusees"].append(f"{chemin} | {texte_valeur(valeur)}")
        self._decision(f"Valeur invalide {texte_valeur(valeur)} ignorée dans {self.nom(chemin)}")

    def declarer(self, chemin: str, colonne: str, valeur: float) -> None:
        if not self._colonne_existe(chemin, colonne) or colonne not in _numeriques(self.table(chemin)):
            raise ValueError("Choisissez une colonne numérique.")
        if self.compter(chemin, colonne, valeur) == 0:
            raise ValueError("Aucune cellule concernée : la règle n'est pas ajoutée.")
        self._ajouter_correction(chemin, valeur, [colonne], "manuelle")
        self._decision(f"Valeur invalide {texte_valeur(valeur)} déclarée dans {self.nom(chemin)} ({colonne})")

    def retirer(self, chemin: str, valeur: float, colonnes: list[str]) -> None:
        for correction in self.corrections_actives():
            if (correction["tableau"], correction["valeur"], correction["colonnes"]) == (chemin, valeur, colonnes):
                self.profil["corrections"].remove(correction)
                self._decision(f"Correction retirée : {texte_valeur(valeur)} dans {self.nom(chemin)}")
                return

    def reexaminer_correction(self, reference: str) -> None:
        if reference not in self.profil["corrections_refusees"]:
            return
        self.profil["corrections_refusees"].remove(reference)
        self._decision("Valeur invalide réexaminée")

    # Identifiants

    def candidats_identifiant(self, chemin: str) -> list[str]:
        return [c for c, p in self.table(chemin).profils.items() if p.unique and p.type in TYPES_CLE]

    def identifiants_actifs(self) -> dict[str, dict]:
        return {
            chemin: i
            for chemin, i in self.profil["identifiants"].items()
            if self.table(chemin) and i["colonne"] in self.candidats_identifiant(chemin)
        }

    def definir_identifiant(self, chemin: str, colonne: str) -> None:
        if self.table(chemin) is None or colonne not in self.candidats_identifiant(chemin):
            raise ValueError("Un identifiant est une colonne entière ou texte à valeurs uniques.")
        self.profil["identifiants"][chemin] = {"colonne": colonne, "origine": "manuelle"}
        self._decision(f"Identifiant défini : {colonne} pour {self.nom(chemin)}")

    def colonnes_cles(self, chemin: str) -> set[str]:
        """Clés des associations actives portées par un tableau."""
        cles = set()
        for a in self.associations_actives():
            if a["principale"] == chemin:
                cles.add(a["cle_principale"])
            if a["secondaire"] == chemin:
                cles.add(a["cle_secondaire"])
        return cles

    def colonnes_identifiantes(self, chemin: str) -> set[str]:
        """Identifiant confirmé et clés d'association d'un tableau."""
        identifiant = self.identifiants_actifs().get(chemin)
        return self.colonnes_cles(chemin) | ({identifiant["colonne"]} if identifiant else set())

    # Suivi

    def nombre_propositions(self) -> int:
        return len(self.propositions_association()) + len(self.propositions_correction())

    def ecartees(self) -> list[Ecartee]:
        liste, paires = [], set()
        for reference in self.profil["associations_refusees"]:
            tables = self._refus_association(reference)
            if tables is None:
                continue
            paire = " + ".join(sorted(tables))
            if paire not in paires:
                paires.add(paire)
                liste.append(Ecartee("Association", f"{self.nom(tables[0])} + {self.nom(tables[1])}", paire))
        for reference in self.profil["corrections_refusees"]:
            chemin, _, valeur = reference.rpartition(" | ")
            if self.table(chemin):
                liste.append(Ecartee("Valeur invalide", f"{valeur} dans {self.nom(chemin)}", reference))
        return liste

    def nombre_ignorees(self) -> int:
        """Décisions enregistrées qui ne correspondent plus aux fichiers actuels."""
        p = self.profil
        return (
            len(p["associations"]) - len(self.associations_actives())
            + len(p["corrections"]) - len(self.corrections_actives())
            + len(p["identifiants"]) - len(self.identifiants_actifs())
            + sum(self._refus_association(r) is None for r in p["associations_refusees"])
            + sum(self.table(r.rpartition(" | ")[0]) is None for r in p["corrections_refusees"])
        )

    # Données et sources

    def est_corrige(self, chemin: str) -> bool:
        return any(c["tableau"] == chemin for c in self.corrections_actives())

    def donnees(self, chemin: str, corrigees: bool) -> pd.DataFrame:
        """Données d'origine ou corrigées d'un tableau ; l'origine n'est jamais modifiée."""
        origine = self.table(chemin).donnees
        if not corrigees:
            return origine
        resultat = origine.copy()
        for correction in self.corrections_actives():
            if correction["tableau"] != chemin:
                continue
            for colonne in correction["colonnes"]:
                masque = _masque(resultat[colonne], correction["valeur"])
                if masque.any():
                    serie = resultat[colonne]
                    if pd.api.types.is_integer_dtype(serie):
                        serie = serie.astype("Int64")  # les entiers restent entiers malgré les cellules vides
                    resultat[colonne] = serie.mask(masque)
        return resultat

    def profils(self, chemin: str, corrigees: bool) -> dict[str, ProfilColonne]:
        if not (corrigees and self.est_corrige(chemin)):
            return self.table(chemin).profils
        donnees = self.donnees(chemin, True)
        return {c: inventaire.profil_colonne(donnees[c]) for c in donnees.columns}

    def sources(self) -> list[Source]:
        """Sources d'analyse dans l'ordre de la liste (SPEC § 3.5)."""
        liste = [
            Source(t.chemin, f"{t.nom} · {len(t.donnees)} lignes", "tableau", (t.chemin,))
            for t in sorted(self.tableaux, key=lambda t: t.nom)
        ]
        for a in sorted(self.associations_actives(), key=lambda a: (self.nom(a["principale"]), self.nom(a["secondaire"]))):
            tables = (a["principale"], a["secondaire"])
            titre = f"{self.nom(tables[0])} + {self.nom(tables[1])}"
            evaluation = self.evaluation(a)
            if evaluation.relation == "1-1":
                vues = [("1-1", "tableaux associés")]
            else:
                vues = [
                    ("resume", f"une ligne par {a['cle_principale']} (mesures résumées)"),
                    ("detail", "une ligne par mesure (détail)"),
                ]
            liste += [
                Source(f"{a['id']}:{genre}", f"{titre} · {suite}", genre, tables, a, evaluation.associees)
                for genre, suite in vues
            ]
        return liste

    def source_par_defaut(self, sources: list[Source]) -> Source | None:
        """La source associée ayant le plus de lignes associées, sinon la première."""
        associees = [s for s in sources if s.association]
        if associees:
            return max(associees, key=lambda s: s.associees)  # à égalité : la première de la liste
        return sources[0] if sources else None

    def construire(self, source: Source, corrigees: bool, resume: str = "Moyenne") -> DonneesSource:
        """Données d'une source, en version d'origine ou corrigée."""
        if source.genre == "tableau":
            chemin = source.tables[0]
            donnees = self.donnees(chemin, corrigees)
            return self._source(donnees, {c: chemin for c in donnees.columns}, source.tables)

        a = source.association
        principale, secondaire = source.tables
        cle_p, cle_s = a["cle_principale"], a["cle_secondaire"]
        donnees_p = self.donnees(principale, corrigees).reset_index(drop=True)
        donnees_s = self.donnees(secondaire, corrigees).reset_index(drop=True)

        if source.genre == "detail":
            ajout, trouvees = _joindre(donnees_s, cle_s, donnees_p, cle_p)
            parties = [(donnees_s, secondaire), (ajout, principale)]
            synthese = (
                f"{len(donnees_s)} mesures · {trouvees} rattachées à {self.nom(principale)} · "
                f"{len(donnees_s) - trouvees} sans correspondance"
            )
        else:
            if source.genre == "resume":
                identifiant = self.identifiants_actifs().get(secondaire, {}).get("colonne")
                resumees = _resumer(donnees_s, cle_s, identifiant, RESUMES[resume])
                ajout, trouvees = _joindre(donnees_p, cle_p, resumees, cle_s)
                ajout = ajout.drop(columns=cle_s)
                effectifs = Counter(donnees_s[cle_s].dropna().tolist())
                ajout["Nombre de mesures"] = [effectifs.get(v, 0) for v in donnees_p[cle_p].tolist()]
            else:
                ajout, trouvees = _joindre(donnees_p, cle_p, donnees_s, cle_s)
            parties = [(donnees_p, principale), (ajout, secondaire)]
            synthese = (
                f"{len(donnees_p)} lignes conservées · {trouvees} associées · "
                f"{len(donnees_p) - trouvees} sans correspondance"
            )

        tables, morceaux = {}, []
        for partie, chemin in parties:
            partie = partie.rename(columns=lambda c: f"{c} [{self.nom(chemin)}]")
            tables |= {c: chemin for c in partie.columns}
            morceaux.append(partie)
        resultat = self._source(pd.concat(morceaux, axis=1), tables, source.tables, synthese)
        if source.genre == "resume":
            resultat.effectifs = f"Nombre de mesures [{self.nom(secondaire)}]"
        return resultat

    def _source(self, donnees: pd.DataFrame, tables: dict, chemins: tuple, synthese: str | None = None) -> DonneesSource:
        resultat = DonneesSource(donnees, tables, synthese=synthese)
        for chemin in chemins:  # la principale d'abord
            libelle = (lambda c: c) if len(chemins) == 1 else (lambda c: f"{c} [{self.nom(chemin)}]")
            resultat.hors_mesures |= {libelle(c) for c in self.colonnes_identifiantes(chemin)} & set(donnees.columns)
            identifiant = self.identifiants_actifs().get(chemin)
            if identifiant and libelle(identifiant["colonne"]) in donnees.columns:
                resultat.identifiants.append(libelle(identifiant["colonne"]))
        return resultat


def _joindre(gauche: pd.DataFrame, cle_g: str, droite: pd.DataFrame, cle_d: str) -> tuple[pd.DataFrame, int]:
    """Lignes de `droite` (clé unique) alignées une à une sur `gauche`, et nombre de lignes associées."""
    droite = droite.reset_index(drop=True)
    connues = droite[cle_d].dropna()
    rangs = dict(zip(connues.tolist(), connues.index))
    positions = [rangs.get(v, -1) if pd.notna(v) else -1 for v in gauche[cle_g].tolist()]
    if -1 in positions:
        types = {}
        for colonne, serie in droite.items():
            if pd.api.types.is_bool_dtype(serie):
                types[colonne] = "boolean"
            elif pd.api.types.is_integer_dtype(serie):
                types[colonne] = "Int64"
        droite = droite.astype(types)
    return droite.reindex(positions).reset_index(drop=True), sum(p >= 0 for p in positions)


def _resumer(secondaire: pd.DataFrame, cle: str, identifiant: str | None, fonction: str) -> pd.DataFrame:
    """Colonnes numériques de la secondaire résumées par valeur de clé."""
    colonnes = [
        c
        for c in secondaire.columns
        if c not in (cle, identifiant)
        and pd.api.types.is_numeric_dtype(secondaire[c])
        and not pd.api.types.is_bool_dtype(secondaire[c])
    ]
    if not colonnes:
        return secondaire[[cle]].dropna().drop_duplicates()
    resume = secondaire.groupby(cle, sort=False)[colonnes].agg(fonction)
    if fonction in ("mean", "median"):
        resume = resume.astype("float64")
    return resume.reset_index()


# --- Console -----------------------------------------------------------------


def main() -> None:
    """Propositions et décisions de chaque campagne (`python -m explorateur.preparation`)."""
    sys.stdout.reconfigure(errors="replace")
    noms = inventaire.lister_campagnes(config.DONNEES)
    if not noms:
        print("Aucune campagne trouvée.")
    for nom in noms:
        chemin = config.DONNEES / nom
        preparation = charger_preparation(inventaire.charger_campagne(chemin, inventaire.signature(chemin)))
        print(f"\n=== {nom} ===")
        print("  Propositions :")
        for carte in preparation.propositions_association():
            for c in carte.candidats:
                e = c.evaluation
                print(
                    f"    {preparation.nom(c.principale)}.{c.cle_principale} ↔ "
                    f"{preparation.nom(c.secondaire)}.{c.cle_secondaire} ({RELATIONS[e.relation]}) : "
                    f"{e.lignes} lignes · {e.associees} associées · {e.sans_correspondance} sans correspondance"
                )
        for p in preparation.propositions_correction():
            print(
                f"    Valeur invalide {texte_valeur(p.valeur)} dans {preparation.nom(p.tableau)} "
                f"({', '.join(p.colonnes)}) : {p.cellules} cellule(s)"
            )
        if not preparation.nombre_propositions():
            print("    aucune")
        print("  Décisions :")
        for entree in preparation.profil["journal"]:
            print(f"    {entree['date']} — {entree['texte']}")
        if not preparation.profil["journal"]:
            print("    aucune")
        if preparation.nombre_ignorees():
            print(f"  Décisions ignorées : {preparation.nombre_ignorees()}")


if __name__ == "__main__":
    main()
