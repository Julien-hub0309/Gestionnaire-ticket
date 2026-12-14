"""Couche interface : widgets CustomTkinter réutilisables (aucune logique métier)."""

from __future__ import annotations

from typing import Callable

import customtkinter as ctk

from db import LIBELLES_ROLE, ROLES, STATUTS, URGENCES, Ticket, Utilisateur

COULEURS_URGENCE = {
    "normal": "#3B8ED0",
    "élevé": "#E67E22",
    "critique": "#E74C3C",
}
COULEUR_CARTE = "gray22"
COULEUR_CARTE_SELECTION = "gray32"
COULEUR_ERREUR = "#E74C3C"
COULEUR_SUCCES = "#2ECC71"
COULEUR_INFO = "#E67E22"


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


def _bascule_visibilite(champs: list[ctk.CTkEntry], visible: bool) -> None:
    for champ in champs:
        champ.configure(show="" if visible else "•")


# ======================================================================
# Authentification
# ======================================================================
class EcranConnexion(ctk.CTkFrame):
    """Page de connexion + création de compte (deux onglets)."""

    def __init__(
        self,
        master,
        on_connexion: Callable[[str, str], None],
        on_inscription: Callable[[str, str, str], None],
        premier_compte: bool = False,
    ):
        super().__init__(master, fg_color="transparent")
        self._on_connexion = on_connexion
        self._on_inscription = on_inscription
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        carte = ctk.CTkFrame(self, corner_radius=16)
        carte.grid(row=0, column=0)

        ctk.CTkLabel(
            carte, text="HelpDesk Pro", font=ctk.CTkFont(size=28, weight="bold")
        ).grid(row=0, column=0, padx=40, pady=(30, 0))
        ctk.CTkLabel(
            carte, text="Gestionnaire de tickets", font=ctk.CTkFont(size=13), text_color="gray70"
        ).grid(row=1, column=0, padx=40, pady=(0, 10))

        self.onglets = ctk.CTkTabview(carte, width=380, height=400)
        self.onglets.grid(row=2, column=0, padx=30, pady=(0, 30))
        self._construire_connexion(self.onglets.add("Connexion"))
        self._construire_inscription(self.onglets.add("Créer un compte"), premier_compte)

        self.entry_conn_nom.focus()

    # --- Onglet connexion ---------------------------------------------
    def _construire_connexion(self, tab) -> None:
        tab.grid_columnconfigure(0, weight=1)

        _label_gras(tab, "Nom d'utilisateur :").grid(row=0, column=0, padx=10, pady=(15, 2), sticky="w")
        self.entry_conn_nom = ctk.CTkEntry(tab, placeholder_text="Votre identifiant")
        self.entry_conn_nom.grid(row=1, column=0, padx=10, pady=(0, 12), sticky="ew")

        _label_gras(tab, "Mot de passe :").grid(row=2, column=0, padx=10, pady=(0, 2), sticky="w")
        self.entry_conn_mdp = ctk.CTkEntry(tab, placeholder_text="••••••••", show="•")
        self.entry_conn_mdp.grid(row=3, column=0, padx=10, pady=(0, 8), sticky="ew")

        chk = ctk.CTkCheckBox(
            tab, text="Afficher le mot de passe",
            command=lambda: _bascule_visibilite([self.entry_conn_mdp], bool(chk.get())),
        )
        chk.grid(row=4, column=0, padx=10, pady=(0, 10), sticky="w")

        self.lbl_conn = ctk.CTkLabel(
            tab, text="", wraplength=320, justify="left", font=ctk.CTkFont(size=12, weight="bold")
        )
        self.lbl_conn.grid(row=5, column=0, padx=10, pady=(0, 8), sticky="w")

        ctk.CTkButton(
            tab, text="Se connecter", height=40, font=ctk.CTkFont(size=14, weight="bold"),
            command=self._soumettre_connexion,
        ).grid(row=6, column=0, padx=10, pady=(0, 10), sticky="ew")

        for champ in (self.entry_conn_nom, self.entry_conn_mdp):
            champ.bind("<Return>", lambda _e: self._soumettre_connexion())

    def _soumettre_connexion(self) -> None:
        self._on_connexion(self.entry_conn_nom.get().strip(), self.entry_conn_mdp.get())

    # --- Onglet inscription -------------------------------------------
    def _construire_inscription(self, tab, premier_compte: bool) -> None:
        tab.grid_columnconfigure(0, weight=1)

        if premier_compte:
            ctk.CTkLabel(
                tab,
                text="Aucun compte n'existe encore : le premier compte créé sera administrateur.",
                wraplength=320, justify="left", text_color=COULEUR_INFO,
                font=ctk.CTkFont(size=12, weight="bold"),
            ).grid(row=0, column=0, padx=10, pady=(8, 4), sticky="w")

        _label_gras(tab, "Nom d'utilisateur :").grid(row=1, column=0, padx=10, pady=(6, 2), sticky="w")
        self.entry_ins_nom = ctk.CTkEntry(tab, placeholder_text="3 à 32 caractères")
        self.entry_ins_nom.grid(row=2, column=0, padx=10, pady=(0, 8), sticky="ew")

        _label_gras(tab, "Mot de passe :").grid(row=3, column=0, padx=10, pady=(0, 2), sticky="w")
        self.entry_ins_mdp = ctk.CTkEntry(tab, placeholder_text="8 caractères minimum", show="•")
        self.entry_ins_mdp.grid(row=4, column=0, padx=10, pady=(0, 8), sticky="ew")

        _label_gras(tab, "Confirmer le mot de passe :").grid(row=5, column=0, padx=10, pady=(0, 2), sticky="w")
        self.entry_ins_conf = ctk.CTkEntry(tab, placeholder_text="••••••••", show="•")
        self.entry_ins_conf.grid(row=6, column=0, padx=10, pady=(0, 6), sticky="ew")

        chk = ctk.CTkCheckBox(
            tab, text="Afficher les mots de passe",
            command=lambda: _bascule_visibilite(
                [self.entry_ins_mdp, self.entry_ins_conf], bool(chk.get())
            ),
        )
        chk.grid(row=7, column=0, padx=10, pady=(0, 6), sticky="w")

        self.lbl_ins = ctk.CTkLabel(
            tab, text="", wraplength=320, justify="left", font=ctk.CTkFont(size=12, weight="bold")
        )
        self.lbl_ins.grid(row=8, column=0, padx=10, pady=(0, 6), sticky="w")

        ctk.CTkButton(
            tab, text="Créer mon compte", height=40, font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="#1F7A4C", hover_color="#165C38", command=self._soumettre_inscription,
        ).grid(row=9, column=0, padx=10, pady=(0, 10), sticky="ew")

        for champ in (self.entry_ins_nom, self.entry_ins_mdp, self.entry_ins_conf):
            champ.bind("<Return>", lambda _e: self._soumettre_inscription())

    def _soumettre_inscription(self) -> None:
        self._on_inscription(
            self.entry_ins_nom.get().strip(), self.entry_ins_mdp.get(), self.entry_ins_conf.get()
        )

    # --- API utilisée par l'application -------------------------------
    def afficher_erreur_connexion(self, message: str) -> None:
        self.lbl_conn.configure(text=message, text_color=COULEUR_ERREUR)

    def afficher_erreur_inscription(self, message: str) -> None:
        self.lbl_ins.configure(text=message, text_color=COULEUR_ERREUR)

    def effacer_mots_de_passe(self) -> None:
        for champ in (self.entry_conn_mdp, self.entry_ins_mdp, self.entry_ins_conf):
            champ.delete(0, "end")

    def aller_a_connexion(self, nom: str, message: str) -> None:
        """Après une création de compte réussie : bascule sur l'onglet de connexion."""
        self.effacer_mots_de_passe()
        for champ in (self.entry_ins_nom,):
            champ.delete(0, "end")
        self.lbl_ins.configure(text="")
        self.onglets.set("Connexion")
        self.entry_conn_nom.delete(0, "end")
        self.entry_conn_nom.insert(0, nom)
        self.lbl_conn.configure(text=message, text_color=COULEUR_SUCCES)
        self.entry_conn_mdp.focus()


