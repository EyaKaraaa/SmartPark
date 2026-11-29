from sqlalchemy import (
    Column, Integer, String, Date, Time,
    DateTime, Float, Text, ForeignKey
)
from sqlalchemy.orm import relationship
from datetime import datetime

from app.database.connection import Base


# 1. Utilisateurs
class Utilisateur(Base):
    __tablename__ = "utilisateurs"

    id = Column(Integer, primary_key=True, index=True)
    nom = Column(String, nullable=False)
    email = Column(String, unique=True, nullable=False)
    mot_de_passe = Column(String, nullable=False)
    role = Column(String, default="client")

    reservations = relationship("Reservation", back_populates="utilisateur")


# 2. Places
class Place(Base):
    __tablename__ = "places"

    id = Column(Integer, primary_key=True, index=True)
    numero = Column(String, unique=True, nullable=False)
    etat = Column(String, default="LIBRE")
    derniere_mise_a_jour = Column(DateTime, default=datetime.now)


# 3. Réservations
class Reservation(Base):
    __tablename__ = "reservations"

    id = Column(Integer, primary_key=True, index=True)
    utilisateur_id = Column(Integer, ForeignKey("utilisateurs.id"))
    place_id = Column(Integer, ForeignKey("places.id"))

    date = Column(Date, nullable=False)
    debut = Column(Time, nullable=False)
    fin = Column(Time, nullable=False)

    statut = Column(String, default="créée")
    qr_token = Column(String, unique=True, nullable=True)

    utilisateur = relationship(
        "Utilisateur", back_populates="reservations"
    )


# 4. Paiements
class Paiement(Base):
    __tablename__ = "paiements"

    id = Column(Integer, primary_key=True, index=True)
    reservation_id = Column(
        Integer, ForeignKey("reservations.id"), unique=True
    )
    montant = Column(Float, nullable=False)
    statut = Column(String, default="en_attente")
    date_paiement = Column(DateTime, default=datetime.now)


# 5. Événements d'accès
class EvenementAcces(Base):
    __tablename__ = "evenements_acces"

    id = Column(Integer, primary_key=True, index=True)
    reservation_id = Column(Integer, ForeignKey("reservations.id"))
    type = Column(String, nullable=False)
    horodatage = Column(DateTime, default=datetime.now)
    motif = Column(Text, nullable=True)


# 6. Anomalies
class Anomalie(Base):
    __tablename__ = "anomalies"

    id = Column(Integer, primary_key=True, index=True)
    type = Column(String, nullable=False)
    place_id = Column(Integer, ForeignKey("places.id"))
    horodatage = Column(DateTime, default=datetime.now)
    statut = Column(String, default="ouverte")


# 7. Compteurs
class Compteur(Base):
    __tablename__ = "compteurs"

    id = Column(Integer, primary_key=True, index=True)
    entrees = Column(Integer, default=0)
    sorties = Column(Integer, default=0)
    disponibles = Column(Integer, default=6)
    horodatage = Column(DateTime, default=datetime.now)