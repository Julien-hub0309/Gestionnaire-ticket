"""Couche données : modèles, sécurité des mots de passe, SQLite et export Markdown."""

from __future__ import annotations

import hashlib
import re
import secrets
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
ROLE_ADMIN = "admin"
ROLE_UTILISATEUR = "utilisateur"
ROLES = (ROLE_ADMIN, ROLE_UTILISATEUR)
LIBELLES_ROLE = {ROLE_ADMIN: "Administrateur", ROLE_UTILISATEUR: "Utilisateur"}
FORMAT_DATE_DB = "%Y-%m-%d %H:%M:%S"


# ----------------------------------------------------------------------
# Modèles
# ----------------------------------------------------------------------
@dataclass
class Utilisateur:
    nom: str
    role: str = ROLE_UTILISATEUR
    actif: bool = True
    id_utilisateur: int | None = None
    date_creation: datetime = field(default_factory=datetime.now)

    def __post_init__(self) -> None:
        if self.role not in ROLES:
            raise ValueError(f"Rôle invalide : {self.role!r}.")

    @property
    def est_admin(self) -> bool:
        return self.role == ROLE_ADMIN

    @property
    def libelle_role(self) -> str:
        return LIBELLES_ROLE[self.role]


@dataclass
class Commentaire:
    texte: str
    date: datetime = field(default_factory=datetime.now)
    auteur: str | None = None

    def __str__(self) -> str:
        horodatage = self.date.strftime("%d/%m/%Y %H:%M")
        if self.auteur:
            return f"[{horodatage}] {self.auteur} : {self.texte}"
        return f"[{horodatage}] {self.texte}"


@dataclass
class Ticket:
    titre: str
    motif: str = ""
    urgence: str = "normal"
    statut: str = "en cours"
    id_ticket: int | None = None
    date_creation: datetime = field(default_factory=datetime.now)
    commentaires: list[Commentaire] = field(default_factory=list)
    auteur_id: int | None = None
    auteur: str | None = None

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

    def ajouter_commentaire(self, texte: str, auteur: str | None = None) -> Commentaire:
        texte = texte.strip()
        if not texte:
            raise ValueError("Le commentaire est vide.")
        commentaire = Commentaire(texte, auteur=auteur)
        self.commentaires.append(commentaire)
        return commentaire


# ----------------------------------------------------------------------
# Sécurité : validation et hachage des mots de passe
# ----------------------------------------------------------------------
_REGEX_NOM = re.compile(r"[A-Za-z0-9_.-]{3,32}")


def valider_nom_utilisateur(nom: str) -> str:
    nom = (nom or "").strip()
    if not _REGEX_NOM.fullmatch(nom):
        raise ValueError(
            "Le nom d'utilisateur doit contenir de 3 à 32 caractères "
            "(lettres, chiffres, point, tiret, underscore)."
        )
    return nom


def valider_mot_de_passe(mot_de_passe: str, nom: str = "") -> None:
    if len(mot_de_passe) < 8:
        raise ValueError("Le mot de passe doit contenir au moins 8 caractères.")
    if len(mot_de_passe) > 128:
        raise ValueError("Le mot de passe est trop long (128 caractères maximum).")
    if nom and mot_de_passe.lower() == nom.lower():
        raise ValueError("Le mot de passe ne doit pas être identique au nom d'utilisateur.")


class PasswordHasher:
    """PBKDF2-HMAC-SHA256 salé. Format stocké : algo$itérations$sel$hash (hex)."""

    ALGO = "pbkdf2_sha256"
    ITERATIONS = 600_000

    def __init__(self, iterations: int = ITERATIONS):
        self.iterations = iterations
        self._leurre: str | None = None

    def hasher(self, mot_de_passe: str) -> str:
        sel = secrets.token_bytes(16)
        empreinte = hashlib.pbkdf2_hmac(
            "sha256", mot_de_passe.encode("utf-8"), sel, self.iterations
        )
        return f"{self.ALGO}${self.iterations}${sel.hex()}${empreinte.hex()}"

    def verifier(self, mot_de_passe: str, stocke: str) -> bool:
        try:
            algo, iterations, sel_hex, hash_hex = stocke.split("$")
            if algo != self.ALGO:
                return False
            empreinte = hashlib.pbkdf2_hmac(
                "sha256", mot_de_passe.encode("utf-8"), bytes.fromhex(sel_hex), int(iterations)
            )
        except (ValueError, TypeError):
            return False
        return secrets.compare_digest(empreinte.hex(), hash_hex)

    def verifier_leurre(self, mot_de_passe: str) -> None:
        """Dépense le même temps de calcul quand l'utilisateur n'existe pas
        (évite de révéler quels noms de compte existent)."""
        if self._leurre is None:
            self._leurre = self.hasher(secrets.token_hex(8))
        self.verifier(mot_de_passe, self._leurre)