# ======================================================================
# Vue principale (tickets)
# ======================================================================
class BarreUtilisateur(ctk.CTkFrame):
    def __init__(
        self,
        master,
        utilisateur: Utilisateur,
        on_admin: Callable[[], None],
        on_deconnexion: Callable[[], None],
    ):
        super().__init__(master, corner_radius=12)
        self.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            self,
            text=f"👤  {utilisateur.nom}  •  {utilisateur.libelle_role}",
            font=ctk.CTkFont(size=14, weight="bold"),
        ).grid(row=0, column=0, padx=18, pady=10, sticky="w")

        colonne = 1
        if utilisateur.est_admin:
            ctk.CTkButton(
                self, text="Gestion des utilisateurs", width=190,
                fg_color="#2B5B84", hover_color="#1E4261", command=on_admin,
            ).grid(row=0, column=colonne, padx=(0, 10), pady=10)
            colonne += 1

        ctk.CTkButton(
            self, text="Déconnexion", width=130,
            fg_color="#8E2424", hover_color="#691818", command=on_deconnexion,
        ).grid(row=0, column=colonne, padx=(0, 14), pady=10)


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


class CarteTicket(ctk.CTkFrame):
    """Une ligne cliquable de la liste."""

    def __init__(
        self,
        master,
        ticket: Ticket,
        selectionne: bool,
        on_select: Callable[[Ticket], None],
        afficher_auteur: bool = False,
    ):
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

        sous_titre = (
            f"Urgence : {ticket.urgence.upper()}  |  {ticket.date_creation.strftime('%d/%m %H:%M')}"
        )
        if afficher_auteur:
            sous_titre += f"  |  {ticket.auteur or 'compte supprimé'}"
        lbl_sous = ctk.CTkLabel(
            self, text=sous_titre, font=ctk.CTkFont(size=11), text_color="gray65", anchor="w"
        )
        lbl_sous.grid(row=1, column=1, padx=(0, 8), pady=(0, 6), sticky="ew")

        for widget in (self, pastille, lbl_titre, lbl_sous):
            widget.bind("<Button-1>", lambda _e, t=ticket: on_select(t))


