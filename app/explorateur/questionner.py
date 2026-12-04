"""Composeur du prompt, masquage, appel `claude -p` et export (SPEC § 5)."""

import re
import shutil
import string
import subprocess
import tempfile
from copy import deepcopy
from pathlib import Path, PurePosixPath

import pandas as pd

from explorateur import config

MODE_RESUME = "Résumé uniquement"
MODE_PLAGE = "Résumé + plage de lignes"
MODE_TOUTES = "Résumé + toutes les lignes"
MODES = (MODE_RESUME, MODE_PLAGE, MODE_TOUTES)

NOM_MASQUE = "(nom masqué)"
MESSAGE_VIDE = "Saisissez un message."
TROP_VOLUMINEUX = "Message trop volumineux"
INDISPONIBLE = (
    "Claude Code est indisponible (commande introuvable ou version trop ancienne). "
    "Votre message est conservé : l'aperçu permet de copier ou de télécharger le prompt."
)
OPTIONS_REQUISES = ("--safe-mode", "--tools", "--strict-mcp-config", "--no-session-persistence", "--system-prompt")


def aliases_vides() -> dict:
    return {"tableaux": {}, "colonnes": {}, "ids": {}}


def _milliers(n: int) -> str:
    return f"{n:,}".replace(",", " ")


# --- Alias -------------------------------------------------------------------


class _Alias:
    """Alias attribués à la première utilisation et stables ensuite (SPEC § 5.3)."""

    def __init__(self, aliases: dict | None):
        self.valeurs = deepcopy(aliases) if aliases else aliases_vides()

    def _attribuer(self, rubrique: str, cle: str, fabriquer) -> str:
        connus = self.valeurs[rubrique]
        if cle not in connus:
            connus[cle] = fabriquer(len(connus) + 1)
        return connus[cle]

    def tableau(self, chemin: str) -> str:
        lettres = string.ascii_uppercase
        return self._attribuer(
            "tableaux", chemin, lambda n: f"Tableau {lettres[n - 1] if n <= len(lettres) else n}"
        )

    def colonne(self, nom: str) -> str:
        return self._attribuer("colonnes", nom, lambda n: f"Colonne {n}")

    def identifiant(self, valeur: str) -> str:
        return self._attribuer("ids", valeur, lambda n: f"ID-{n:03d}")


def _masquer_question(question: str, preparation, alias: _Alias, noms: bool, colonnes: bool) -> str:
    """Remplace en une seule passe les noms cités comme mots entiers, sans tenir compte de la casse."""
    remplacements = {}  # nom en minuscules -> fonction donnant l'alias

    def ajouter(nom: str, remplacant) -> None:
        if nom.strip():
            remplacements.setdefault(nom.lower(), remplacant)

    if noms:
        campagne = preparation.campagne
        for forme in (campagne, campagne.replace("_", " "), campagne.replace(" ", "_")):
            ajouter(forme, lambda: NOM_MASQUE)
        for tableau in preparation.tableaux:
            fichier = PurePosixPath(tableau.chemin)
            for forme in (tableau.nom, tableau.chemin, fichier.name, fichier.stem):
                ajouter(forme, lambda c=tableau.chemin: alias.tableau(c))
    if colonnes:
        for tableau in preparation.tableaux:
            for colonne in tableau.donnees.columns:
                ajouter(colonne, lambda c=colonne: alias.colonne(c))
    if not remplacements:
        return question
    # Les noms les plus longs d'abord : un chemin prime sur le nom qu'il contient.
    motif = "|".join(re.escape(n) for n in sorted(remplacements, key=len, reverse=True))
    return re.sub(
        rf"(?<!\w)(?:{motif})(?!\w)",
        lambda m: remplacements.get(m.group(0).lower(), lambda: m.group(0))(),
        question,
        flags=re.IGNORECASE,
    )


# --- Données jointes ---------------------------------------------------------


def _resume_colonne(nom: str, profil, lignes: int, est_identifiant: bool, remplacee: bool) -> str:
    texte = f"- {nom} ({profil.type}) : {profil.renseignees}/{lignes} renseignées, {profil.distinctes} distinctes"
    if est_identifiant:
        return texte + ", identifiant"
    if profil.unique and profil.type in ("entier", "texte"):
        return texte + ", valeurs uniques"
    if profil.type in ("entier", "décimal") and not remplacee:
        return texte + (
            f", min {profil.minimum:.6g}, max {profil.maximum:.6g}, moyenne {profil.moyenne:.6g}"
        )
    return texte


