"""Point d'entrée : services métier (auth, admin, tickets) + fenêtre principale."""

from __future__ import annotations

import logging
import math
import time
from pathlib import Path
from tkinter import messagebox

import customtkinter as ctk

from db import (
    ROLE_ADMIN,
    ROLE_UTILISATEUR,
    ROLES,
    Database,
    MarkdownExporter,
    PasswordHasher,
    Ticket,
    TicketRepository,
    UserRepository,
    Utilisateur,
    valider_mot_de_passe,
    valider_nom_utilisateur,
)
from display import DialogueMotDePasse, EcranConnexion, FenetreAdmin, VueTickets

ctk.set_appearance_mode("Dark")  # "Dark", "Light" ou "System"
ctk.set_default_color_theme("blue")

log = logging.getLogger(__name__)


# ======================================================================
# Services métier
# ======================================================================
class AuthService:
    """Inscription et connexion (avec limitation des tentatives)."""

    MAX_ECHECS = 5
    DUREE_BLOCAGE = 30  # secondes

    def __init__(self, users: UserRepository, hasher: PasswordHasher):
        self.users = users
        self.hasher = hasher
        self._echecs: dict[str, tuple[int, float]] = {}  # nom -> (nb échecs, fin du blocage)

    def aucun_compte(self) -> bool:
        return self.users.compter() == 0

    def inscrire(self, nom: str, mot_de_passe: str, confirmation: str) -> Utilisateur:
        nom = valider_nom_utilisateur(nom)
        valider_mot_de_passe(mot_de_passe, nom)
        if mot_de_passe != confirmation:
            raise ValueError("Les deux mots de passe ne correspondent pas.")
        # Le tout premier compte devient administrateur (pas de mot de passe par défaut).
        role = ROLE_ADMIN if self.aucun_compte() else ROLE_UTILISATEUR
        return self.users.creer(nom, self.hasher.hasher(mot_de_passe), role)

    def connecter(self, nom: str, mot_de_passe: str) -> Utilisateur:
        cle = nom.strip().lower()
        self._verifier_blocage(cle)

        trouve = self.users.trouver_pour_connexion(nom.strip()) if nom.strip() else None
        if trouve is None:
            self.hasher.verifier_leurre(mot_de_passe)
            self._enregistrer_echec(cle)
            raise ValueError("Identifiants incorrects.")

        utilisateur, hash_stocke = trouve
        if not self.hasher.verifier(mot_de_passe, hash_stocke):
            self._enregistrer_echec(cle)
            raise ValueError("Identifiants incorrects.")
        if not utilisateur.actif:
            # Annoncé seulement après un mot de passe correct.
            raise PermissionError("Ce compte est désactivé. Contactez un administrateur.")

        self._echecs.pop(cle, None)
        return utilisateur

    def _verifier_blocage(self, cle: str) -> None:
        _, fin = self._echecs.get(cle, (0, 0.0))
        restant = fin - time.monotonic()
        if restant > 0:
            raise ValueError(f"Trop de tentatives. Réessayez dans {math.ceil(restant)} s.")

    def _enregistrer_echec(self, cle: str) -> None:
        nb, fin = self._echecs.get(cle, (0, 0.0))
        nb += 1
        if nb >= self.MAX_ECHECS:
            nb, fin = 0, time.monotonic() + self.DUREE_BLOCAGE
        self._echecs[cle] = (nb, fin)