class ListeTickets(ctk.CTkFrame):
    def __init__(
        self, master, on_select: Callable[[Ticket], None], afficher_auteur: bool = False
    ):
        super().__init__(master, corner_radius=12)
        self._on_select = on_select
        self._afficher_auteur = afficher_auteur
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        _titre(self, "Tickets enregistrés" if afficher_auteur else "Mes tickets").grid(
            row=0, column=0, padx=20, pady=(20, 5), sticky="w"
        )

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
            CarteTicket(
                self.zone_scroll, ticket, est_selectionne, self._on_select, self._afficher_auteur
            ).grid(row=idx, column=0, padx=4, pady=5, sticky="ew")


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

        barre_statut = ctk.CTkFrame(self, fg_color="gray20", corner_radius=8)
        barre_statut.grid(row=2, column=0, padx=20, pady=(0, 15), sticky="ew")
        barre_statut.grid_columnconfigure(1, weight=1)
        _label_gras(barre_statut, "Statut :").grid(row=0, column=0, padx=15, pady=10)
        self.choix_statut = ctk.CTkSegmentedButton(
            barre_statut, values=list(STATUTS), command=on_statut
        )
        self.choix_statut.grid(row=0, column=1, padx=15, pady=10, sticky="e")

        _label_gras(self, "Motif :").grid(row=3, column=0, padx=20, pady=(0, 4), sticky="w")
        self.zone_motif = ctk.CTkTextbox(self, height=100, state="disabled")
        self.zone_motif.grid(row=4, column=0, padx=20, pady=(0, 15), sticky="ew")

        _label_gras(self, "Historique & Commentaires :").grid(
            row=5, column=0, padx=20, pady=(0, 4), sticky="w"
        )
        self.zone_commentaires = ctk.CTkTextbox(self, state="disabled")
        self.zone_commentaires.grid(row=6, column=0, padx=20, pady=(0, 15), sticky="nsew")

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
                 f"  •  Auteur : {ticket.auteur or 'compte supprimé'}"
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


