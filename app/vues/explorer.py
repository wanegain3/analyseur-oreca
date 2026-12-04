"""Page « Explorer les données » (interface.md § 5)."""

import plotly.express as px
import streamlit as st

from explorateur import analyses, config, preparation
from explorateur.analyses import texte_cellule
from vues import donnees, entete, ouvrir

TITRE = "Explorer les données"

ORIGINE = "Données d'origine"
CORRIGEES = "Données corrigées"
VERSIONS = {ORIGINE: "Origine", CORRIGEES: "Corrigées"}
ONGLETS = ["Tableaux", "Graphiques X/Y", "Distributions", "Comparateur", "Corrélations", "Agrégations", "Qualité"]
AIDE_VERSION = (
    "Données d'origine : les fichiers lus tels quels. "
    "Données corrigées : les mêmes données, où les valeurs invalides confirmées dans Préparer sont remplacées "
    "par des cellules vides et donc ignorées des calculs. "
    "Aucune ligne n'est supprimée ni aucun fichier modifié. "
    "Sans correction confirmée, les deux versions sont identiques."
)
AUCUNE_MESURE = "Aucune variable numérique dans cette source."


class Vue:
    """Source affichée et ce que les onglets en partagent."""

    def __init__(self, campagne: str, prep, source, corrigees: bool, resume: str):
        self.campagne = campagne
        self.prep = prep
        self.source = source
        self.corrigees = corrigees
        contenu = prep.construire(source, corrigees, resume)
        self.df = contenu.donnees
        self.contenu = contenu
        self.profils = analyses.profils(self.df)
        self.mesures = analyses.mesures(self.profils, contenu.hors_mesures)
        self.variables = analyses.mesures_variables(self.profils, contenu.hors_mesures)

    def cle(self, nom: str) -> str:
        return f"{nom}_{self.campagne}_{self.source.id}"


# --- Réglages conservés ------------------------------------------------------
# Streamlit oublie un widget qui n'est plus affiché (autre onglet, source ou page) :
# sa valeur est gardée à part et restaurée à son retour.


def _preparer_widget(cle: str, defaut, valide=lambda valeur: True) -> None:
    memoire = st.session_state.setdefault("_memoire", {})
    if cle not in st.session_state and cle in memoire:
        st.session_state[cle] = memoire[cle]
    if cle not in st.session_state or not valide(st.session_state[cle]):
        st.session_state[cle] = defaut


def _memoriser(cle: str, valeur):
    st.session_state.setdefault("_memoire", {})[cle] = valeur
    return valeur


def _liste(colonne, libelle: str, options: list, cle: str, defaut=None, **parametres):
    """`selectbox` dont une sélection absente ou devenue invalide revient au choix par défaut."""
    _preparer_widget(cle, options[0] if defaut is None else defaut, lambda v: v in options)
    return _memoriser(cle, colonne.selectbox(libelle, options, key=cle, **parametres))


def _choix_multiple(colonne, libelle: str, options: list, cle: str, defaut: list, **parametres) -> list:
    """`multiselect` qui retire les valeurs disparues ; si aucune ne reste, le défaut revient."""
    _preparer_widget(cle, defaut)
    choisies = st.session_state[cle]
    valides = [v for v in choisies if v in options]
    if len(valides) != len(choisies):
        st.session_state[cle] = valides or defaut
    return _memoriser(cle, colonne.multiselect(libelle, options, key=cle, **parametres))


# --- Page --------------------------------------------------------------------


def render(campagne: str | None) -> None:
    if not entete(TITRE, campagne):
        return
    prep = preparation.charger_preparation(donnees.charger(campagne))
    if not prep.tableaux:
        st.info("Aucun tableau exploitable dans cette campagne.")
        return
    vue = _selection(campagne, prep)
    if vue.contenu.synthese:
        st.caption(vue.contenu.synthese)
    if vue.corrigees and not any(prep.est_corrige(c) for c in vue.source.tables):
        st.caption("Aucune correction confirmée : version identique aux données d'origine.")
    _onglets(vue)


