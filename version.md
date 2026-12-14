# Version 3.0 — Comptes utilisateurs, connexion et administration

## Nouveautés

### Page de connexion et création de compte
- Nouvel écran de démarrage `EcranConnexion` avec deux onglets : **Connexion** et **Créer un compte**.
- Case « Afficher le mot de passe », touche Entrée pour valider, messages d'erreur directement sous le formulaire.
- Après une création de compte réussie, l'écran bascule sur l'onglet Connexion avec l'identifiant déjà rempli.
- **Le tout premier compte créé devient automatiquement administrateur** (pas de mot de passe par défaut dans le code). L'écran l'indique tant qu'aucun compte n'existe.
- Bouton **Déconnexion** dans la barre du haut.

### Rôles et gestion des utilisateurs (admin)
- Deux rôles : `admin` et `utilisateur`.
- Fenêtre **Gestion des utilisateurs** (bouton visible uniquement pour les admins) :
  - créer un compte avec le rôle de son choix ;
  - changer le rôle d'un compte ;
  - activer / désactiver un compte (un compte désactivé ne peut plus se connecter) ;
  - réinitialiser un mot de passe (saisie masquée avec confirmation) ;
  - supprimer un compte (avec confirmation).
- Garde-fous :
  - un admin ne peut pas modifier le rôle, désactiver ou supprimer **son propre compte** ;
  - il doit toujours rester **au moins un administrateur actif** ;
  - le droit admin est **revérifié en base à chaque action** : un admin rétrogradé ou désactivé pendant sa session est refusé.

### Tickets liés aux comptes
- Chaque ticket et chaque commentaire enregistre son **auteur**.
- Un **utilisateur** ne voit et ne modifie que **ses tickets**. Un **admin** voit tous les tickets (l'auteur est affiché dans la liste).
- Les commentaires s'affichent sous la forme `[date] auteur : texte`, et le fichier `.md` contient une ligne **Auteur**.
- Supprimer un compte **conserve ses tickets** : l'auteur s'affiche alors « compte supprimé » (visibles par les admins uniquement).

## Sécurité
- Mots de passe hachés en **PBKDF2-HMAC-SHA256**, 600 000 itérations, sel aléatoire de 16 octets par compte. Aucun mot de passe en clair en base ni en mémoire longue durée.
- Comparaison des hashs en temps constant (`secrets.compare_digest`).
- Message unique **« Identifiants incorrects. »** que le compte existe ou non, plus un calcul de hash « leurre » pour les comptes inconnus (pas de fuite par temps de réponse).
- **Anti force brute** : 5 échecs sur un identifiant → blocage de 30 secondes.
- Règles : nom de 3 à 32 caractères (`A-Z a-z 0-9 . _ -`), unique sans tenir compte de la casse ; mot de passe de 8 à 128 caractères, différent du nom d'utilisateur.
- Requêtes SQL toutes paramétrées.

## Architecture

| Fichier | Contenu |
| :--- | :--- |
| `db.py` | `Utilisateur`, `Commentaire`, `Ticket`, `PasswordHasher`, `Database`, `UserRepository`, `TicketRepository`, `MarkdownExporter` |
| `display.py` | `EcranConnexion`, `VueTickets` (`BarreUtilisateur`, `FormulaireTicket`, `ListeTickets`, `CarteTicket`, `DetailsTicket`), `FenetreAdmin`, `DialogueMotDePasse` |
| `main.py` | `AuthService`, `UserAdminService`, `TicketService`, `AppGestionTickets` |

- `display.py` a aussi été modifié (nouveaux écrans) : à copier avec les deux autres fichiers.
- `TicketService` reçoit maintenant l'utilisateur courant et contrôle les accès.
- `AppGestionTickets` change de vue (connexion ↔ tickets) au lieu de tout construire au démarrage.

## Base de données
- Nouvelle table `users` ; colonnes `auteur_id` ajoutées à `tickets` et `commentaires`.
- **Migration automatique** : une base `tickets.db` de la v2.0 est mise à jour au lancement, sans perte de tickets. Les anciens tickets n'ont pas d'auteur et ne sont visibles que par les admins.

## Corrections au passage
- Un échec de `changer_statut` ne laisse plus l'interface désynchronisée (la sélection est réaffichée dans tous les cas).
- Liste des tickets : titre « Mes tickets » pour un utilisateur, « Tickets enregistrés » pour un admin.

## Tests effectués
- Logique complète testée en automatique (inscription, 1er compte admin, validations, hash, connexion, blocage, droits sur les tickets, toutes les actions admin et leurs garde-fous, migration d'une base v2, export en erreur) : **tout passe**.
- L'**affichage** n'a pas pu être lancé dans mon environnement (pas de tkinter) : à vérifier visuellement au premier lancement.

## Limites connues
- Un utilisateur ne peut pas encore changer son propre mot de passe (seul un admin peut le réinitialiser).
- Le blocage anti force brute est gardé en mémoire : il est remis à zéro au redémarrage de l'application.

## Lancer

```bash
pip install customtkinter
python main.py
```

Au premier lancement : onglet **Créer un compte** → ce compte est l'administrateur.