class VueTickets(ctk.CTkFrame):
    """Écran principal après connexion : barre utilisateur + 3 colonnes."""

    def __init__(
        self,
        master,
        utilisateur: Utilisateur,
        on_creer: Callable[[], None],
        on_select: Callable[[Ticket], None],
        on_statut: Callable[[str], None],
        on_commentaire: Callable[[], None],
        on_admin: Callable[[], None],
        on_deconnexion: Callable[[], None],
    ):
        super().__init__(master, fg_color="transparent")
        self.grid_columnconfigure(0, weight=1, minsize=300)
        self.grid_columnconfigure(1, weight=1, minsize=340)
        self.grid_columnconfigure(2, weight=2, minsize=400)
        self.grid_rowconfigure(1, weight=1)

        self.barre = BarreUtilisateur(self, utilisateur, on_admin, on_deconnexion)
        self.barre.grid(row=0, column=0, columnspan=3, padx=15, pady=(15, 0), sticky="ew")

        self.formulaire = FormulaireTicket(self, on_creer)
        self.formulaire.grid(row=1, column=0, padx=(15, 8), pady=15, sticky="nsew")

        self.liste = ListeTickets(self, on_select, afficher_auteur=utilisateur.est_admin)
        self.liste.grid(row=1, column=1, padx=8, pady=15, sticky="nsew")

        self.details = DetailsTicket(self, on_statut, on_commentaire)
        self.details.grid(row=1, column=2, padx=(8, 15), pady=15, sticky="nsew")


# ======================================================================
# Administration des utilisateurs
# ======================================================================
class DialogueMotDePasse(ctk.CTkToplevel):
    """Saisie masquée d'un nouveau mot de passe (avec confirmation)."""

    def __init__(self, master, nom: str):
        super().__init__(master)
        self.title("Réinitialiser le mot de passe")
        self.geometry("360x300")
        self.resizable(False, False)
        self.resultat: str | None = None
        self.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            self, text=f"Nouveau mot de passe pour « {nom} »", font=ctk.CTkFont(weight="bold")
        ).grid(row=0, column=0, padx=20, pady=(20, 10), sticky="w")

        self.entry_mdp = ctk.CTkEntry(self, placeholder_text="8 caractères minimum", show="•")
        self.entry_mdp.grid(row=1, column=0, padx=20, pady=(0, 8), sticky="ew")
        self.entry_conf = ctk.CTkEntry(self, placeholder_text="Confirmation", show="•")
        self.entry_conf.grid(row=2, column=0, padx=20, pady=(0, 8), sticky="ew")
        self.entry_conf.bind("<Return>", lambda _e: self._valider())

        self.lbl_erreur = ctk.CTkLabel(
            self, text="", text_color=COULEUR_ERREUR, wraplength=310, justify="left"
        )
        self.lbl_erreur.grid(row=3, column=0, padx=20, pady=(0, 8), sticky="w")

        ctk.CTkButton(self, text="Valider", command=self._valider).grid(
            row=4, column=0, padx=20, pady=(0, 8), sticky="ew"
        )
        ctk.CTkButton(
            self, text="Annuler", fg_color="gray30", hover_color="gray25", command=self.destroy
        ).grid(row=5, column=0, padx=20, pady=(0, 20), sticky="ew")

        self.transient(master)
        self.after(150, self._prendre_le_focus)

    def _prendre_le_focus(self) -> None:
        try:
            self.grab_set()
            self.entry_mdp.focus()
        except Exception:  # fenêtre déjà fermée
            pass

    def _valider(self) -> None:
        if self.entry_mdp.get() != self.entry_conf.get():
            self.lbl_erreur.configure(text="Les deux mots de passe ne correspondent pas.")
            return
        self.resultat = self.entry_mdp.get()
        self.destroy()

    def demander(self) -> str | None:
        self.wait_window()
        return self.resultat


