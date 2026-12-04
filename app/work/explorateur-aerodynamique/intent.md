# Intent — Explorateur de données scientifiques

**Produit :** une application Streamlit locale pour les aérodynamiciens qui exploitent des résultats CFD (Fluent, Star-CCM+) et des essais en soufflerie. 
Le matin, après des calculs de nuit, ils doivent retrouver les nouveaux résultats, les rapprocher, les explorer et les comparer sans manipulations Excel répétitives.

## Problème

Les résultats arrivent sous forme de fichiers hétérogènes : séparateurs, colonnes, clés, niveaux de détail et codes de valeurs invalides varient d'une campagne à l'autre. Les rapprocher et les nettoyer à la main est long, source d'erreurs, et limite la part des données réellement exploitée.

## Utilisateurs

Ingénieurs et analystes scientifiques, peu familiers du développement. Ils veulent une interface claire, des actions explicites et des résultats vérifiables, sans configuration préalable.

## Résultat attendu

1. Chaque sous-dossier de `donnees/` est une campagne, découverte automatiquement, sans fichier de configuration.
2. L'application montre ce qui est lisible, ce qui ne l'est pas et pourquoi.
3. Elle propose les associations de tableaux fiables et les valeurs invalides connues (liste configurable) ; l'utilisateur confirme, refuse ou crée manuellement en un geste.
4. Elle offre sept analyses locales (tableaux, graphiques X/Y, distributions, comparaison à un essai de référence, corrélations, agrégations, qualité) sur les données d'origine ou corrigées.
5. La page **Questionner l'IA sur les données** permet une conversation avec Claude : l'utilisateur choisit précisément ce qui est transmis, peut vérifier le texte exact avant l'envoi et le retrouver après.
6. Une nouvelle campagne aux colonnes différentes fonctionne sans modifier le code.

## Rôles de Python et de Claude

- **Python fait tout le traitement** : lecture, profils, rapprochements, corrections, statistiques, graphiques, diagnostics et exports. L'application est complète et utile sans Claude ni connexion.
- **Claude est un interlocuteur facultatif** : il reçoit uniquement le texte composé par l'application après un clic explicite sur « Envoyer à Claude Code ». Il n'a accès à aucun fichier ni outil et n'exécute rien. Ses réponses sont des pistes, pas des preuves.

## Principes non négociables

- Données sources en **lecture seule** ; décisions enregistrées à part, réversibles.
- **Aucun nom de campagne, de fichier ou de colonne codé en dur** dans le code applicatif.
- Rien ne quitte le poste sans clic explicite sur l'envoi ; ce clic vaut pour ce seul message.
- Le masquage de libellés réduit l'exposition mais **ne garantit pas l'anonymat** des valeurs.
- Interface sobre et professionnelle, réglages avancés repliés.

## Contraintes de réalisation

L'application est construite avec Claude Code, **réalisée par lots courts** ([plan.md](plan.md)). Le périmètre est volontairement limité aux fonctions essentielles ; tout ce qui n'est pas décrit dans la [SPEC](spec.md) est hors périmètre.

**Hors périmètre de cette version :** formats natifs CFD et `.xlsx`, lignes d'en-tête multiples (unités), décodage des valeurs VTP, clés composées de plusieurs colonnes, associations plusieurs-à-plusieurs, comparaison entre campagnes, conversion d'unités, base de données, comptes utilisateurs.
