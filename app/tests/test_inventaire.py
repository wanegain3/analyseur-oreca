import pytest

from explorateur import config, inventaire
from outils import ecrire, ecrire_octets


def charger(dossier):
    return inventaire.charger_campagne(dossier, inventaire.signature(dossier))


def lire(tmp_path, texte, nom="table.csv"):
    """Inventaire et tableau (ou None) d'un seul fichier."""
    return inventaire.lire_fichier(ecrire(tmp_path / nom, texte), nom)


def test_campagnes_sous_dossiers_seulement(tmp_path):
    ecrire(tmp_path / "campagne_b" / "table.csv")
    ecrire(tmp_path / "campagne_a" / "sous" / "table.csv")
    ecrire(tmp_path / "racine.csv")
    ecrire(tmp_path / ".cache" / "table.csv")
    ecrire(tmp_path / "~$verrou" / "table.csv")

    assert inventaire.lister_campagnes(tmp_path) == ["campagne_a", "campagne_b"]
    assert inventaire.a_des_fichiers_racine(tmp_path)


def test_dossier_absent(tmp_path):
    assert inventaire.lister_campagnes(tmp_path / "absent") == []
    assert not inventaire.a_des_fichiers_racine(tmp_path / "absent")


def test_fichiers_recursifs_tries_et_caches_ignores(tmp_path):
    ecrire(tmp_path / "z.csv")
    ecrire(tmp_path / "a" / "table.csv")
    ecrire(tmp_path / ".cache" / "table.csv")
    ecrire(tmp_path / "~$z.csv")

    assert inventaire.lister_fichiers(tmp_path) == ["a/table.csv", "z.csv"]


def test_signature_change_avec_le_fichier(tmp_path):
    ecrire(tmp_path / "table.csv")
    avant = inventaire.signature(tmp_path)
    ecrire(tmp_path / "table.csv", "cle,valeur\n1,0.5\n2,0.7\n3,0.9\n")

    assert inventaire.signature(tmp_path) != avant


def test_noms_courts_homonymes(tmp_path):
    ecrire(tmp_path / "a" / "table.csv")
    ecrire(tmp_path / "b" / "table.csv")
    ecrire(tmp_path / "seul.csv")

    assert [t.nom for t in charger(tmp_path).tableaux] == ["a/table", "b/table", "seul"]


@pytest.mark.parametrize("separateur", [",", ";", "\t", "|"])
def test_separateurs(tmp_path, separateur):
    texte = "\n".join(separateur.join(ligne) for ligne in (("x", "y"), ("1", "a"), ("2", "b"))) + "\n"

    fichier, tableau = lire(tmp_path, texte)

    assert fichier.statut == inventaire.EXPLOITABLE
    assert fichier.contenu == "2 lignes × 2 colonnes"
    assert list(tableau.donnees.columns) == ["x", "y"]
    assert tableau.donnees["x"].tolist() == [1, 2]


def test_tabulations_avec_cellule_vide(tmp_path):
    _, tableau = lire(tmp_path, "x\ty\tz\n1\t\t3\n4\t5\t6\n")

    assert tableau.donnees["z"].tolist() == [3, 6]
    assert tableau.donnees["y"].isna().tolist() == [True, False]


def test_crlf_derniere_colonne_entre_guillemets(tmp_path):
    chemin = ecrire_octets(tmp_path / "table.csv", b'x,y\r\n1,"a"\r\n2,"b"\r\n3,"c"\r\n')

    fichier, tableau = inventaire.lire_fichier(chemin, "table.csv")

    assert fichier.statut == inventaire.EXPLOITABLE
    assert tableau.donnees["y"].tolist() == ["a", "b", "c"]


def test_en_tetes_sans_espaces_de_bord(tmp_path):
    _, tableau = lire(tmp_path, " x , y \n1,2\n3,4\n")

    assert list(tableau.donnees.columns) == ["x", "y"]


def test_separateur_en_fin_de_ligne_sans_decalage(tmp_path):
    lignes = "".join(f"{i},{i + 1},\n" for i in range(40))

    _, tableau = lire(tmp_path, f"x,y\n{lignes}")

    assert tableau.donnees["x"].tolist() == list(range(40))
    assert tableau.donnees["y"].tolist() == list(range(1, 41))


def test_encodage_de_remplacement(tmp_path):
    chemin = ecrire_octets(tmp_path / "table.csv", "x;état\n1;é\n2;è\n".encode("cp1252"))

    fichier, tableau = inventaire.lire_fichier(chemin, "table.csv")

    assert fichier.contenu == "2 lignes × 2 colonnes · Encodage de remplacement (Windows-1252)"
    assert list(tableau.donnees.columns) == ["x", "état"]


def test_lecture_partielle(tmp_path):
    lignes = "".join(f"{i},{i}\n" for i in range(20))

    fichier, tableau = lire(tmp_path, f"x,y\n{lignes}5,6,7\n\n8,9\n")

    assert len(tableau.donnees) == 21
    assert fichier.avertissements == ("Lecture partielle : 1 lignes ignorées",)


def test_champ_multiligne_sans_avertissement(tmp_path):
    fichier, _ = lire(tmp_path, 'x,y\n1,"a\nb"\n2,"c"\n3,"d"\n')

    assert fichier.avertissements == ()


@pytest.mark.parametrize("nom", ["notice.txt", "notice.md"])
def test_texte_narratif_est_un_document(tmp_path, nom):
    texte = "Compte rendu de la nuit\nTout s'est bien passé.\nRien à signaler, à demain\n"

    fichier, tableau = lire(tmp_path, texte, nom)

    assert (fichier.statut, fichier.contenu) == (inventaire.DOCUMENT, "Document texte")
    assert tableau is None


