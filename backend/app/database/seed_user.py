"""Crée les utilisateurs de test (nouvelle table : prenom, nom, username)."""
from datetime import datetime

from app.database.connection import SessionLocal
from app.models import models
from app.security import hacher_mot_de_passe

UTILISATEURS = [
    ("Utilisateur", "Test", "test", "mot_de_passe_test"),
    ("Utilisateur", "Test 2", "test2", "mot_de_passe_test"),
    ("Eya", "Ben Salah", "eya_bs", "eya2026"),
]

db = SessionLocal()
try:
    for prenom, nom, username, mot_de_passe in UTILISATEURS:
        existe = db.query(models.Utilisateur).filter(
            models.Utilisateur.username == username
        ).first()
        if existe:
            print(f"'{username}' existe déjà.")
            continue
        db.add(models.Utilisateur(
            prenom=prenom,
            nom=nom,
            username=username,
            mot_de_passe=hacher_mot_de_passe(mot_de_passe),
            role="client",
            date_inscription=datetime.now(),
        ))
        db.commit()
        print(f"Utilisateur '{username}' créé.")
finally:
    db.close()
