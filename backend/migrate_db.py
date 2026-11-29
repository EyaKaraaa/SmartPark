from sqlalchemy import inspect, text

from app.database.connection import engine, Base
from app.models import models


print("Début de la migration ParkMind...")

inspector = inspect(engine)

with engine.begin() as connection:

    # 1. Ajouter les nouvelles colonnes aux réservations
    colonnes_reservations = [
        ("client_id", "VARCHAR"),
        ("vehicle_plate", "VARCHAR"),
        ("start_at", "DATETIME"),
        ("end_at", "DATETIME"),
        ("entree_reelle", "DATETIME"),
        ("sortie_reelle", "DATETIME")
    ]

    existantes = {
        colonne["name"]
        for colonne in inspector.get_columns("reservations")
    }

    for nom, type_sql in colonnes_reservations:
        if nom not in existantes:
            connection.execute(
                text(
                    f"ALTER TABLE reservations "
                    f"ADD COLUMN {nom} {type_sql}"
                )
            )
            print(f"Colonne ajoutée : reservations.{nom}")

    # 2. Ajouter session_id aux événements
    colonnes_evenements = {
        colonne["name"]
        for colonne in inspector.get_columns("evenements_acces")
    }

    if "session_id" not in colonnes_evenements:
        connection.execute(text(
            "ALTER TABLE evenements_acces ADD COLUMN session_id INTEGER"
        ))
        print("Colonne ajoutée : evenements_acces.session_id")

    # 3. Adapter la table des paiements
    colonnes_paiements = {
        colonne["name"]
        for colonne in inspector.get_columns("paiements")
    }

    if "session_id" not in colonnes_paiements:

        connection.execute(text("""
            CREATE TABLE paiements_new (
                id INTEGER PRIMARY KEY,
                reservation_id INTEGER,
                session_id INTEGER,
                type_paiement VARCHAR DEFAULT 'RESERVATION',
                montant FLOAT NOT NULL,
                statut VARCHAR DEFAULT 'en_attente',
                date_paiement DATETIME,
                FOREIGN KEY (reservation_id)
                    REFERENCES reservations(id),
                FOREIGN KEY (session_id)
                    REFERENCES sessions_sans_reservation(id)
            )
        """))

        connection.execute(text("""
            INSERT INTO paiements_new (
                id,
                reservation_id,
                montant,
                statut,
                date_paiement
            )
            SELECT
                id,
                reservation_id,
                montant,
                statut,
                date_paiement
            FROM paiements
        """))

        connection.execute(text("DROP TABLE paiements"))

        connection.execute(text("""
            ALTER TABLE paiements_new RENAME TO paiements
        """))

        print("Table paiements mise à jour.")

# 4. Créer les nouvelles tables
Base.metadata.create_all(bind=engine)

print("Migration terminée avec succès !")