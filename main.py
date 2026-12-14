"""Point d'entrée : service métier + fenêtre principale."""

from __future__ import annotations

import logging
from pathlib import Path
from tkinter import messagebox

import customtkinter as ctk

from db import Database, MarkdownExporter, Ticket, TicketRepository
from display import DetailsTicket, FormulaireTicket, ListeTickets

ctk.set_appearance_mode("Dark")  # "Dark", "Light" ou "System"
ctk.set_default_color_theme("blue")

log = logging.getLogger(__name__)


class TicketService:
    """Orchestre le modèle, la base de données et l'export Markdown."""

    def __init__(self, repo: TicketRepository, exporter: MarkdownExporter):
        self.repo = repo
        self.exporter = exporter
        self.tickets: list[Ticket] = repo.lister()

    def _exporter(self, ticket: Ticket) -> Path | None:
        """Exporte en .md ; une erreur disque ne doit pas perdre les données déjà en base."""
        try:
            return self.exporter.exporter(ticket)
        except OSError as erreur:
            log.warning("Export Markdown impossible pour %s : %s", ticket.numero, erreur)
            return None

    def creer(self, titre: str, motif: str, urgence: str) -> tuple[Ticket, Path | None]:
        ticket = Ticket(titre=titre, motif=motif, urgence=urgence)  # valide les champs
        self.repo.ajouter(ticket)
        self.tickets.append(ticket)
        return ticket, self._exporter(ticket)

    def changer_statut(self, ticket: Ticket, statut: str) -> None:
        ticket.definir_statut(statut)
        self.repo.sauver_statut(ticket)
        self._exporter(ticket)

    def ajouter_commentaire(self, ticket: Ticket, texte: str) -> None:
        commentaire = ticket.ajouter_commentaire(texte)
        self.repo.sauver_commentaire(ticket, commentaire)
        self._exporter(ticket)


class AppGestionTickets(ctk.CTk):
    def __init__(self, service: TicketService):
        super().__init__()
        self.service = service
        self.ticket_selectionne: Ticket | None = None

        self.title("HelpDesk Pro — Gestionnaire de Tickets")
        self.geometry("1120x680")
        self.minsize(950, 580)

        self.grid_columnconfigure(0, weight=1, minsize=300)
        self.grid_columnconfigure(1, weight=1, minsize=340)
        self.grid_columnconfigure(2, weight=2, minsize=400)
        self.grid_rowconfigure(0, weight=1)

        self.formulaire = FormulaireTicket(self, on_creer=self.creer_ticket)
        self.formulaire.grid(row=0, column=0, padx=(15, 8), pady=15, sticky="nsew")

        self.liste = ListeTickets(self, on_select=self.selectionner_ticket)
        self.liste.grid(row=0, column=1, padx=8, pady=15, sticky="nsew")

        self.details = DetailsTicket(
            self, on_statut=self.changer_statut, on_commentaire=self.ajouter_commentaire
        )
        self.details.grid(row=0, column=2, padx=(8, 15), pady=15, sticky="nsew")

        self.liste.afficher(self.service.tickets)

    # ------------------------------------------------------------------
    def creer_ticket(self) -> None:
        titre, motif, urgence = self.formulaire.lire()
        try:
            ticket, chemin = self.service.creer(titre, motif, urgence)
        except ValueError as erreur:
            messagebox.showwarning("Champ requis", str(erreur))
            return

        self.formulaire.reinitialiser()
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
        self.details.afficher(ticket)
        self.liste.afficher(self.service.tickets, ticket)

    def changer_statut(self, statut: str) -> None:
        if self.ticket_selectionne is None:
            return
        self.service.changer_statut(self.ticket_selectionne, statut)
        self.selectionner_ticket(self.ticket_selectionne)

    def ajouter_commentaire(self) -> None:
        if self.ticket_selectionne is None:
            return
        texte = self.details.lire_commentaire()
        if not texte:
            return
        self.service.ajouter_commentaire(self.ticket_selectionne, texte)
        self.details.vider_commentaire()
        self.details.afficher(self.ticket_selectionne)


def main() -> None:
    db = Database()
    service = TicketService(TicketRepository(db), MarkdownExporter())
    app = AppGestionTickets(service)
    try:
        app.mainloop()
    finally:
        db.close()


if __name__ == "__main__":
    main()