def _valeurs_brutes(serie: pd.Series, type_colonne: str) -> pd.Series:
    """Entiers sans « .0 », même quand la colonne contient des cellules vides."""
    if type_colonne == "entier" and serie.abs().max() < 2**63:
        return serie.astype("Int64")
    return serie


def _csv(donnees: pd.DataFrame, colonnes: list[str], profils: dict, remplacees: set, noms: list[str], alias) -> str:
    series = []
    for colonne in colonnes:
        serie = _valeurs_brutes(donnees[colonne], profils[colonne].type)
        if colonne in remplacees:
            serie = pd.Series(
                [None if pd.isna(v) else alias.identifiant(str(v)) for v in serie.astype(object)],
                index=serie.index,
                dtype=object,
            )
        series.append(serie)
    tableau = pd.concat(series, axis=1)
    tableau.columns = noms
    return tableau.to_csv(index=False, lineterminator="\n").rstrip("\n")


def _bloc(preparation, chemin: str, colonnes: list[str], plage, etat: dict, alias: _Alias) -> tuple[str, int]:
    """Texte d'un tableau et nombre de lignes brutes qu'il contient.

    `plage` vaut None (résumé seul), "toutes" ou (première, dernière).
    """
    corrige = preparation.est_corrige(chemin)
    donnees = preparation.donnees(chemin, True)
    profils = preparation.profils(chemin, True)
    total = len(donnees)
    identifiant = preparation.identifiants_actifs().get(chemin, {}).get("colonne")
    remplacees = preparation.colonnes_identifiantes(chemin) if etat["remplacer_ids"] else set()
    titre = alias.tableau(chemin) if etat["masquer_noms"] else preparation.nom(chemin)
    noms = [alias.colonne(c) if etat["masquer_colonnes"] else c for c in colonnes]

    lignes = [
        f"### {titre} — {total} lignes au total",
        "Version : données corrigées (valeurs invalides confirmées remplacées par des cellules vides)"
        if corrige
        else "Version : données d'origine (aucune correction confirmée)",
        "Résumé des colonnes :",
    ]
    lignes += [
        _resume_colonne(nom, profils[c], total, c == identifiant, c in remplacees) for c, nom in zip(colonnes, noms)
    ]

    transmises = 0
    if plage == "toutes":
        extrait = donnees
        entete = f"Toutes les lignes ({total}) au format CSV :"
        transmises = total
    elif plage is not None and plage[0] <= total:
        debut, fin = plage[0], min(plage[1], total)
        extrait = donnees.iloc[debut - 1 : fin]
        transmises = fin - debut + 1
        entete = f"Lignes {debut} à {fin} incluses ({transmises}) au format CSV :"
    if transmises:
        lignes += [entete, "```csv", _csv(extrait, colonnes, profils, remplacees, noms, alias), "```"]
    return "\n".join(lignes), transmises


def _trop_volumineux(octets: int) -> str:
    return (
        f"{TROP_VOLUMINEUX} : {octets} octets sur {_milliers(config.PROMPT_MAX_OCTETS)}. "
        "Retirez des colonnes ou des lignes."
    )


def erreurs_apercu(resultat: dict, texte: str) -> list[str]:
    """Erreurs bloquantes de l'aperçu pour le texte affiché, modifié ou non (SPEC § 5.4)."""
    if texte == resultat["texte"]:
        return list(resultat["erreurs"])
    erreurs = [e for e in resultat["erreurs"] if not e.startswith(TROP_VOLUMINEUX)]
    octets = len(texte.encode("utf-8"))
    if octets > config.PROMPT_MAX_OCTETS:
        erreurs.append(_trop_volumineux(octets))
    if not texte.strip():
        erreurs.append(MESSAGE_VIDE)
    return erreurs


# --- Aide à la saisie --------------------------------------------------------


def suggestions(preparation) -> list[tuple[str, str, list[str]]]:
    """Questions proposées pour une conversation vide : (bouton, question, tableaux joints)."""
    tableaux = preparation.tableaux  # ordre de lecture (chemins relatifs)
    if not tableaux:
        return []
    premier = tableaux[0]
    propositions = [
        (
            "Pistes d'analyse",
            "Quelles analyses me recommandes-tu pour comparer les essais de cette campagne ?",
            [t.chemin for t in tableaux],
        ),
        (
            "Contrôle qualité",
            f"Quels contrôles qualité appliquer au tableau {premier.nom} avant de l'analyser ?",
            [premier.chemin],
        ),
    ]
    exclues = preparation.colonnes_identifiantes(premier.chemin)
    mesure = next(
        (c for c, p in premier.profils.items() if p.type in ("entier", "décimal") and c not in exclues), None
    )
    if mesure:
        associations = preparation.associations_actives()  # ordre d'enregistrement
        if associations:
            joints = [associations[0]["principale"], associations[0]["secondaire"]]
        else:
            joints = [t.chemin for t in tableaux[:2]]
        propositions.append(
            ("Facteurs d'influence", f"Quelles variables semblent influencer {mesure} et comment le vérifier ?", joints)
        )
    return propositions