def _selection(campagne: str, prep) -> Vue:
    sources = {s.id: s for s in prep.sources()}
    colonnes = st.columns([4, 2, 2, 1, 1, 1], vertical_alignment="bottom")
    identifiant = _liste(
        colonnes[0],
        "Quelles données analyser ?",
        list(sources),
        f"source_{campagne}",
        prep.source_par_defaut(list(sources.values())).id,
        format_func=lambda i: sources[i].libelle,
    )
    source = sources[identifiant]
    cle = f"version_{campagne}"
    _preparer_widget(cle, CORRIGEES)
    version = _memoriser(
        cle,
        colonnes[1].segmented_control(
            "Type de données", list(VERSIONS), format_func=VERSIONS.get, help=AIDE_VERSION, key=cle
        ),
    )
    resume = "Moyenne"
    if source.genre == "resume":
        resume = _liste(
            colonnes[2],
            "Comment résumer les mesures répétées ?",
            list(preparation.RESUMES),
            f"resume_{campagne}_{source.id}",
        )
    vue = Vue(campagne, prep, source, version == CORRIGEES, resume)
    colonnes[3].metric("Lignes", len(vue.df), help="Nombre de lignes de la source affichée.")
    colonnes[4].metric("Variables", vue.df.shape[1], help="Nombre de colonnes de la source affichée.")
    colonnes[5].metric(
        "Cellules vides", int(vue.df.isna().sum().sum()), help="Cellules sans valeur dans la version affichée."
    )
    return vue


def _onglets(vue: Vue) -> None:
    cle = f"onglet_{vue.campagne}"
    memoire = st.session_state.setdefault("_memoire", {})
    memorise = st.session_state.get(cle, memoire.get(cle))
    memorise = memorise if memorise in ONGLETS else None
    if memorise:
        st.session_state[cle] = memorise
    onglets = st.tabs(ONGLETS, key=cle, on_change="rerun", default=memorise)
    _memoriser(cle, st.session_state.get(cle))
    contenus = (_tableaux, _graphiques, _distributions, _comparateur, _correlations, _agregations, _qualite)
    for onglet, contenu in zip(onglets, contenus):
        if onglet.open:
            with onglet:
                contenu(vue)


def _milliers(n: int) -> str:
    return f"{n:,}".replace(",", " ")


# --- Onglets -----------------------------------------------------------------


def _tableaux(vue: Vue) -> None:
    champ, export = st.columns([30, 1], vertical_alignment="bottom")
    cle = vue.cle("recherche")
    _preparer_widget(cle, "")
    texte = _memoriser(
        cle,
        champ.text_input(
            "Rechercher", placeholder="Rechercher", icon=":material/search:", label_visibility="collapsed", key=cle
        ),
    )
    lignes = analyses.filtrer_lignes(vue.df, texte)
    export.download_button(
        "",
        analyses.export_csv(lignes),
        icon=":material/download:",
        width="content",
        help="Télécharger le CSV (toutes les lignes filtrées)",
        file_name="export.csv",
        mime="text/csv",
        key=vue.cle("export"),
    )
    st.dataframe(lignes.head(config.TABLEAU_MAX_LIGNES), hide_index=True)
    version = "données corrigées" if vue.corrigees else "données d'origine"
    legende = f"{_milliers(len(lignes))} ligne(s) filtrée(s) · export : toutes les lignes filtrées, version {version}"
    if len(lignes) > config.TABLEAU_MAX_LIGNES:
        legende += f" · affichage limité aux {_milliers(config.TABLEAU_MAX_LIGNES)} premières lignes"
    st.caption(legende)


def _graphiques(vue: Vue) -> None:
    if len(vue.mesures) < 2:
        st.info(
            "Au moins deux variables numériques sont nécessaires. "
            "Choisissez une autre source ou associez des tableaux dans Préparer."
        )
        return
    associee = vue.source.association is not None
    defaut_x, defaut_y = analyses.axes_par_defaut(
        vue.profils,
        vue.contenu.hors_mesures,
        vue.contenu.tables,
        vue.source.tables[0] if associee else None,
        vue.source.tables[1] if associee else None,
    )
    couleurs = analyses.colonnes_couleur(vue.profils, vue.contenu.effectifs)
    g, c, d, e = st.columns(4)
    x = _liste(g, "Axe horizontal (X)", vue.mesures, vue.cle("x"), defaut_x)
    y = _liste(c, "Axe vertical (Y)", vue.mesures, vue.cle("y"), defaut_y)
    serie = _liste(d, "Couleur / séries", ["Aucune", *couleurs], vue.cle("couleur"), disabled=not couleurs)
    serie = None if serie == "Aucune" else serie
    cle = vue.cle("trace")
    _preparer_widget(cle, "Points")
    trace = _memoriser(cle, e.segmented_control("Tracé", ["Points", "Courbe"], key=cle)) or "Points"

    points = analyses.points_xy(vue.df, x, y, serie, courbe=trace == "Courbe")
    if points.paires:
        options = {"x": "x", "y": "y", "labels": {"x": x, "y": y, "serie": serie or ""}}
        if serie:
            options |= {"color": "serie", "category_orders": {"serie": _ordre_series(vue.df[serie])}}
        if trace == "Courbe":
            figure = px.line(points.donnees, markers=True, **options)
        else:
            figure = px.scatter(points.donnees, **options)
        figure.update_layout(xaxis_title=x, yaxis_title=y, legend_title_text=serie or "")
        st.plotly_chart(figure)
    else:
        st.info("Aucun point exploitable pour les axes choisis.")
    legende = (
        f"{_milliers(points.paires)} points tracés · {_milliers(points.ignorees)} ligne(s) ignorée(s) "
        "(valeur manquante sur X ou Y)"
    )
    if points.echantillonne:
        legende += (
            f" · affichage échantillonné : {_milliers(config.GRAPHIQUE_MAX_POINTS)} points sur "
            f"{_milliers(points.paires)}, statistiques calculées sur toutes les lignes"
        )
    st.caption(legende)


