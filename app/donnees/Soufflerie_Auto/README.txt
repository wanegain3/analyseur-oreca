SOUFFLERIE_AUTO — DONNEES SYNTHETIQUES (2026)
================================================

SOURCE ET DROITS
Données 100 % SYNTHETIQUES générées pour évaluer un explorateur scientifique.
Ce ne sont PAS des mesures réelles, ni des résultats extraits, dérivés ou retraités de DrivAer.
Les documents DrivAer communiqués ont servi UNIQUEMENT à identifier des pratiques de fichiers
courantes en soufflerie (forces globales, prises de pression, champs PIV, valeurs invalides).
Référence documentaire externe : Loughborough University, DrivAer Experimental Aerodynamic Dataset
https://repository.lboro.ac.uk/articles/dataset/DrivAer_Experimental_Aerodynamic_Dataset/12881213
Ne pas redistribuer les données réelles DrivAer sans respecter leur licence CC BY-NC.

CONTENU (4 FICHIERS, AUCUN SOUS-DOSSIER)
- essais.csv : un point d'essai par ligne ; configuration, vitesse, lacet, incidence du volet,
  conditions d'air, forces, Cx, Cz, équilibre aérodynamique et indicateur de qualité.
- pressions.csv : capteurs localisés par point d'essai ; coefficients de pression moyens et RMS.
- champs_vitesse.csv : quelques plans spatiaux simplifiés issus d'un dispositif de type PIV ;
  u et w moyens, fluctuation RMS. Valeur -9999 = mesure invalide, à exclure.
- acquisitions.txt : acquisitions temporelles de pression sur deux points d'essai ;
  séparateur point-virgule (autres fichiers : virgule).

CONVENTIONS
Modèle de voiture de course fictif, 3 configurations (A/B/C), surface frontale de référence
0,142 m², coordonnées métriques et unités SI. Cx = coefficient de traînée positif.
Cz = coefficient vertical positif vers le haut ; Cz négatif = appui aérodynamique.
Les forces et coefficients sont cohérents à l'arrondi près : F = 0,5 rho U² S C.
« equilibre_avant_fraction » est une indication fictive d'équilibre de charges aérodynamiques,
non directement déductible des seuls capteurs de pression présents.
Les résultats comportent du bruit de mesure modélisé et des limites de qualité.
Les séries temporelles ne doivent pas être assimilées à des fréquences réelles de phénomène CFD.
On ne peut PAS comparer directement ces coefficients à AhmedML : géométrie, échelle,
conventions et conditions différentes.

UTILISATION PREVUE
Découvrir automatiquement les fichiers et colonnes, produire des visualisations,
faire des analyses statistiques, repérer de possibles anomalies, comparer des configurations,
et expliquer quelles données manquent pour des investigations plus poussées.
Les réponses et phénomènes intentionnels ne sont pas révélés dans ce dossier.