def markdown_affichable(reponse: str) -> str:
    """Réponse préparée pour l'affichage : aucune image chargée et titres ramenés à `#####`."""
    reponse = reponse.replace("![", "\\![")  # l'image devient un simple lien, jamais chargé seul
    lignes, cloture = [], None
    for ligne in reponse.split("\n"):
        repere = re.match(r" {0,3}(`{3,}|~{3,})(.*)", ligne)
        if cloture:
            if repere and repere[1].startswith(cloture) and not repere[2].strip():
                cloture = None
        elif repere and not (repere[1][0] == "`" and "`" in repere[2]):
            cloture = repere[1]
        else:
            ligne = re.sub(r"^( {0,3})#{1,4}(?=\s)", r"\1#####", ligne)
        lignes.append(ligne)
    return "\n".join(lignes)


# --- Composeur ---------------------------------------------------------------


def composer(etat: dict, preparation) -> dict:
    """Seule fonction produisant le texte transmis (SPEC § 5.1 à 5.3).

    `etat` décrit la demande :
    `question`, `tableaux` (chemins), `colonnes` ({chemin: noms} ; toutes si absent),
    `mode`, `debut`, `fin`, `masquer_noms`, `masquer_colonnes`, `remplacer_ids`,
    `inclure_historique`, `messages` (conversation : `question_transmise`, `reponse`)
    et `aliases`.

    Renvoie {texte, erreurs, octets, tableaux, colonnes, lignes, historique,
    question_transmise, aliases} ; `aliases` est la copie à enregistrer après un
    envoi réussi.
    """
    etat = {
        "question": "",
        "tableaux": [],
        "colonnes": {},
        "mode": MODE_RESUME,
        "debut": 1,
        "fin": 20,
        "masquer_noms": False,
        "masquer_colonnes": False,
        "remplacer_ids": True,
        "inclure_historique": True,
        "messages": [],
        "aliases": None,
    } | etat
    alias = _Alias(etat["aliases"])
    erreurs = []
    chemins = [c for c in etat["tableaux"] if preparation.table(c)]

    question = etat["question"].strip()
    if not question:
        erreurs.append(MESSAGE_VIDE)

    plage = None
    if chemins and etat["mode"] == MODE_PLAGE:
        debut, fin = int(etat["debut"]), int(etat["fin"])
        if debut < 1 or fin < debut:
            erreurs.append("Plage invalide : indiquez une première ligne ≥ 1 et une dernière ligne ≥ première.")
        else:
            plage = (debut, fin)
            if fin - debut + 1 > config.PLAGE_MAX_LIGNES:
                erreurs.append(f"Plage trop longue : {config.PLAGE_MAX_LIGNES} lignes au maximum par tableau.")
    elif chemins and etat["mode"] == MODE_TOUTES:
        plage = "toutes"
        total = sum(len(preparation.table(c).donnees) for c in chemins)
        if total > config.TOUTES_MAX_LIGNES:
            erreurs.append(
                f"« Toutes les lignes » représente {total} lignes (maximum {_milliers(config.TOUTES_MAX_LIGNES)}) : "
                "utilisez une plage, moins de tableaux ou le résumé."
            )

    question_transmise = _masquer_question(
        question, preparation, alias, etat["masquer_noms"], etat["masquer_colonnes"]
    )
    campagne = NOM_MASQUE if etat["masquer_noms"] else preparation.campagne
    sections = [f"CONTEXTE\nCampagne : {campagne}"]
    if question_transmise:
        sections.append(f"QUESTION\n{question_transmise}")

    entrees = []
    if etat["inclure_historique"]:
        for message in etat["messages"]:
            entrees += [f"Utilisateur : {message['question_transmise']}", f"Claude : {message['reponse']}"]
        entrees = entrees[-config.HISTORIQUE_MAX_MESSAGES :]
    if entrees:
        titre = f"HISTORIQUE ({len(entrees)} derniers messages, sans les données jointes précédemment)"
        sections.append("\n".join([titre, *entrees]))

    blocs, nombre_colonnes, nombre_lignes = [], 0, 0
    for chemin in chemins:
        tableau = preparation.table(chemin)
        choisies = etat["colonnes"].get(chemin)
        colonnes = [c for c in tableau.donnees.columns if choisies is None or c in choisies]
        if not colonnes:
            erreurs.append(f"Sélectionnez au moins une colonne pour {tableau.nom}.")
            continue
        if isinstance(plage, tuple) and plage[0] > len(tableau.donnees):
            erreurs.append(f"{tableau.nom} ne contient que {len(tableau.donnees)} lignes.")
        bloc, lignes = _bloc(preparation, chemin, colonnes, plage, etat, alias)
        blocs.append(bloc)
        nombre_colonnes += len(colonnes)
        nombre_lignes += lignes
    if blocs:
        introduction = (
            "DONNÉES JOINTES À CE MESSAGE\n"
            "Profils calculés localement. Les tableaux sont indépendants : aucun rapprochement implicite."
        )
        sections.append("\n\n".join([introduction, *blocs]))

    texte = "\n\n".join(sections)
    octets = len(texte.encode("utf-8"))
    if octets > config.PROMPT_MAX_OCTETS:
        erreurs.append(_trop_volumineux(octets))
    return {
        "texte": texte,
        "erreurs": erreurs,
        "octets": octets,
        "tableaux": len(blocs),
        "colonnes": nombre_colonnes,
        "lignes": nombre_lignes,
        "historique": len(entrees),
        "question_transmise": question_transmise,
        "aliases": alias.valeurs,
    }