class UserAdminService:
    """Actions réservées aux administrateurs. Le droit est revérifié en base à chaque appel."""

    def __init__(self, users: UserRepository, hasher: PasswordHasher):
        self.users = users
        self.hasher = hasher

    def _exiger_admin(self, acteur: Utilisateur) -> None:
        courant = self.users.par_id(acteur.id_utilisateur)
        if courant is None or not courant.actif or not courant.est_admin:
            raise PermissionError("Action réservée aux administrateurs.")

    def _cible(self, id_cible: int) -> Utilisateur:
        cible = self.users.par_id(id_cible)
        if cible is None:
            raise ValueError("Utilisateur introuvable.")
        return cible

    @staticmethod
    def _interdire_sur_soi(acteur: Utilisateur, cible: Utilisateur, action: str) -> None:
        if acteur.id_utilisateur == cible.id_utilisateur:
            raise ValueError(f"Vous ne pouvez pas {action} votre propre compte.")

    def _garder_un_admin(self, cible: Utilisateur) -> None:
        if (
            cible.est_admin
            and cible.actif
            and self.users.compter_admins_actifs(exclure_id=cible.id_utilisateur) == 0
        ):
            raise ValueError("Il doit rester au moins un administrateur actif.")

    def lister(self, acteur: Utilisateur) -> list[Utilisateur]:
        self._exiger_admin(acteur)
        return self.users.lister()

    def creer(self, acteur: Utilisateur, nom: str, mot_de_passe: str, role: str) -> Utilisateur:
        self._exiger_admin(acteur)
        nom = valider_nom_utilisateur(nom)
        valider_mot_de_passe(mot_de_passe, nom)
        if role not in ROLES:
            raise ValueError("Rôle invalide.")
        return self.users.creer(nom, self.hasher.hasher(mot_de_passe), role)

    def changer_role(self, acteur: Utilisateur, id_cible: int, role: str) -> None:
        self._exiger_admin(acteur)
        if role not in ROLES:
            raise ValueError("Rôle invalide.")
        cible = self._cible(id_cible)
        self._interdire_sur_soi(acteur, cible, "modifier le rôle de")
        if role != ROLE_ADMIN:
            self._garder_un_admin(cible)
        self.users.changer_role(cible.id_utilisateur, role)

    def definir_actif(self, acteur: Utilisateur, id_cible: int, actif: bool) -> None:
        self._exiger_admin(acteur)
        cible = self._cible(id_cible)
        self._interdire_sur_soi(acteur, cible, "désactiver")
        if not actif:
            self._garder_un_admin(cible)
        self.users.definir_actif(cible.id_utilisateur, actif)

    def reinitialiser_mot_de_passe(
        self, acteur: Utilisateur, id_cible: int, nouveau_mot_de_passe: str
    ) -> None:
        self._exiger_admin(acteur)
        cible = self._cible(id_cible)
        valider_mot_de_passe(nouveau_mot_de_passe, cible.nom)
        self.users.changer_mot_de_passe(cible.id_utilisateur, self.hasher.hasher(nouveau_mot_de_passe))

    def supprimer(self, acteur: Utilisateur, id_cible: int) -> None:
        self._exiger_admin(acteur)
        cible = self._cible(id_cible)
        self._interdire_sur_soi(acteur, cible, "supprimer")
        self._garder_un_admin(cible)
        self.users.supprimer(cible.id_utilisateur)


class TicketService:
    """Orchestre modèle, base de données et export Markdown, avec contrôle d'accès."""

    def __init__(self, repo: TicketRepository, exporter: MarkdownExporter):
        self.repo = repo
        self.exporter = exporter
        self.tickets: list[Ticket] = []

    @staticmethod
    def _autoriser(utilisateur: Utilisateur, ticket: Ticket) -> None:
        if not utilisateur.est_admin and ticket.auteur_id != utilisateur.id_utilisateur:
            raise PermissionError("Vous n'avez pas accès à ce ticket.")

    def charger(self, utilisateur: Utilisateur) -> list[Ticket]:
        """Admin : tous les tickets. Utilisateur : uniquement les siens."""
        auteur_id = None if utilisateur.est_admin else utilisateur.id_utilisateur
        self.tickets = self.repo.lister(auteur_id)
        return self.tickets

    def _exporter(self, ticket: Ticket) -> Path | None:
        """Exporte en .md ; une erreur disque ne doit pas perdre les données déjà en base."""
        try:
            return self.exporter.exporter(ticket)
        except OSError as erreur:
            log.warning("Export Markdown impossible pour %s : %s", ticket.numero, erreur)
            return None

    def creer(
        self, utilisateur: Utilisateur, titre: str, motif: str, urgence: str
    ) -> tuple[Ticket, Path | None]:
        ticket = Ticket(
            titre=titre, motif=motif, urgence=urgence,
            auteur_id=utilisateur.id_utilisateur, auteur=utilisateur.nom,
        )
        self.repo.ajouter(ticket)
        self.tickets.append(ticket)
        return ticket, self._exporter(ticket)

    def changer_statut(self, utilisateur: Utilisateur, ticket: Ticket, statut: str) -> None:
        self._autoriser(utilisateur, ticket)
        ticket.definir_statut(statut)
        self.repo.sauver_statut(ticket)
        self._exporter(ticket)

    def ajouter_commentaire(self, utilisateur: Utilisateur, ticket: Ticket, texte: str) -> None:
        self._autoriser(utilisateur, ticket)
        commentaire = ticket.ajouter_commentaire(texte, auteur=utilisateur.nom)
        self.repo.sauver_commentaire(ticket, commentaire, utilisateur.id_utilisateur)
        self._exporter(ticket)


