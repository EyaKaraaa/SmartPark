from sqlalchemy import (
    Column, Integer, String, Date, Time,
    DateTime, Float, Text, ForeignKey, Boolean
)
from sqlalchemy.orm import relationship
from datetime import datetime

from app.database.connection import Base


# 1. Utilisateurs
class Utilisateur(Base):
    __tablename__ = "utilisateurs"

    id = Column(Integer, primary_key=True, index=True)
    prenom = Column(String, nullable=False)          # Name (prénom)
    nom = Column(String, nullable=False)             # Surname (nom de famille)
    username = Column(String, unique=True, nullable=False, index=True)
    mot_de_passe = Column(String, nullable=False)    # haché (voir app/security.py)
    role = Column(String, default="client")
    date_inscription = Column(DateTime, default=datetime.now)

    reservations = relationship(
        "Reservation",
        back_populates="utilisateur"
    )


# 2. Places
class Place(Base):
    __tablename__ = "places"

    id = Column(Integer, primary_key=True, index=True)
    numero = Column(String, unique=True, nullable=False)
    etat = Column(String, default="LIBRE")
    derniere_mise_a_jour = Column(
        DateTime,
        default=datetime.now
    )


# 3. Réservations
class Reservation(Base):
    __tablename__ = "reservations"

    id = Column(Integer, primary_key=True, index=True)

    utilisateur_id = Column(
        Integer,
        ForeignKey("utilisateurs.id")
    )

    place_id = Column(
        Integer,
        ForeignKey("places.id")
    )

    # Anciennes informations conservées
    date = Column(Date, nullable=False)
    debut = Column(Time, nullable=False)
    fin = Column(Time, nullable=False)

    # Nouvelles informations SMARTPARK
    client_id = Column(String, nullable=True)
    vehicle_plate = Column(String, nullable=True)
    start_at = Column(DateTime, nullable=True)
    end_at = Column(DateTime, nullable=True)

    statut = Column(String, default="créée")
    qr_token = Column(String, unique=True, nullable=True)

    # Dates réelles de passage
    entree_reelle = Column(DateTime, nullable=True)
    sortie_reelle = Column(DateTime, nullable=True)

    utilisateur = relationship(
        "Utilisateur",
        back_populates="reservations"
    )


# 4. Paiements
class Paiement(Base):
    __tablename__ = "paiements"

    id = Column(Integer, primary_key=True, index=True)

    reservation_id = Column(
        Integer,
        ForeignKey("reservations.id"),
        nullable=True
    )

    session_id = Column(
        Integer,
        ForeignKey("sessions_sans_reservation.id"),
        nullable=True
    )

    type_paiement = Column(
        String,
        default="RESERVATION"
    )

    montant = Column(Float, nullable=False)
    statut = Column(String, default="en_attente")
    date_paiement = Column(DateTime, default=datetime.now)


# 5. Stationnement sans réservation
class SessionSansReservation(Base):
    __tablename__ = "sessions_sans_reservation"

    id = Column(Integer, primary_key=True, index=True)

    ticket_token = Column(
        String,
        unique=True,
        nullable=False
    )

    place_id = Column(
        Integer,
        ForeignKey("places.id"),
        nullable=False
    )

    device_entree = Column(String, nullable=True)

    date_entree = Column(
        DateTime,
        default=datetime.now
    )

    date_sortie = Column(DateTime, nullable=True)

    montant = Column(Float, default=0)

    statut = Column(
        String,
        default="EN_COURS"
    )


# 6. Autorisations temporaires d'accès
class AutorisationAcces(Base):
    __tablename__ = "autorisations_acces"

    id = Column(Integer, primary_key=True, index=True)

    authorization_id = Column(
        String,
        unique=True,
        nullable=False
    )

    reservation_id = Column(
        Integer,
        ForeignKey("reservations.id"),
        nullable=True
    )

    session_id = Column(
        Integer,
        ForeignKey("sessions_sans_reservation.id"),
        nullable=True
    )

    gate_type = Column(String, nullable=False)
    device_id = Column(String, nullable=True)

    scanned_at = Column(
        DateTime,
        default=datetime.now
    )

    expires_at = Column(DateTime, nullable=False)

    used = Column(Boolean, default=False)

    passage_at = Column(DateTime, nullable=True)



# 7. Événements d'accès
class EvenementAcces(Base):
    __tablename__ = "evenements_acces"

    id = Column(Integer, primary_key=True, index=True)

    reservation_id = Column(
        Integer,
        ForeignKey("reservations.id"),
        nullable=True
    )

    session_id = Column(
        Integer,
        ForeignKey("sessions_sans_reservation.id"),
        nullable=True
    )

    type = Column(String, nullable=False)

    horodatage = Column(
        DateTime,
        default=datetime.now
    )

    motif = Column(Text, nullable=True)


# 8. Anomalies
class Anomalie(Base):
    __tablename__ = "anomalies"

    id = Column(Integer, primary_key=True, index=True)

    type = Column(String, nullable=False)

    place_id = Column(
        Integer,
        ForeignKey("places.id")
    )

    horodatage = Column(
        DateTime,
        default=datetime.now
    )

    statut = Column(String, default="ouverte")


# 9. Compteurs
class Compteur(Base):
    __tablename__ = "compteurs"

    id = Column(Integer, primary_key=True, index=True)

    entrees = Column(Integer, default=0)
    sorties = Column(Integer, default=0)
    disponibles = Column(Integer, default=6)

    horodatage = Column(
        DateTime,
        default=datetime.now
    )