# ----------------------------------------------------------------------
# Base de données
# ----------------------------------------------------------------------
class Database:
    """Ouvre la connexion SQLite, crée le schéma et migre les anciennes bases."""

    def __init__(self, chemin: str | Path = FICHIER_DB):
        self.conn = sqlite3.connect(chemin)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self._creer_schema()
        self._migrer()

    def _creer_schema(self) -> None:
        urgences = ", ".join(f"'{u}'" for u in URGENCES)
        statuts = ", ".join(f"'{s}'" for s in STATUTS)
        roles = ", ".join(f"'{r}'" for r in ROLES)
        with self.conn:
            self.conn.executescript(
                f"""
                CREATE TABLE IF NOT EXISTS users (
                    id            INTEGER PRIMARY KEY AUTOINCREMENT,
                    nom           TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    mot_de_passe  TEXT NOT NULL,
                    role          TEXT NOT NULL CHECK (role IN ({roles})),
                    actif         INTEGER NOT NULL DEFAULT 1 CHECK (actif IN (0, 1)),
                    date_creation TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS tickets (
                    id            INTEGER PRIMARY KEY AUTOINCREMENT,
                    titre         TEXT NOT NULL,
                    motif         TEXT NOT NULL DEFAULT '',
                    urgence       TEXT NOT NULL CHECK (urgence IN ({urgences})),
                    statut        TEXT NOT NULL CHECK (statut IN ({statuts})),
                    date_creation TEXT NOT NULL,
                    auteur_id     INTEGER REFERENCES users(id) ON DELETE SET NULL
                );
                CREATE TABLE IF NOT EXISTS commentaires (
                    id        INTEGER PRIMARY KEY AUTOINCREMENT,
                    ticket_id INTEGER NOT NULL
                              REFERENCES tickets(id) ON DELETE CASCADE,
                    texte     TEXT NOT NULL,
                    date      TEXT NOT NULL,
                    auteur_id INTEGER REFERENCES users(id) ON DELETE SET NULL
                );
                """
            )

    def _ajouter_colonne_si_absente(self, table: str, colonne: str, definition: str) -> None:
        colonnes = {l["name"] for l in self.conn.execute(f"PRAGMA table_info({table})")}
        if colonne not in colonnes:
            with self.conn:
                self.conn.execute(f"ALTER TABLE {table} ADD COLUMN {colonne} {definition}")

    def _migrer(self) -> None:
        """Bases créées en v2.0 : ajoute les colonnes d'auteur."""
        reference = "INTEGER REFERENCES users(id) ON DELETE SET NULL"
        self._ajouter_colonne_si_absente("tickets", "auteur_id", reference)
        self._ajouter_colonne_si_absente("commentaires", "auteur_id", reference)

    def close(self) -> None:
        self.conn.close()


class UserRepository:
    """Accès aux comptes utilisateurs."""

    def __init__(self, db: Database):
        self.conn = db.conn

    @staticmethod
    def _vers_utilisateur(ligne: sqlite3.Row) -> Utilisateur:
        return Utilisateur(
            nom=ligne["nom"],
            role=ligne["role"],
            actif=bool(ligne["actif"]),
            id_utilisateur=ligne["id"],
            date_creation=datetime.strptime(ligne["date_creation"], FORMAT_DATE_DB),
        )

    def creer(self, nom: str, mot_de_passe_hash: str, role: str = ROLE_UTILISATEUR) -> Utilisateur:
        utilisateur = Utilisateur(nom=nom, role=role)
        try:
            with self.conn:
                curseur = self.conn.execute(
                    "INSERT INTO users (nom, mot_de_passe, role, actif, date_creation) "
                    "VALUES (?, ?, ?, 1, ?)",
                    (nom, mot_de_passe_hash, role, utilisateur.date_creation.strftime(FORMAT_DATE_DB)),
                )
        except sqlite3.IntegrityError as erreur:
            raise ValueError("Ce nom d'utilisateur existe déjà.") from erreur
        utilisateur.id_utilisateur = curseur.lastrowid
        return utilisateur

    def trouver_pour_connexion(self, nom: str) -> tuple[Utilisateur, str] | None:
        ligne = self.conn.execute("SELECT * FROM users WHERE nom = ?", (nom,)).fetchone()
        return (self._vers_utilisateur(ligne), ligne["mot_de_passe"]) if ligne else None

    def par_id(self, id_utilisateur: int | None) -> Utilisateur | None:
        ligne = self.conn.execute("SELECT * FROM users WHERE id = ?", (id_utilisateur,)).fetchone()
        return self._vers_utilisateur(ligne) if ligne else None

    def lister(self) -> list[Utilisateur]:
        return [
            self._vers_utilisateur(l)
            for l in self.conn.execute("SELECT * FROM users ORDER BY nom COLLATE NOCASE")
        ]

    def compter(self) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]

    def compter_admins_actifs(self, exclure_id: int | None = None) -> int:
        return self.conn.execute(
            "SELECT COUNT(*) FROM users WHERE role = ? AND actif = 1 AND id IS NOT ?",
            (ROLE_ADMIN, exclure_id),
        ).fetchone()[0]

    def changer_role(self, id_utilisateur: int, role: str) -> None:
        with self.conn:
            self.conn.execute("UPDATE users SET role = ? WHERE id = ?", (role, id_utilisateur))

    def definir_actif(self, id_utilisateur: int, actif: bool) -> None:
        with self.conn:
            self.conn.execute(
                "UPDATE users SET actif = ? WHERE id = ?", (int(actif), id_utilisateur)
            )

    def changer_mot_de_passe(self, id_utilisateur: int, mot_de_passe_hash: str) -> None:
        with self.conn:
            self.conn.execute(
                "UPDATE users SET mot_de_passe = ? WHERE id = ?", (mot_de_passe_hash, id_utilisateur)
            )

    def supprimer(self, id_utilisateur: int) -> None:
        with self.conn:
            self.conn.execute("DELETE FROM users WHERE id = ?", (id_utilisateur,))


