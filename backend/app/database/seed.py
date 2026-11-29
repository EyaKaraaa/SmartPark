from app.database.connection import engine, SessionLocal, Base
from app.models import models

# Créer les tables
Base.metadata.create_all(bind=engine)

# Ouvrir une session
db = SessionLocal()

try:
    # Vérifier si les places existent déjà
    for i in range(1, 7):
        numero = f"P{i}"

        place = db.query(models.Place).filter(
            models.Place.numero == numero
        ).first()

        if not place:
            nouvelle_place = models.Place(
                numero=numero,
                etat="LIBRE"
            )
            db.add(nouvelle_place)

    db.commit()
    print("Les 6 places ont été initialisées avec succès !")

finally:
    db.close()