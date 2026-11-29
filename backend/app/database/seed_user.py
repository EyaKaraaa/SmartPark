from app.database.connection import SessionLocal
from app.models import models

db = SessionLocal()

try:
    utilisateur = db.query(models.Utilisateur).filter(
        models.Utilisateur.email == "test@parkmind.tn"
    ).first()

    if not utilisateur:
        utilisateur = models.Utilisateur(
            nom="Utilisateur Test",
            email="test@parkmind.tn",
            mot_de_passe="mot_de_passe_test",
            role="client"
        )

        db.add(utilisateur)
        db.commit()

        print("Utilisateur de test créé avec succès !")
    else:
        print("L'utilisateur de test existe déjà.")

finally:
    utilisateur2 = db.query(models.Utilisateur).filter(
    models.Utilisateur.email == "test2@parkmind.tn"
).first()

if not utilisateur2:
    utilisateur2 = models.Utilisateur(
        nom="Utilisateur Test 2",
        email="test2@parkmind.tn",
        mot_de_passe="mot_de_passe_test",
        role="client"
    )
    db.add(utilisateur2)
    db.commit()
    print("Deuxième utilisateur créé !")
    db.close()