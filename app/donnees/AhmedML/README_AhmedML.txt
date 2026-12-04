AHMEDML — DONNÉES CFD RÉELLES
============================

Source : https://huggingface.co/datasets/neashton/ahmedml
Jeu de données public de simulations aérodynamiques CFD (OpenFOAM) autour
du corps d'Ahmed, une géométrie simplifiée de véhicule utilisée en recherche.
Licence annoncée par la source : CC BY-SA 4.0 (attribution requise).

FICHIERS PRÉSENTS
----------------
force_mom_all.csv (~20 Ko)
  Résultats globaux de 500 simulations : identifiant du run, coefficient
  de traînée (Cd/Cx) et coefficient de portance (Cl).

geo_parameters_all.csv (~74 Ko)
  Paramètres géométriques de 499 configurations du corps d'Ahmed.
  Permet de relier forme du véhicule et performances aérodynamiques.
  Attention : une configuration n'a pas de paramètres géométriques associés.

run1/ et run69/
  Chaque dossier contient deux coupes CFD au format VTK PolyData (.vtp) :
  - slice_y0.vtp (~12 Mo) : champ local sur le plan y = 0 ;
  - slice_z0.vtp (~2 Mo) : champ local sur le plan z = 0.
  Les fichiers contiennent des points/mailles et des grandeurs locales
  calculées (pression, vitesse, turbulence, etc., selon les champs présents).

UTILISATION POUR L'EXPLORATION
----------------------
Les deux CSV permettent d'explorer l'ensemble des simulations : tableaux,
distributions, corrélations, tendances et sélection de configurations à comparer.

Les coupes VTP permettent d'explorer les champs spatiaux des runs 1 et 69,
puis de comparer les mesures sur des plans équivalents, sous réserve de vérifier
les variables, unités et coordonnées effectivement compatibles.

Pour les autres runs, la comparaison globale reste possible, mais une
comparaison spatiale exige leurs fichiers détaillés correspondants.

Ces données proviennent de simulations numériques réelles, pas d'essais en
soufflerie. Elles doivent rester distinctes des données
synthétiques d’autres campagnes.
