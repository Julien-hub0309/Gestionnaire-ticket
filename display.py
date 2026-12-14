"""Couche interface : widgets CustomTkinter réutilisables (aucune logique métier)."""

from __future__ import annotations

from typing import Callable

import customtkinter as ctk

from db import STATUTS, URGENCES, Ticket

COULEURS_URGENCE = {
    "normal": "#3B8ED0",
    "élevé": "#E67E22",
    "critique": "#E74C3C",
}
COULEUR_CARTE = "gray22"
COULEUR_CARTE_SELECTION = "gray32"


def _label_gras(master, texte: str) -> ctk.CTkLabel:
    return ctk.CTkLabel(master, text=texte, font=ctk.CTkFont(weight="bold"))


def _titre(master, texte: str) -> ctk.CTkLabel:
    return ctk.CTkLabel(master, text=texte, font=ctk.CTkFont(size=20, weight="bold"))


def _ecrire_textbox(textbox: ctk.CTkTextbox, texte: str) -> None:
    """Remplace le contenu d'une zone de texte en lecture seule."""
    textbox.configure(state="normal")
    textbox.delete("1.0", "end")
    textbox.insert("1.0", texte)
    textbox.configure(state="disabled")


# ----------------------------------------------------------------------
# Colonne 1 : formulaire de création
# ----------------------------------------------------------------------
class FormulaireTicket(ctk.CTkFrame):
    def __init__(self, master, on_creer: Callable[[], None]):
        super().__init__(master, corner_radius=12)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(7, weight=1)

        _titre(self, "Nouveau Ticket").grid(row=0, column=0, padx=20, pady=(20, 5), sticky="w")
        ctk.CTkLabel(
            self,
            text="Exporté automatiquement dans /Ticket",
            font=ctk.CTkFont(size=12),
            text_color="gray70",
        ).grid(row=1, column=0, padx=20, pady=(0, 20), sticky="w")

        _label_gras(self, "Titre :").grid(row=2, column=0, padx=20, pady=(5, 2), sticky="w")
        self.entry_titre = ctk.CTkEntry(self, placeholder_text="Ex: Panne serveur mail")
        self.entry_titre.grid(row=3, column=0, padx=20, pady=(0, 15), sticky="ew")
        self.entry_titre.bind("<Return>", lambda _e: on_creer())

        _label_gras(self, "Niveau d'urgence :").grid(row=4, column=0, padx=20, pady=(5, 2), sticky="w")
        self.choix_urgence = ctk.CTkSegmentedButton(self, values=list(URGENCES))
        self.choix_urgence.set(URGENCES[0])
        self.choix_urgence.grid(row=5, column=0, padx=20, pady=(0, 15), sticky="ew")

        _label_gras(self, "Motif / Description :").grid(row=6, column=0, padx=20, pady=(5, 2), sticky="w")
        self.textbox_motif = ctk.CTkTextbox(self, height=180)
        self.textbox_motif.grid(row=7, column=0, padx=20, pady=(0, 20), sticky="nsew")

        ctk.CTkButton(
            self,
            text="+ Créer & Exporter (.md)",
            height=42,
            font=ctk.CTkFont(size=14, weight="bold"),
            command=on_creer,
        ).grid(row=8, column=0, padx=20, pady=(0, 20), sticky="ew")

    def lire(self) -> tuple[str, str, str]:
        return (
            self.entry_titre.get().strip(),
            self.textbox_motif.get("1.0", "end").strip(),
            self.choix_urgence.get(),
        )

    def reinitialiser(self) -> None:
        self.entry_titre.delete(0, "end")
        self.textbox_motif.delete("1.0", "end")
        self.choix_urgence.set(URGENCES[0])


# ----------------------------------------------------------------------
# Colonne 2 : liste des tickets
# ----------------------------------------------------------------------
class CarteTicket(ctk.CTkFrame):
    """Une ligne cliquable de la liste."""

    def __init__(self, master, ticket: Ticket, selectionne: bool, on_select: Callable[[Ticket], None]):
        super().__init__(
            master,
            corner_radius=8,
            fg_color=COULEUR_CARTE_SELECTION if selectionne else COULEUR_CARTE,
        )
        self.grid_columnconfigure(1, weight=1)

        pastille = ctk.CTkFrame(
            self, width=6, height=45, corner_radius=3,
            fg_color=COULEURS_URGENCE.get(ticket.urgence, COULEURS_URGENCE["normal"]),
        )
        pastille.grid(row=0, column=0, rowspan=2, padx=(8, 10), pady=8, sticky="ns")

        icone = "✔" if ticket.statut == "fait" else "●"
        lbl_titre = ctk.CTkLabel(
            self,
            text=f"{icone} {ticket.numero} — {ticket.titre}",
            font=ctk.CTkFont(size=13, weight="bold"),
            anchor="w",
        )
        lbl_titre.grid(row=0, column=1, padx=(0, 8), pady=(6, 0), sticky="ew")

        lbl_sous = ctk.CTkLabel(
            self,
            text=f"Urgence : {ticket.urgence.upper()}  |  {ticket.date_creation.strftime('%d/%m %H:%M')}",
            font=ctk.CTkFont(size=11),
            text_color="gray65",
            anchor="w",
        )
        lbl_sous.grid(row=1, column=1, padx=(0, 8), pady=(0, 6), sticky="ew")

        for widget in (self, pastille, lbl_titre, lbl_sous):
            widget.bind("<Button-1>", lambda _e, t=ticket: on_select(t))