class FenetreAdmin(ctk.CTkToplevel):
    """Liste des comptes + création + actions d'administration."""

    def __init__(
        self,
        master,
        utilisateur_courant: Utilisateur,
        on_creer: Callable[[str, str, str], None],
        on_role: Callable[[int, str], None],
        on_actif: Callable[[int, bool], None],
        on_mdp: Callable[[int, str], None],
        on_supprimer: Callable[[int, str], None],
    ):
        super().__init__(master)
        self.title("Gestion des utilisateurs")
        self.geometry("860x600")
        self.minsize(780, 480)
        self._courant = utilisateur_courant
        self._on_creer = on_creer
        self._on_role = on_role
        self._on_actif = on_actif
        self._on_mdp = on_mdp
        self._on_supprimer = on_supprimer

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        _titre(self, "Gestion des utilisateurs").grid(row=0, column=0, padx=20, pady=(18, 8), sticky="w")

        # --- Formulaire de création ---
        formulaire = ctk.CTkFrame(self, corner_radius=10, fg_color="gray20")
        formulaire.grid(row=1, column=0, padx=20, pady=(0, 12), sticky="ew")
        formulaire.grid_columnconfigure((0, 1), weight=1)

        _label_gras(formulaire, "Créer un compte").grid(
            row=0, column=0, columnspan=4, padx=15, pady=(10, 4), sticky="w"
        )
        self.entry_nom = ctk.CTkEntry(formulaire, placeholder_text="Nom d'utilisateur")
        self.entry_nom.grid(row=1, column=0, padx=(15, 8), pady=(0, 12), sticky="ew")
        self.entry_mdp = ctk.CTkEntry(formulaire, placeholder_text="Mot de passe", show="•")
        self.entry_mdp.grid(row=1, column=1, padx=(0, 8), pady=(0, 12), sticky="ew")
        self.menu_role = ctk.CTkOptionMenu(formulaire, values=list(ROLES), width=130)
        self.menu_role.set(ROLES[1])
        self.menu_role.grid(row=1, column=2, padx=(0, 8), pady=(0, 12))
        ctk.CTkButton(
            formulaire, text="Créer", width=90, fg_color="#1F7A4C", hover_color="#165C38",
            command=self._creer,
        ).grid(row=1, column=3, padx=(0, 15), pady=(0, 12))

        # --- Liste ---
        self.zone_liste = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.zone_liste.grid(row=2, column=0, padx=14, pady=(0, 14), sticky="nsew")
        self.zone_liste.grid_columnconfigure(0, weight=1)

        self.after(100, self.lift)

    def _creer(self) -> None:
        self._on_creer(self.entry_nom.get().strip(), self.entry_mdp.get(), self.menu_role.get())

    def reinitialiser_creation(self) -> None:
        self.entry_nom.delete(0, "end")
        self.entry_mdp.delete(0, "end")
        self.menu_role.set(ROLES[1])

    def rafraichir(self, utilisateurs: list[Utilisateur]) -> None:
        for widget in self.zone_liste.winfo_children():
            widget.destroy()

        for idx, u in enumerate(utilisateurs):
            moi = u.id_utilisateur == self._courant.id_utilisateur
            ligne = ctk.CTkFrame(self.zone_liste, corner_radius=8, fg_color=COULEUR_CARTE)
            ligne.grid(row=idx, column=0, padx=4, pady=4, sticky="ew")
            ligne.grid_columnconfigure(0, weight=1)

            suffixe = "  (vous)" if moi else ""
            ctk.CTkLabel(
                ligne, text=f"{u.nom}{suffixe}", font=ctk.CTkFont(size=13, weight="bold"), anchor="w"
            ).grid(row=0, column=0, padx=(14, 8), pady=(8, 0), sticky="ew")
            ctk.CTkLabel(
                ligne,
                text=f"Créé le {u.date_creation.strftime('%d/%m/%Y')} • {LIBELLES_ROLE[u.role]}",
                font=ctk.CTkFont(size=11), text_color="gray65", anchor="w",
            ).grid(row=1, column=0, padx=(14, 8), pady=(0, 8), sticky="ew")

            etat = "disabled" if moi else "normal"
            uid = u.id_utilisateur

            menu = ctk.CTkOptionMenu(
                ligne, values=list(ROLES), width=120, state=etat,
                command=lambda valeur, i=uid: self._on_role(i, valeur),
            )
            menu.set(u.role)
            menu.grid(row=0, column=1, rowspan=2, padx=6, pady=8)

            interrupteur = ctk.CTkSwitch(ligne, text="Actif", width=70, state=etat)
            interrupteur.configure(
                command=lambda i=uid, s=interrupteur: self._on_actif(i, bool(s.get()))
            )
            if u.actif:
                interrupteur.select()
            interrupteur.grid(row=0, column=2, rowspan=2, padx=6, pady=8)

            ctk.CTkButton(
                ligne, text="Mot de passe", width=110,
                command=lambda i=uid, n=u.nom: self._on_mdp(i, n),
            ).grid(row=0, column=3, rowspan=2, padx=6, pady=8)

            ctk.CTkButton(
                ligne, text="Supprimer", width=90, state=etat,
                fg_color="#8E2424", hover_color="#691818",
                command=lambda i=uid, n=u.nom: self._on_supprimer(i, n),
            ).grid(row=0, column=4, rowspan=2, padx=(6, 12), pady=8)