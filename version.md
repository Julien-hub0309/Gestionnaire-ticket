# Version 2.0 — Refactorisation POO

Le script unique `main_1.py` (une classe `Ticket` + une énorme classe `AppGestionTickets` de ~300 lignes) est découpé en trois modules.

## Nouvelle structure

| Fichier | Rôle | Classes |
| :--- | :--- | :--- |
| `db.py` | Données : modèles, SQLite, export `.md` | `Commentaire`, `Ticket`, `Database`, `TicketRepository`, `MarkdownExporter` |
| `display.py` | Interface seule, sans logique métier | `FormulaireTicket`, `CarteTicket`, `ListeTickets`, `DetailsTicket` |
| `main.py` | Point d'entrée et liaison des couches | `TicketService`, `AppGestionTickets` |

Dépendances : `main.py` → `display.py` → `db.py`. `db.py` n'importe rien de l'interface.

## Séparation des responsabilités

- `Ticket` ne gère plus les fichiers : l'export Markdown passe dans `MarkdownExporter`.
- `Ticket` devient un `dataclass`. Les commentaires sont des objets `Commentaire` (texte + date) et non plus des chaînes déjà formatées.
- `_construire_interface()` (~170 lignes) est éclaté en 4 widgets réutilisables, un par bloc de l'écran.
- `TicketService` fait le lien entre base, export et modèle. L'interface ne touche plus jamais aux fichiers ni à la base.
- Les widgets communiquent par callbacks (`on_creer`, `on_select`, `on_statut`, `on_commentaire`).

## Corrections de bugs

1. **Perte des données au redémarrage** : les tickets n'existaient qu'en mémoire. Ils sont maintenant stockés dans `tickets.db` (SQLite) et rechargés au lancement.
2. **Écrasement de fichiers `.md`** : le compteur d'ID repartait de 1 à chaque lancement et réécrasait `Ticket_001_*.md`. L'ID est désormais auto-incrémenté par la base.
3. **Widgets superposés dans la colonne détails** : le label « Motif » et sa zone de texte partageaient la même ligne de grille (idem pour les commentaires), ce qui forçait un décalage `pady=(25, 15)` bricolé. Chaque élément a maintenant sa propre ligne.
4. **Accents supprimés dans les noms de fichiers** : « Panne réseau » donnait `panne_r_seau`. Les accents sont maintenant translittérés (`panne_reseau`).
5. **Statut non validé** : n'importe quelle valeur devenait silencieusement « en cours ». `definir_statut` lève maintenant une `ValueError` pour une valeur inconnue. Même contrôle pour l'urgence.
6. **Titre vide possible côté modèle** : la validation n'existait que dans l'interface. Elle est maintenant dans `Ticket.__post_init__`.
7. **Commentaires vides** acceptés par le modèle : refusés dans `Ticket.ajouter_commentaire`.
8. **Erreur disque = plantage** : si l'export `.md` échoue (dossier verrouillé, droits), le ticket reste enregistré en base et l'utilisateur est prévenu par un message.
9. **Dossier `Ticket` relatif au dossier courant** : il dépend maintenant de l'emplacement du script (`Path(__file__)`), pas de l'endroit d'où on lance Python.
10. **Aucun ticket sélectionné visuellement** : la carte active est maintenant surlignée dans la liste.
11. **Liste vide** : affiche « Aucun ticket pour le moment. » au lieu d'un cadre vide.
12. **Entrée dans le champ titre** : valide désormais la création (comme dans le champ commentaire).
13. **Zone commentaires** : défile automatiquement vers le dernier commentaire ajouté.
14. **Fermeture** : la connexion à la base est fermée proprement à la sortie.

## Divers

- Typage (`from __future__ import annotations`) et docstrings ajoutés.
- Constantes `URGENCES`, `STATUTS`, `COULEURS_URGENCE` centralisées au lieu de chaînes répétées.
- Point d'entrée `main()` au lieu de code au niveau module.

## Fichiers générés à l'exécution

- `tickets.db` : base SQLite
- `Ticket/` : un `.md` par ticket, mis à jour à chaque changement de statut ou nouveau commentaire

## Lancer

```bash
pip install customtkinter
python main.py
```