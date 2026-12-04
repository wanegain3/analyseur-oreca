"""Chemins, valeurs normatives (SPEC § 7) et consignes fixes de Claude (SPEC § 5.5)."""

from pathlib import Path

# Chemins
APP_DIR = Path(__file__).resolve().parents[1]
DONNEES = APP_DIR / "donnees"  # lecture seule
PROFILS = APP_DIR / "profils"

# Lecture des fichiers
FICHIER_MAX_MO = 200
SNIFF_OCTETS = 64 * 1024
SEPARATEUR_LIGNES = 20
SEPARATEUR_COHERENCE = 0.6
VTK_ENTETE_OCTETS = 8 * 1024
DECIMALE_SEUIL = 0.9
APERCU_LIGNES = 20

# Préparation
SEUIL_SUGGESTION = 0.9
VALEURS_MANQUANTES_TEXTE = ("", "NA", "N/A", "n/a", "NaN", "nan", "null", "NULL", "None")
VALEURS_SENTINELLES = (-9999, -999, -99, 9999, 99999, 999999)

# Analyses
REGROUPEMENT_TEXTE_MAX = 50
REGROUPEMENT_ENTIER_MAX = 20
COULEUR_MAX = 10
CLASSES_HISTOGRAMME = 20
COMPARATEUR_ESSAIS = 3
COMPARATEUR_MESURES = 2
CORRELATIONS_AFFICHEES = 12
CORRELATIONS_TOP = 8
PAIRES_MIN = 3
TABLEAU_MAX_LIGNES = 50_000
GRAPHIQUE_MAX_POINTS = 5_000

# Questionner
PROMPT_MAX_OCTETS = 200_000
PLAGE_MAX_LIGNES = 500
TOUTES_MAX_LIGNES = 2_000
HISTORIQUE_MAX_MESSAGES = 10
CLAUDE_TIMEOUT_S = 180
AIDE_TIMEOUT_S = 30

CONSIGNES_CLAUDE = (
    "Tu es un assistant d'analyse de données scientifiques (aérodynamique numérique et expérimentale). "
    "Tu n'as accès à aucun fichier ni outil : tu ne connais que le texte de ce message. "
    "Réponds en français, de façon concise et structurée. "
    "Distingue les faits fournis, tes hypothèses et les analyses complémentaires à mener localement. "
    "Ne prétends jamais avoir vérifié des données absentes du message."
)