# ======================================================================
# Application
# ======================================================================
class AppGestionTickets(ctk.CTk):
    def __init__(
        self, auth: AuthService, admin: UserAdminService, tickets: TicketService
    ):
        super().__init__()
        self.auth = auth
        self.admin = admin
        self.tickets = tickets
        self.utilisateur: Utilisateur | None = None
        self.ticket_selectionne: Ticket | None = None
        self.vue: ctk.CTkFrame | None = None
        self.fenetre_admin: FenetreAdmin | None = None

        self.title("HelpDesk Pro — Gestionnaire de Tickets")
        self.geometry("1180x740")
        self.minsize(950, 640)

        self.afficher_connexion()

    def _remplacer_vue(self, vue: ctk.CTkFrame) -> None:
        if self.vue is not None:
            self.vue.destroy()
        self.vue = vue
        vue.pack(fill="both", expand=True)

    # ------------------------------------------------------------------
    # Connexion / inscription / déconnexion
    # ------------------------------------------------------------------
    def afficher_connexion(self) -> None:
        self.utilisateur = None
        self.ticket_selectionne = None
        self._fermer_admin()
        self._remplacer_vue(
            EcranConnexion(
                self,
                on_connexion=self.connecter,
                on_inscription=self.inscrire,
                premier_compte=self.auth.aucun_compte(),
            )
        )

    def connecter(self, nom: str, mot_de_passe: str) -> None:
        ecran: EcranConnexion = self.vue  # type: ignore[assignment]
        try:
            utilisateur = self.auth.connecter(nom, mot_de_passe)
        except (ValueError, PermissionError) as erreur:
            ecran.afficher_erreur_connexion(str(erreur))
            ecran.effacer_mots_de_passe()
            return
        self.afficher_tickets(utilisateur)

    def inscrire(self, nom: str, mot_de_passe: str, confirmation: str) -> None:
        ecran: EcranConnexion = self.vue  # type: ignore[assignment]
        try:
            utilisateur = self.auth.inscrire(nom, mot_de_passe, confirmation)
        except ValueError as erreur:
            ecran.afficher_erreur_inscription(str(erreur))
            return
        message = "Compte créé"
        if utilisateur.est_admin:
            message += " (administrateur)"
        ecran.aller_a_connexion(utilisateur.nom, f"{message}. Vous pouvez vous connecter.")

    def deconnecter(self) -> None:
        self.afficher_connexion()

    # ------------------------------------------------------------------
    # Tickets
    # ------------------------------------------------------------------
    def afficher_tickets(self, utilisateur: Utilisateur) -> None:
        self.utilisateur = utilisateur
        self.ticket_selectionne = None
        vue = VueTickets(
            self,
            utilisateur,
            on_creer=self.creer_ticket,
            on_select=self.selectionner_ticket,
            on_statut=self.changer_statut,
            on_commentaire=self.ajouter_commentaire,
            on_admin=self.ouvrir_admin,
            on_deconnexion=self.deconnecter,
        )
        self._remplacer_vue(vue)
        vue.liste.afficher(self.tickets.charger(utilisateur))

    def creer_ticket(self) -> None:
        titre, motif, urgence = self.vue.formulaire.lire()
        try:
            ticket, chemin = self.tickets.creer(self.utilisateur, titre, motif, urgence)
        except ValueError as erreur:
            messagebox.showwarning("Champ requis", str(erreur))
            return

        self.vue.formulaire.reinitialiser()
        self.selectionner_ticket(ticket)

        if chemin:
            messagebox.showinfo(
                "Ticket créé", f"Le ticket {ticket.numero} a été créé et exporté :\n{chemin}"
            )
        else:
            messagebox.showwarning(
                "Export impossible",
                f"Le ticket {ticket.numero} est enregistré, mais l'export Markdown a échoué.",
            )

    def selectionner_ticket(self, ticket: Ticket) -> None:
        self.ticket_selectionne = ticket
        self.vue.details.afficher(ticket)
        self.vue.liste.afficher(self.tickets.tickets, ticket)

    def changer_statut(self, statut: str) -> None:
        if self.ticket_selectionne is None:
            return
        try:
            self.tickets.changer_statut(self.utilisateur, self.ticket_selectionne, statut)
        except (ValueError, PermissionError) as erreur:
            messagebox.showwarning("Statut", str(erreur))
        self.selectionner_ticket(self.ticket_selectionne)

    def ajouter_commentaire(self) -> None:
        if self.ticket_selectionne is None:
            return
        texte = self.vue.details.lire_commentaire()
        if not texte:
            return
        try:
            self.tickets.ajouter_commentaire(self.utilisateur, self.ticket_selectionne, texte)
        except (ValueError, PermissionError) as erreur:
            messagebox.showwarning("Commentaire", str(erreur))
            return
        self.vue.details.vider_commentaire()
        self.vue.details.afficher(self.ticket_selectionne)

    # ------------------------------------------------------------------
    # Administration
    # ------------------------------------------------------------------
    def ouvrir_admin(self) -> None:
        if self.utilisateur is None or not self.utilisateur.est_admin:
            return
        if self.fenetre_admin is not None and self.fenetre_admin.winfo_exists():
            self.fenetre_admin.lift()
            self.fenetre_admin.focus()
            return
        self.fenetre_admin = FenetreAdmin(
            self,
            self.utilisateur,
            on_creer=self._admin_creer,
            on_role=self._admin_role,
            on_actif=self._admin_actif,
            on_mdp=self._admin_mdp,
            on_supprimer=self._admin_supprimer,
        )
        self._rafraichir_admin()

    def _fermer_admin(self) -> None:
        if self.fenetre_admin is not None and self.fenetre_admin.winfo_exists():
            self.fenetre_admin.destroy()
        self.fenetre_admin = None

    def _rafraichir_admin(self) -> None:
        if self.fenetre_admin is None or not self.fenetre_admin.winfo_exists():
            return
        try:
            self.fenetre_admin.rafraichir(self.admin.lister(self.utilisateur))
        except PermissionError as erreur:
            self._fermer_admin()
            messagebox.showerror("Accès refusé", str(erreur))

    def _recharger_tickets(self) -> None:
        """Après une action admin (ex: suppression d'un compte), rafraîchit la liste."""
        if self.utilisateur is None or not isinstance(self.vue, VueTickets):
            return
        id_selection = self.ticket_selectionne.id_ticket if self.ticket_selectionne else None
        tickets = self.tickets.charger(self.utilisateur)
        self.ticket_selectionne = next((t for t in tickets if t.id_ticket == id_selection), None)
        if self.ticket_selectionne:
            self.vue.details.afficher(self.ticket_selectionne)
        self.vue.liste.afficher(tickets, self.ticket_selectionne)

    def _executer_admin(self, action, *args) -> bool:
        """Lance une action admin, affiche l'erreur éventuelle et rafraîchit les écrans."""
        try:
            action(self.utilisateur, *args)
            reussi = True
        except (ValueError, PermissionError) as erreur:
            messagebox.showwarning("Gestion des utilisateurs", str(erreur))
            reussi = False
        self._rafraichir_admin()  # remet aussi les interrupteurs/menus dans l'état réel
        self._recharger_tickets()
        return reussi

    def _admin_creer(self, nom: str, mot_de_passe: str, role: str) -> None:
        if self._executer_admin(self.admin.creer, nom, mot_de_passe, role):
            self.fenetre_admin.reinitialiser_creation()

    def _admin_role(self, id_cible: int, role: str) -> None:
        self._executer_admin(self.admin.changer_role, id_cible, role)

    def _admin_actif(self, id_cible: int, actif: bool) -> None:
        self._executer_admin(self.admin.definir_actif, id_cible, actif)

    def _admin_mdp(self, id_cible: int, nom: str) -> None:
        nouveau = DialogueMotDePasse(self.fenetre_admin, nom).demander()
        if nouveau is None:
            return
        if self._executer_admin(self.admin.reinitialiser_mot_de_passe, id_cible, nouveau):
            messagebox.showinfo("Mot de passe", f"Mot de passe de « {nom} » mis à jour.")

    def _admin_supprimer(self, id_cible: int, nom: str) -> None:
        if not messagebox.askyesno(
            "Supprimer le compte",
            f"Supprimer définitivement le compte « {nom} » ?\n"
            "Ses tickets sont conservés (auteur affiché « compte supprimé »).",
        ):
            return
        self._executer_admin(self.admin.supprimer, id_cible)


def main() -> None:
    logging.basicConfig(level=logging.WARNING)
    db = Database()
    hasher = PasswordHasher()
    users = UserRepository(db)
    app = AppGestionTickets(
        AuthService(users, hasher),
        UserAdminService(users, hasher),
        TicketService(TicketRepository(db), MarkdownExporter()),
    )
    try:
        app.mainloop()
    finally:
        db.close()


if __name__ == "__main__":
    main()