# --- Appel de Claude Code ----------------------------------------------------


def dossier_de_travail() -> Path:
    """Dossier vide dédié, hors de l'application : la CLI n'y trouve aucune consigne de projet."""
    dossier = Path(tempfile.gettempdir()) / "explorateur-claude"
    dossier.mkdir(parents=True, exist_ok=True)
    return dossier


def _sortie(flux) -> str:
    return (flux or b"").decode("utf-8", errors="replace").replace("\r\n", "\n").strip()


def verifier_cli(executeur=subprocess.run) -> str | None:
    """Chemin de `claude` si la commande est présente et compatible (SPEC § 5.5)."""
    exe = shutil.which("claude")
    if exe is None:
        return None
    try:
        resultat = executeur(
            [exe, "--help"],
            capture_output=True,
            timeout=config.AIDE_TIMEOUT_S,
            cwd=dossier_de_travail(),
            shell=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    aide = _sortie(resultat.stdout)
    return exe if all(option in aide for option in OPTIONS_REQUISES) else None


def envoyer(texte: str, executeur=subprocess.run, exe: str | None = None) -> dict:
    """Transmet le texte à Claude Code par stdin et renvoie {reponse, erreur} (SPEC § 5.5)."""

    def echec(message: str) -> dict:
        return {"reponse": None, "erreur": message}

    exe = exe or shutil.which("claude")
    if exe is None:
        return echec(INDISPONIBLE)
    commande = [
        exe, "-p", "--safe-mode", "--tools", "", "--strict-mcp-config", "--no-session-persistence",
        "--output-format", "text", "--system-prompt", config.CONSIGNES_CLAUDE,
    ]  # fmt: skip
    try:
        resultat = executeur(
            commande,
            input=texte.encode("utf-8"),  # en octets : aucune conversion des fins de ligne
            capture_output=True,
            timeout=config.CLAUDE_TIMEOUT_S,
            cwd=dossier_de_travail(),
            shell=False,
        )
    except subprocess.TimeoutExpired:
        return echec(f"Claude Code n'a pas répondu en {config.CLAUDE_TIMEOUT_S} s")
    except OSError:
        return echec(INDISPONIBLE)
    if resultat.returncode != 0:
        return echec(f"Claude Code a renvoyé une erreur : {_sortie(resultat.stderr)[:200]}")
    reponse = _sortie(resultat.stdout)
    if not reponse:
        return echec("Claude Code a renvoyé une réponse vide.")
    return {"reponse": reponse, "erreur": None}


# --- Export ------------------------------------------------------------------


def exporter_markdown(campagne: str, messages: list) -> str:
    """Export Markdown de la conversation, avec le texte exact de chaque envoi (SPEC § 5.4)."""
    parties = [f"# Conversation · {campagne}"]
    for i, message in enumerate(messages, 1):
        texte = message["texte"]
        plus_longue = max((len(suite) for suite in re.findall(r"`+", texte)), default=0)
        cloture = "`" * max(3, plus_longue + 1)
        mention = " · contient des lignes de données" if message["lignes"] else ""
        parties += [
            f"## Échange {i}",
            "**Question**",
            message["question"],
            f"<details>\n<summary>Prompt transmis · {message['octets']} octets{mention}</summary>",
            f"{cloture}text\n{texte}\n{cloture}",
            "</details>",
            "**Réponse**",
            message["reponse"],
        ]
    return "\n\n".join(parties) + "\n"