def _ordre_series(serie) -> list[str]:
    """Séries dans l'ordre de leurs valeurs ; les lignes sans série en dernier."""
    valeurs = sorted(serie.dropna().unique().tolist())
    return [texte_cellule(v) for v in valeurs] + [analyses.SERIE_VIDE]


def _distributions(vue: Vue) -> None:
    if not vue.mesures:
        st.info(AUCUNE_MESURE)
        return
    defaut = analyses.variable_par_defaut(vue.profils, vue.contenu.hors_mesures)
    variable = _liste(st, "Variable", vue.mesures, vue.cle("variable"), defaut)
    resultat = analyses.distribution(vue.df[variable])
    if len(resultat.classes):
        figure = px.bar(resultat.classes, x="centre", y="effectif", labels={"centre": variable, "effectif": "Effectif"})
        figure.update_traces(width=resultat.largeur)
        st.plotly_chart(figure)
    colonnes = st.columns(7)
    colonnes[0].metric("Effectif", resultat.effectif)
    colonnes[1].metric("Manquantes", resultat.manquantes)
    colonnes[2].metric("Minimum", _decimal(resultat.minimum))
    colonnes[3].metric("Médiane", _decimal(resultat.mediane))
    colonnes[4].metric("Moyenne", _decimal(resultat.moyenne))
    colonnes[5].metric("Maximum", _decimal(resultat.maximum))
    colonnes[6].metric("Écart-type", _decimal(resultat.ecart_type), help="Écart-type de l'échantillon (n − 1).")
    st.caption(
        f"{resultat.atypiques} valeur(s) atypique(s) selon la règle de Tukey : information seulement, aucune exclusion."
    )


def _decimal(valeur: float | None) -> str:
    return "—" if valeur is None else format(valeur, ".6g")


def _comparateur(vue: Vue) -> None:
    identifiants = analyses.identifiants_possibles(vue.profils, vue.contenu.identifiants)
    if not identifiants:
        if vue.source.genre == "detail":
            st.info(
                "Aucun identifiant unique dans cette source. La vue détaillée contient plusieurs lignes par essai : "
                "utilisez la vue « une ligne par… (mesures résumées) » ou l'onglet Agrégations."
            )
        else:
            st.info(
                "Aucun identifiant unique dans cette source. "
                "Déclarez une colonne identifiant dans Préparer › Identifiants d'essais."
            )
        return
    colonnes = st.columns([2, 2, 3, 3])
    identifiant = _liste(colonnes[0], "Identifiant", identifiants, vue.cle("identifiant"))
    valeurs = vue.df[identifiant].tolist()
    suffixe = f"{vue.cle('comparateur')}_{identifiant}"
    reference = _liste(colonnes[1], "Essai de référence", valeurs, f"reference_{suffixe}", format_func=texte_cellule)
    essais = _choix_multiple(
        colonnes[2],
        "Essais comparés",
        [v for v in valeurs if v != reference],
        f"essais_{suffixe}",
        analyses.essais_par_defaut(valeurs, reference),
        format_func=texte_cellule,
    )
    possibles = [m for m in vue.variables if m != identifiant]
    choisies = _choix_multiple(
        colonnes[3], "Mesures", possibles, f"mesures_{suffixe}", possibles[: config.COMPARATEUR_MESURES]
    )
    if not essais or not choisies:
        st.info("Ajoutez au moins un essai et une mesure.")
        return
    ecarts = analyses.comparer(vue.df, identifiant, reference, essais, choisies)
    st.dataframe(ecarts, hide_index=True)
    premiere = ecarts[ecarts["Mesure"] == choisies[0]]
    figure = px.bar(
        premiere.assign(Essai=[texte_cellule(v) for v in premiere["Essai"].tolist()]),
        x="Essai",
        y="Écart relatif (%)",
        title=f"Écart relatif · {choisies[0]}",
    )
    figure.update_xaxes(type="category")
    st.plotly_chart(figure)
    st.caption("Écart = valeur − référence · écart relatif = écart / |référence| × 100 ; cellule vide si la référence vaut 0 ou manque.")


