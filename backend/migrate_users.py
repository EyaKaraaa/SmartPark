"""
Migration de la table 'utilisateurs' pour l'application mobile SmartPark.

Avant : id, nom, email, mot_de_passe (en clair), role
Après : id, prenom, nom, username, mot_de_passe (haché), role, date_inscription

- Les id sont conservés, donc les réservations restent liées aux mêmes utilisateurs.
- username = partie avant le @ de l'ancien email (test@parkmind.tn -> test).
- Une copie de sauvegarde est faite avant : parkmind_avant_migration_users.db
- Ajoute aussi le compte de démo de l'application : eya_bs / eya2026

Lancer UNE seule fois, depuis le dossier backend :  python migrate_users.py
"""
import shutil
import sqlite3
from datetime import datetime

from app.security import hacher_mot_de_passe

DB = "parkmind.db"


def maintenant():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")

connexion = sqlite3.connect(DB)
colonnes = [ligne[1] for ligne in connexion.execute("PRAGMA table_info(utilisateurs)")]

if "username" in colonnes:
    print("Déjà migrée : la table 'utilisateurs' a déjà la colonne username.")
else:
    connexion.close()
    shutil.copyfile(DB, "parkmind_avant_migration_users.db")
    print("Sauvegarde créée : parkmind_avant_migration_users.db")

    connexion = sqlite3.connect(DB)
    connexion.execute("PRAGMA foreign_keys = OFF")
    anciens = connexion.execute(
        "SELECT id, nom, email, mot_de_passe, role FROM utilisateurs"
    ).fetchall()

    connexion.execute("""
        CREATE TABLE utilisateurs_new (
            id INTEGER NOT NULL PRIMARY KEY,
            prenom VARCHAR NOT NULL,
            nom VARCHAR NOT NULL,
            username VARCHAR NOT NULL UNIQUE,
            mot_de_passe VARCHAR NOT NULL,
            role VARCHAR,
            date_inscription DATETIME
        )
    """)

    pris = set()
    for id_, nom_complet, email, mot_de_passe, role in anciens:
        morceaux = (nom_complet or "").split(" ", 1)
        prenom = morceaux[0] or "Utilisateur"
        nom = morceaux[1] if len(morceaux) > 1 else "-"

        username = (email or f"user{id_}").split("@")[0].lower()
        base, n = username, 1
        while username in pris:
            n += 1
            username = f"{base}{n}"
        pris.add(username)

        connexion.execute(
            "INSERT INTO utilisateurs_new VALUES (?, ?, ?, ?, ?, ?, ?)",
            (id_, prenom, nom, username, hacher_mot_de_passe(mot_de_passe),
             role or "client", maintenant())
        )
        print(f"  utilisateur {id_} : {prenom} {nom} -> username '{username}' "
              f"(mot de passe inchangé : {mot_de_passe})")

    connexion.execute("DROP TABLE utilisateurs")
    connexion.execute("ALTER TABLE utilisateurs_new RENAME TO utilisateurs")
    connexion.execute("CREATE INDEX ix_utilisateurs_id ON utilisateurs (id)")
    connexion.execute("CREATE UNIQUE INDEX ix_utilisateurs_username ON utilisateurs (username)")
    connexion.commit()
    print("Table 'utilisateurs' migrée.")

# Compte de démo de l'application mobile
if not connexion.execute("SELECT 1 FROM utilisateurs WHERE username = 'eya_bs'").fetchone():
    connexion.execute(
        "INSERT INTO utilisateurs (prenom, nom, username, mot_de_passe, role, date_inscription) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        ("Eya", "Ben Salah", "eya_bs", hacher_mot_de_passe("eya2026"), "client", maintenant())
    )
    connexion.commit()
    print("Compte de démo ajouté : eya_bs / eya2026")

connexion.close()
print("Terminé.")