@pytest.mark.parametrize(
    "texte, message",
    [
        ("une phrase\nune autre phrase bien plus longue\nfin\n", "Séparateur non reconnu : fichier non tabulaire"),
        ("x,y\n", "Moins de 2 colonnes ou aucune ligne de données"),
    ],
)
def test_csv_non_tabulaire(tmp_path, texte, message):
    fichier, _ = lire(tmp_path, texte)

    assert (fichier.statut, fichier.contenu) == (inventaire.ERREUR, message)


def test_autres_statuts(tmp_path, monkeypatch):
    assert lire(tmp_path, "x", "image.png")[0].contenu == "Document"
    autre = lire(tmp_path, "x", "binaire.dat")[0]
    assert (autre.statut, autre.contenu) == (inventaire.NON_PRIS_EN_CHARGE, "Extension non prise en charge")
    monkeypatch.setattr(config, "FICHIER_MAX_MO", 0)
    gros = lire(tmp_path, "x,y\n1,2\n")[0]
    assert (gros.statut, gros.contenu) == (inventaire.NON_PRIS_EN_CHARGE, "fichier trop volumineux pour cette version")


def test_fichier_vide_sans_bloquer_les_autres(tmp_path):
    ecrire(tmp_path / "a_vide.csv", "")
    ecrire(tmp_path / "b.csv")

    campagne = charger(tmp_path)

    assert (campagne.fichiers[0].statut, campagne.fichiers[0].contenu) == (inventaire.ERREUR, "Fichier vide")
    assert [t.nom for t in campagne.tableaux] == ["b"]
    assert campagne.lignes() == 2


def test_exception_de_lecture(tmp_path):
    chemin = ecrire_octets(tmp_path / "table.csv", b"x,y\n1,\x81\n")

    fichier, _ = inventaire.lire_fichier(chemin, "table.csv")

    assert fichier.statut == inventaire.ERREUR
    assert fichier.contenu.startswith("Lecture impossible (UnicodeDecodeError: ")


def test_entete_vtk_guillemets_simples(tmp_path):
    texte = "<?xml version='1.0'?>\n<VTKFile type='UnstructuredGrid'><Piece NumberOfPoints='1000'>\n"

    fichier, tableau = lire(tmp_path, texte, "maillage.vtp")

    assert (fichier.statut, fichier.contenu) == (inventaire.METADONNEES, "VTK UnstructuredGrid · 1000 points")
    assert tableau is None


def test_types_et_valeurs_uniques(tmp_path):
    _, tableau = lire(tmp_path, "n,x,t,v\n1,0.5,a,\n2,0.5,b,\n3,1.5,a,\n")
    profils = tableau.profils

    assert [profils[c].type for c in "nxtv"] == ["entier", "décimal", "texte", "vide"]
    assert profils["n"].unique and not profils["x"].unique and not profils["v"].unique
    assert (profils["x"].distinctes, profils["x"].renseignees, profils["v"].vides) == (2, 3, 3)
    assert profils["x"].mediane == 0.5
    assert profils["x"].ecart_type == pytest.approx(0.57735, abs=1e-5)
    assert profils["t"].moyenne is None


def test_atypiques_selon_tukey(tmp_path):
    _, tableau = lire(tmp_path, "i,x\n1,10\n2,11\n3,12\n4,13\n5,100\n")

    assert tableau.profils["x"].atypiques == 1


def test_textes_manquants(tmp_path):
    _, tableau = lire(tmp_path, "i;x\n1;1.5\n2;NA\n3;N/A\n4;NaN\n5;null\n6;\n7;2.5\n")
    profil = tableau.profils["x"]

    assert (profil.type, profil.renseignees, profil.vides) == ("décimal", 2, 5)


@pytest.mark.parametrize("texte", ["i;x\n1;1,25\n2;-3\n3;\n4;0,5\n", 'i,x\n1,"1,25"\n2,"-3"\n3,\n4,"0,5"\n'])
def test_virgule_decimale(tmp_path, texte):
    _, tableau = lire(tmp_path, texte)
    serie = tableau.donnees["x"]

    assert tableau.profils["x"].type == "décimal"
    assert serie.dropna().tolist() == [1.25, -3.0, 0.5]
    assert serie.isna().tolist() == [False, False, True, False]


def test_virgules_dans_un_texte_non_converties(tmp_path):
    _, tableau = lire(tmp_path, "i;t\n1;a,b\n2;c\n3;1,5\n")

    assert tableau.profils["t"].type == "texte"
    assert tableau.donnees["t"].tolist() == ["a,b", "c", "1,5"]


@pytest.mark.parametrize("seuil, type_attendu", [(0.9, "texte"), (0.7, "décimal"), (1.1, "texte")])
def test_seuil_decimal(tmp_path, monkeypatch, seuil, type_attendu):
    monkeypatch.setattr(config, "DECIMALE_SEUIL", seuil)
    _, tableau = lire(tmp_path, "i;x\n1;1,5\n2;2,5\n3;3,5\n4;abc\n5;4,5\n")

    assert tableau.profils["x"].type == type_attendu
    if type_attendu == "décimal":
        assert tableau.donnees["x"].isna().sum() == 1


def test_colonne_entiere_inchangee(tmp_path):
    _, tableau = lire(tmp_path, "i;x\n1;10\n2;20\n")

    assert tableau.profils["x"].type == "entier"
    assert tableau.donnees["x"].dtype.kind == "i"