def _correlations(vue: Vue) -> None:
    if len(vue.variables) < 2:
        st.info("Au moins deux mesures numériques variables sont nécessaires.")
        return
    matrice, paires = analyses.correlations(vue.df, vue.variables)
    choisies = _choix_multiple(
        st, "Mesures à afficher", vue.variables, vue.cle("correlees"), vue.variables[: config.CORRELATIONS_AFFICHEES]
    )
    if len(choisies) >= 2:
        figure = px.imshow(
            matrice.loc[choisies, choisies],
            zmin=-1,
            zmax=1,
            color_continuous_scale="RdBu_r",
            text_auto=".2f",
            aspect="auto",
        )
        st.plotly_chart(figure)
    else:
        st.info("Sélectionnez au moins deux mesures à afficher.")
    st.subheader(
        "Paires les plus corrélées",
        anchor=False,
        help="Corrélation de Pearson, calculée sur les paires de valeurs renseignées. "
        "Une corrélation ne prouve pas une causalité.",
    )
    st.dataframe(paires, hide_index=True)


def _agregations(vue: Vue) -> None:
    if not vue.mesures:
        st.info(AUCUNE_MESURE)
        return
    groupes = analyses.colonnes_regroupement(vue.profils, vue.contenu.effectifs)
    if not groupes:
        st.info(
            "Aucune colonne de regroupement. Un regroupement nécessite une colonne texte "
            f"({config.REGROUPEMENT_TEXTE_MAX} valeurs au plus) ou entière "
            f"({config.REGROUPEMENT_ENTIER_MAX} valeurs au plus), par exemple une configuration ou un capteur."
        )
        return
    groupe = _liste(st, "Regrouper par", groupes, vue.cle("groupe"))
    mesure = _liste(st, "Mesure", vue.mesures, vue.cle("mesure_agregee"))
    resultat = analyses.agreger(vue.df, groupe, mesure)
    st.dataframe(resultat, hide_index=True)
    figure = px.bar(
        resultat.assign(Groupe=[texte_cellule(v) for v in resultat["Groupe"].tolist()]),
        x="Groupe",
        y="Moyenne",
        labels={"Moyenne": f"Moyenne · {mesure}"},
    )
    figure.update_xaxes(type="category")
    st.plotly_chart(figure)


def _qualite(vue: Vue) -> None:
    doublons, resume = analyses.qualite(vue.df)
    corrections = [c for c in vue.prep.corrections_actives() if c["tableau"] in vue.source.tables]
    invalidees = (
        sum(vue.prep.cellules(c["tableau"], c["colonnes"], c["valeur"]) for c in corrections) if vue.corrigees else 0
    )
    a, b, c = st.columns(3)
    a.metric("Lignes", len(vue.df))
    b.metric("Lignes en double", doublons, help="Lignes dont toutes les colonnes sont égales à celles d'une ligne précédente.")
    c.metric("Valeurs invalidées", invalidees, help="Cellules vidées par les corrections confirmées (version corrigée).")

    presentes = analyses.sentinelles(vue.df)
    if presentes:
        elements = " ; ".join(
            f"{valeur:g} dans {colonne} ({_milliers(cellules)} cellule(s))" for colonne, valeur, cellules in presentes
        )
        st.warning(f"Valeurs à vérifier (souvent utilisées pour « pas de mesure ») : {elements}.")
        with st.container(horizontal=True, vertical_alignment="center"):
            st.markdown("Si elles sont invalides, déclarez-les comme", width="content")
            if st.button(
                "valeurs invalides",
                type="tertiary",
                help="Ouvre Préparer › Valeurs invalides, formulaire de déclaration ouvert.",
                key=vue.cle("sentinelles"),
            ):
                st.session_state[f"decl_ouvert_{vue.campagne}"] = True
                ouvrir("preparer")

    if corrections:
        st.caption(
            "Corrections confirmées : "
            + " ; ".join(
                f"valeur {preparation.texte_valeur(c['valeur'])} dans {vue.prep.nom(c['tableau'])} "
                f"({', '.join(c['colonnes'])})"
                for c in corrections
            )
        )
    else:
        st.caption("Aucune règle de nettoyage confirmée.")
    st.dataframe(resume, hide_index=True)
    st.caption("Valeurs atypiques selon la règle de Tukey : information seulement, aucune exclusion.")