class TicketRepository:
    """Accès CRUD aux tickets et à leurs commentaires."""

    def __init__(self, db: Database):
        self.conn = db.conn

    def ajouter(self, ticket: Ticket) -> Ticket:
        with self.conn:
            curseur = self.conn.execute(
                "INSERT INTO tickets (titre, motif, urgence, statut, date_creation, auteur_id) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    ticket.titre,
                    ticket.motif,
                    ticket.urgence,
                    ticket.statut,
                    ticket.date_creation.strftime(FORMAT_DATE_DB),
                    ticket.auteur_id,
                ),
            )
        ticket.id_ticket = curseur.lastrowid
        return ticket

    def lister(self, auteur_id: int | None = None) -> list[Ticket]:
        """Tous les tickets, ou seulement ceux d'un auteur si `auteur_id` est fourni."""
        requete = (
            "SELECT t.*, u.nom AS auteur_nom FROM tickets t "
            "LEFT JOIN users u ON u.id = t.auteur_id"
        )
        parametres: tuple = ()
        if auteur_id is not None:
            requete += " WHERE t.auteur_id = ?"
            parametres = (auteur_id,)
        lignes = self.conn.execute(requete + " ORDER BY t.id", parametres).fetchall()

        ids = {l["id"] for l in lignes}
        commentaires: dict[int, list[Commentaire]] = {}
        for c in self.conn.execute(
            "SELECT c.*, u.nom AS auteur_nom FROM commentaires c "
            "LEFT JOIN users u ON u.id = c.auteur_id ORDER BY c.id"
        ):
            if c["ticket_id"] in ids:
                commentaires.setdefault(c["ticket_id"], []).append(
                    Commentaire(
                        c["texte"], datetime.strptime(c["date"], FORMAT_DATE_DB), c["auteur_nom"]
                    )
                )

        return [
            Ticket(
                titre=l["titre"],
                motif=l["motif"],
                urgence=l["urgence"],
                statut=l["statut"],
                id_ticket=l["id"],
                date_creation=datetime.strptime(l["date_creation"], FORMAT_DATE_DB),
                commentaires=commentaires.get(l["id"], []),
                auteur_id=l["auteur_id"],
                auteur=l["auteur_nom"],
            )
            for l in lignes
        ]

    def sauver_statut(self, ticket: Ticket) -> None:
        with self.conn:
            self.conn.execute(
                "UPDATE tickets SET statut = ? WHERE id = ?", (ticket.statut, ticket.id_ticket)
            )

    def sauver_commentaire(
        self, ticket: Ticket, commentaire: Commentaire, auteur_id: int | None
    ) -> None:
        with self.conn:
            self.conn.execute(
                "INSERT INTO commentaires (ticket_id, texte, date, auteur_id) VALUES (?, ?, ?, ?)",
                (
                    ticket.id_ticket,
                    commentaire.texte,
                    commentaire.date.strftime(FORMAT_DATE_DB),
                    auteur_id,
                ),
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
            f"| **Auteur** | {ticket.auteur or 'Inconnu'} |",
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