class ListeTickets(ctk.CTkFrame):
    def __init__(self, master, on_select: Callable[[Ticket], None]):
        super().__init__(master, corner_radius=12)
        self._on_select = on_select
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        _titre(self, "Tickets enregistrés").grid(row=0, column=0, padx=20, pady=(20, 5), sticky="w")

        self.label_compteur = ctk.CTkLabel(
            self, text="0 ticket", font=ctk.CTkFont(size=12), text_color="gray70"
        )
        self.label_compteur.grid(row=1, column=0, padx=20, pady=(0, 10), sticky="w")

        self.zone_scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.zone_scroll.grid(row=2, column=0, padx=10, pady=(0, 15), sticky="nsew")
        self.zone_scroll.grid_columnconfigure(0, weight=1)

    def afficher(self, tickets: list[Ticket], selection: Ticket | None = None) -> None:
        for widget in self.zone_scroll.winfo_children():
            widget.destroy()

        nb_en_cours = sum(1 for t in tickets if t.statut == "en cours")
        self.label_compteur.configure(
            text=f"{len(tickets)} ticket(s) au total • {nb_en_cours} en cours"
        )

        if not tickets:
            ctk.CTkLabel(
                self.zone_scroll, text="Aucun ticket pour le moment.", text_color="gray65"
            ).grid(row=0, column=0, padx=10, pady=20)
            return

        # Les plus récents en premier
        for idx, ticket in enumerate(reversed(tickets)):
            est_selectionne = selection is not None and ticket.id_ticket == selection.id_ticket
            CarteTicket(self.zone_scroll, ticket, est_selectionne, self._on_select).grid(
                row=idx, column=0, padx=4, pady=5, sticky="ew"
            )


# ----------------------------------------------------------------------
# Colonne 3 : détails du ticket sélectionné
# ----------------------------------------------------------------------
class DetailsTicket(ctk.CTkFrame):
    def __init__(
        self,
        master,
        on_statut: Callable[[str], None],
        on_commentaire: Callable[[], None],
    ):
        super().__init__(master, corner_radius=12)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(6, weight=1)

        self.label_titre = ctk.CTkLabel(
            self, text="Sélectionnez un ticket",
            font=ctk.CTkFont(size=20, weight="bold"), anchor="w",
        )
        self.label_titre.grid(row=0, column=0, padx=20, pady=(20, 5), sticky="ew")

        self.label_meta = ctk.CTkLabel(
            self, text="Cliquez sur un ticket dans la liste pour afficher ses détails.",
            font=ctk.CTkFont(size=12), text_color="gray70", anchor="w",
        )
        self.label_meta.grid(row=1, column=0, padx=20, pady=(0, 15), sticky="ew")

        # Statut
        barre_statut = ctk.CTkFrame(self, fg_color="gray20", corner_radius=8)
        barre_statut.grid(row=2, column=0, padx=20, pady=(0, 15), sticky="ew")
        barre_statut.grid_columnconfigure(1, weight=1)
        _label_gras(barre_statut, "Statut :").grid(row=0, column=0, padx=15, pady=10)
        self.choix_statut = ctk.CTkSegmentedButton(
            barre_statut, values=list(STATUTS), command=on_statut
        )
        self.choix_statut.grid(row=0, column=1, padx=15, pady=10, sticky="e")

        # Motif (lecture seule) — une ligne pour le label, une pour la zone
        _label_gras(self, "Motif :").grid(row=3, column=0, padx=20, pady=(0, 4), sticky="w")
        self.zone_motif = ctk.CTkTextbox(self, height=100, state="disabled")
        self.zone_motif.grid(row=4, column=0, padx=20, pady=(0, 15), sticky="ew")

        # Commentaires
        _label_gras(self, "Historique & Commentaires :").grid(
            row=5, column=0, padx=20, pady=(0, 4), sticky="w"
        )
        self.zone_commentaires = ctk.CTkTextbox(self, state="disabled")
        self.zone_commentaires.grid(row=6, column=0, padx=20, pady=(0, 15), sticky="nsew")

        # Ajout de commentaire
        ligne_ajout = ctk.CTkFrame(self, fg_color="transparent")
        ligne_ajout.grid(row=7, column=0, padx=20, pady=(0, 20), sticky="ew")
        ligne_ajout.grid_columnconfigure(0, weight=1)

        self.entry_commentaire = ctk.CTkEntry(
            ligne_ajout, placeholder_text="Ajouter une note ou un suivi..."
        )
        self.entry_commentaire.grid(row=0, column=0, padx=(0, 10), sticky="ew")
        self.entry_commentaire.bind("<Return>", lambda _e: on_commentaire())

        self.btn_envoyer = ctk.CTkButton(
            ligne_ajout, text="Envoyer", width=100, command=on_commentaire
        )
        self.btn_envoyer.grid(row=0, column=1)

        self._activer(False)

    def _activer(self, actif: bool) -> None:
        etat = "normal" if actif else "disabled"
        self.choix_statut.configure(state=etat)
        self.entry_commentaire.configure(state=etat)
        self.btn_envoyer.configure(state=etat)

    def afficher(self, ticket: Ticket) -> None:
        self._activer(True)
        self.label_titre.configure(text=f"Ticket {ticket.numero} — {ticket.titre}")
        self.label_meta.configure(
            text=f"Créé le {ticket.date_creation.strftime('%d/%m/%Y à %H:%M')}"
                 f"  •  Urgence : {ticket.urgence.upper()}"
        )
        self.choix_statut.set(ticket.statut)
        _ecrire_textbox(self.zone_motif, ticket.motif or "Aucun motif renseigné.")
        _ecrire_textbox(
            self.zone_commentaires,
            "\n\n".join(str(c) for c in ticket.commentaires)
            or "Aucun commentaire pour le moment.",
        )
        self.zone_commentaires.see("end")

    def lire_commentaire(self) -> str:
        return self.entry_commentaire.get().strip()

    def vider_commentaire(self) -> None:
        self.entry_commentaire.delete(0, "end")