"""Couche données : modèles, persistance SQLite et export Markdown."""

from __future__ import annotations

import re
import sqlite3
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DOSSIER_TICKETS = BASE_DIR / "Ticket"
FICHIER_DB = BASE_DIR / "tickets.db"

URGENCES = ("normal", "élevé", "critique")
STATUTS = ("en cours", "fait")
FORMAT_DATE_DB = "%Y-%m-%d %H:%M:%S"


# ----------------------------------------------------------------------
# Modèles
# ----------------------------------------------------------------------
@dataclass
class Commentaire:
    texte: str
    date: datetime = field(default_factory=datetime.now)

    def __str__(self) -> str:
        return f"[{self.date.strftime('%d/%m/%Y %H:%M')}] {self.texte}"


@dataclass
class Ticket:
    titre: str
    motif: str = ""
    urgence: str = "normal"
    statut: str = "en cours"
    id_ticket: int | None = None
    date_creation: datetime = field(default_factory=datetime.now)
    commentaires: list[Commentaire] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.titre = self.titre.strip()
        if not self.titre:
            raise ValueError("Veuillez renseigner un titre pour le ticket.")
        if self.urgence not in URGENCES:
            raise ValueError(f"Urgence invalide : {self.urgence!r}.")
        if self.statut not in STATUTS:
            raise ValueError(f"Statut invalide : {self.statut!r}.")

    @property
    def numero(self) -> str:
        """Identifiant lisible (ex: #007)."""
        return f"#{self.id_ticket:03d}" if self.id_ticket is not None else "#---"

    def definir_statut(self, statut: str) -> None:
        if statut not in STATUTS:
            raise ValueError(f"Statut invalide : {statut!r}.")
        self.statut = statut

    def ajouter_commentaire(self, texte: str) -> Commentaire:
        texte = texte.strip()
        if not texte:
            raise ValueError("Le commentaire est vide.")
        commentaire = Commentaire(texte)
        self.commentaires.append(commentaire)
        return commentaire


# ----------------------------------------------------------------------
# Base de données
# ----------------------------------------------------------------------
class Database:
    """Ouvre la connexion SQLite et crée le schéma si nécessaire."""

    def __init__(self, chemin: str | Path = FICHIER_DB):
        self.conn = sqlite3.connect(chemin)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self._creer_schema()

    def _creer_schema(self) -> None:
        urgences = ", ".join(f"'{u}'" for u in URGENCES)
        statuts = ", ".join(f"'{s}'" for s in STATUTS)
        with self.conn:
            self.conn.executescript(
                f"""
                CREATE TABLE IF NOT EXISTS tickets (
                    id            INTEGER PRIMARY KEY AUTOINCREMENT,
                    titre         TEXT NOT NULL,
                    motif         TEXT NOT NULL DEFAULT '',
                    urgence       TEXT NOT NULL CHECK (urgence IN ({urgences})),
                    statut        TEXT NOT NULL CHECK (statut IN ({statuts})),
                    date_creation TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS commentaires (
                    id        INTEGER PRIMARY KEY AUTOINCREMENT,
                    ticket_id INTEGER NOT NULL
                              REFERENCES tickets(id) ON DELETE CASCADE,
                    texte     TEXT NOT NULL,
                    date      TEXT NOT NULL
                );
                """
            )

    def close(self) -> None:
        self.conn.close()


class TicketRepository:
    """Accès CRUD aux tickets et à leurs commentaires."""

    def __init__(self, db: Database):
        self.conn = db.conn

    def ajouter(self, ticket: Ticket) -> Ticket:
        with self.conn:
            curseur = self.conn.execute(
                "INSERT INTO tickets (titre, motif, urgence, statut, date_creation) "
                "VALUES (?, ?, ?, ?, ?)",
                (
                    ticket.titre,
                    ticket.motif,
                    ticket.urgence,
                    ticket.statut,
                    ticket.date_creation.strftime(FORMAT_DATE_DB),
                ),
            )
        ticket.id_ticket = curseur.lastrowid
        return ticket

    def lister(self) -> list[Ticket]:
        commentaires: dict[int, list[Commentaire]] = {}
        for ligne in self.conn.execute("SELECT * FROM commentaires ORDER BY id"):
            commentaires.setdefault(ligne["ticket_id"], []).append(
                Commentaire(ligne["texte"], datetime.strptime(ligne["date"], FORMAT_DATE_DB))
            )

        tickets = []
        for ligne in self.conn.execute("SELECT * FROM tickets ORDER BY id"):
            tickets.append(
                Ticket(
                    titre=ligne["titre"],
                    motif=ligne["motif"],
                    urgence=ligne["urgence"],
                    statut=ligne["statut"],
                    id_ticket=ligne["id"],
                    date_creation=datetime.strptime(ligne["date_creation"], FORMAT_DATE_DB),
                    commentaires=commentaires.get(ligne["id"], []),
                )
            )
        return tickets

    def sauver_statut(self, ticket: Ticket) -> None:
        with self.conn:
            self.conn.execute(
                "UPDATE tickets SET statut = ? WHERE id = ?", (ticket.statut, ticket.id_ticket)
            )

    def sauver_commentaire(self, ticket: Ticket, commentaire: Commentaire) -> None:
        with self.conn:
            self.conn.execute(
                "INSERT INTO commentaires (ticket_id, texte, date) VALUES (?, ?, ?)",
                (ticket.id_ticket, commentaire.texte, commentaire.date.strftime(FORMAT_DATE_DB)),
            )


# ----------------------------------------------------------------------
# Export Markdown
# ----------------------------------------------------------------------
class MarkdownExporter:
    """Écrit un fichier .md par ticket dans le dossier cible."""

    def __init__(self, dossier: str | Path = DOSSIER_TICKETS):
        self.dossier = Path(dossier)

    @staticmethod
    def _slug(titre: str) -> str:
        # "Panne réseau" -> "panne_reseau" (les accents sont conservés sous forme ASCII)
        ascii_titre = (
            unicodedata.normalize("NFKD", titre).encode("ascii", "ignore").decode("ascii")
        )
        slug = re.sub(r"[^a-z0-9_-]+", "_", ascii_titre.lower()).strip("_")
        return slug or "sans_titre"

    def chemin(self, ticket: Ticket) -> Path:
        return self.dossier / f"Ticket_{ticket.id_ticket:03d}_{self._slug(ticket.titre)}.md"

    def exporter(self, ticket: Ticket) -> Path:
        self.dossier.mkdir(parents=True, exist_ok=True)
        lignes = [
            f"# Ticket {ticket.numero} — {ticket.titre}",
            "",
            "| Propriété | Détail |",
            "| :--- | :--- |",
            f"| **ID** | `{ticket.numero}` |",
            f"| **Statut** | {ticket.statut.capitalize()} |",
            f"| **Urgence** | {ticket.urgence.capitalize()} |",
            f"| **Date de création** | {ticket.date_creation.strftime('%Y-%m-%d %H:%M')} |",
            "",
            "## Motif",
            "",
            ticket.motif or "_Aucun motif renseigné._",
            "",
            "## Commentaires",
            "",
        ]
        if ticket.commentaires:
            lignes.extend(f"- {c}" for c in ticket.commentaires)
        else:
            lignes.append("_Aucun commentaire pour le moment._")

        chemin = self.chemin(ticket)
        chemin.write_text("\n".join(lignes) + "\n", encoding="utf-8")
        return chemin