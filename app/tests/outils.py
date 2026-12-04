"""Petits jeux de données synthétiques communs aux tests."""

from pathlib import Path

from explorateur import inventaire, preparation

TABLEAU_CSV = "cle,valeur\n1,0.5\n2,0.7\n"


def ecrire(chemin: Path, texte: str = TABLEAU_CSV) -> Path:
    """Écrit un fichier texte en créant les dossiers nécessaires."""
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(texte, encoding="utf-8")
    return chemin


def ecrire_octets(chemin: Path, octets: bytes) -> Path:
    """Écrit un fichier octet pour octet (fins de ligne ou encodage imposés)."""
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_bytes(octets)
    return chemin


def preparer(racine: Path, fichiers: dict[str, str]) -> preparation.Preparation:
    """Préparation d'une campagne synthétique ; les profils vont dans `config.PROFILS`."""
    dossier = racine / "campagne_a"
    dossier.mkdir(parents=True, exist_ok=True)
    for nom, texte in fichiers.items():
        ecrire(dossier / nom, texte)
    campagne = inventaire.charger_campagne(dossier, inventaire.signature(dossier))
    return preparation.charger_preparation(campagne)
