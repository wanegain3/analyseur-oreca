# TP analyseur de données

## Préparation

1. Décompresser le kit, puis ouvrir un terminal dans `app/`.
2. Lancer Claude Code en mode auto, puis accepter la confiance du dossier :

```text
claude --permission-mode auto
```

## Étape 1 — Initialiser

```text
Lis intent.md, spec.md, interface.md et plan.md dans work/explorateur-aerodynamique/, puis réalise l'étape 1 du plan.
```

Dans un second terminal ouvert dans `app/`, lancer l'application (à laisser ouverte) :

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

**Vérifier** sur http://127.0.0.1:8501 : quatre pages en haut, campagne AhmedML dans la barre latérale.

## Étape 2 — Découvrir

```text
Réalise l'étape 2 du plan.
```

**Vérifier (AhmedML)** : 1 document · 2 données disponibles · 999 lignes · 0 erreur ; « Aperçu » affiche 20 lignes ; l'inventaire montre 4 VTP en « Métadonnées seules » et le README en « Document » (« Lire » l'ouvre).

**Simulons des nouvelles données** : copiez `formation/nouvelles_donnees/Soufflerie_Auto` dans `app/donnees/Soufflerie_Auto` puis cliquez sur **Actualiser**. Sélectionnez les données **Soufflerie Auto** : l'app doit découvrir 2 documents · 4 données disponibles · 12426 lignes · 0 erreur.

## Étape 3 — Préparer

```text
Réalise l'étape 3 du plan.
```

**Vérifier dans "Préparer" sur les données AhmedML** :
- Dans les détails de la proposition de rapprochement des tables "force_mom_all" e "geo_parameters_all" (relation un-à-un) », détection de : 500 conservées, 499 associées, 1 sans correspondance (n'acceptez pas tout de suite l'association)
- Dans « ＋ Créer une association », la sélection de la table "form_mom_all" et de la colonne clé `cd` affiche l'erreur : `« cd » (force_mom_all) est de type décimal…` ;
- Acceptez la proposition de rapprochement : la barre latérale doit afficher « Prêt pour l'exploration ».

**Vérifier dans "Préparer" sur les données Soufflerie Auto** : 
- Il devrait y avoir 3 propositions de rapprochements : tables "essais" + "acquisitions", tables "essais" + "champs_vitesse", tables "essais" + "pressions";
- Une valeur -9999 proposée pour champs_vitesse : u_moy_m_s, w_moy_m_s, u_rms_m_s, 243 cellules ;
- Confirmer le rapprochement "essais" + "pressions" et la correction -9999. La barre latérale devrait afficher "2 proposition(s) à examiner".

Acceptez tous les rapprochements puis passez à l'étape suivante.

## Étape 4 — Explorer

```text
Réalise l'étape 4 du plan.
```

**Vérifier dans "Explorer" sur les données AhmedML** : 
- Source par défaut "force_mom_all + geo_parameters_all" : 500 lignes, 499 associées, 1 sans correspondances ;
- Les visualisations fonctionnent.

**Vérifier dans "Explorer" sur les données Soufflerie Auto** :
- Plusieurs données sont disponibles pour analyses, et les visualisations fonctionnent également.

## Étape 5 — Questionner

```text
Réalise l'étape 5 du plan.
```

**Vérifier sur "Questionner" sur les données AhmedML** :
1. Un clic sur une suggestion remplit un prompt **sans l'envoyer** ;
2. On peut envoyer un prompt sans ajout de données et obtenir une réponse ;
3. On peut ajouter des données ;
4. On peut ajouter les derniers messages de la conversation lors d'un nouveau prompt ;
5. On peut exporter la conversation.


## Prompt unique pour réaliser le TP (à utiliser s'il reste peu de temps)

Avant de lancer, copier Soufflerie Auto avec la commande de l'étape 2. Puis :

```text
Lis intent.md, spec.md, interface.md et plan.md dans work/explorateur-aerodynamique/, puis réalise successivement les étapes 1 à 5 du plan, sans t'arrêter entre les étapes et en lançant les tests après chacune. Termine par un bilan court de chaque étape.
```

Une fois le travail de Claude terminé, lancer l'application (commande de l'étape 1) et dérouler les vérifications des étapes 1 à 5, y compris les tests Soufflerie Auto.

## À la fin — restaurer la sécurité

Quitter Claude Code (`/exit`), puis remplacer le contenu de `app/.claude/settings.json` par :

```json
{
  "$schema": "https://json.schemastore.org/claude-code-settings.json",
  "permissions": {
    "blockReadsOutsideWorkingDirectories": true,
    "blockWritesOutsideWorkingDirectories": true,
    "deny": [
      "Read(/.streamlit/secrets.toml)",
      "Edit(/.streamlit/secrets.toml)",
      "Read(/.env)",
      "Read(/.env.*)",
      "Edit(/.env)",
      "Edit(/.env.*)",
      "Edit(/donnees)",
      "Edit(/donnees/**)"
    ]
  }
}
```

**Réutiliser sur vos propres données :** cf. `formation/personnalisation.md`.