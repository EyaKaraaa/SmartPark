from fastapi import FastAPI, Depends
from sqlalchemy.orm import Session

from app.database.connection import engine, Base, SessionLocal
from app.models import models

from fastapi import HTTPException
from datetime import datetime
import secrets

from app.schemas.reservation import ReservationCreate, ReservationResponse
from app.schemas.reservation import ReservationUpdate
from app.schemas.paiement import PaiementCreate, PaiementResponse
from app.schemas.acces import EntreeCreate, SortieCreate

# Création des tables
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="ParkMind API",
    description="Smart Parking Management System",
    version="1.0.0"
)

# Gestion de la connexion à la base de données
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@app.get("/")
def accueil():
    return {
        "message": "Bienvenue dans ParkMind API",
        "status": "Backend opérationnel"
    }


# API : récupérer toutes les places
@app.get("/api/places")
def get_places(db: Session = Depends(get_db)):
    places = db.query(models.Place).order_by(models.Place.id).all()

    return [
        {
            "id": place.id,
            "numero": place.numero,
            "etat": place.etat
        }
        for place in places
    ]

@app.post("/api/reservations", response_model=ReservationResponse)
def create_reservation(
    reservation: ReservationCreate,
    db: Session = Depends(get_db)
):
    # 1. Vérifier que l'utilisateur existe
    utilisateur = db.query(models.Utilisateur).filter(
        models.Utilisateur.id == reservation.utilisateur_id
    ).first()

    if not utilisateur:
        raise HTTPException(
            status_code=404,
            detail="Utilisateur introuvable"
        )

    # 2. Vérifier que la place existe
    place = db.query(models.Place).filter(
        models.Place.id == reservation.place_id
    ).first()

    if not place:
        raise HTTPException(
            status_code=404,
            detail="Place introuvable"
        )

    # 3. Vérifier la cohérence des horaires
    if reservation.debut >= reservation.fin:
        raise HTTPException(
            status_code=400,
            detail="L'heure de début doit être avant l'heure de fin"
        )

    # 4. Vérifier si l'utilisateur possède déjà une réservation active
    statuts_actifs = ["créée", "payée", "utilisée"]

    reservation_active = db.query(models.Reservation).filter(
        models.Reservation.utilisateur_id == reservation.utilisateur_id,
        models.Reservation.statut.in_(statuts_actifs)
    ).first()

    if reservation_active:
        raise HTTPException(
            status_code=400,
            detail="Vous possédez déjà une réservation active"
        )

    # 5. Vérifier le chevauchement avec une autre réservation
    chevauchement = db.query(models.Reservation).filter(
        models.Reservation.place_id == reservation.place_id,
        models.Reservation.date == reservation.date,
        models.Reservation.statut.in_(statuts_actifs),
        models.Reservation.debut < reservation.fin,
        models.Reservation.fin > reservation.debut
    ).first()

    if chevauchement:
        raise HTTPException(
            status_code=400,
            detail="Cette place est déjà réservée sur ce créneau"
        )

    # 6. Créer la réservation
    nouvelle_reservation = models.Reservation(
        utilisateur_id=reservation.utilisateur_id,
        place_id=reservation.place_id,
        date=reservation.date,
        debut=reservation.debut,
        fin=reservation.fin,
        statut="créée"
    )

    db.add(nouvelle_reservation)
    db.commit()
    db.refresh(nouvelle_reservation)

    return nouvelle_reservation

@app.put("/api/reservations/{reservation_id}")
def update_reservation(
    reservation_id: int,
    nouvelles_donnees: ReservationUpdate,
    db: Session = Depends(get_db)
):
    # 1. Vérifier que la réservation existe
    reservation = db.query(models.Reservation).filter(
        models.Reservation.id == reservation_id
    ).first()

    if not reservation:
        raise HTTPException(
            status_code=404,
            detail="Réservation introuvable"
        )

    # 2. Vérifier que la réservation peut être modifiée
    if reservation.statut not in ["créée", "payée"]:
        raise HTTPException(
            status_code=400,
            detail="Cette réservation ne peut plus être modifiée"
        )

    # 3. Vérifier les horaires
    if nouvelles_donnees.debut >= nouvelles_donnees.fin:
        raise HTTPException(
            status_code=400,
            detail="L'heure de début doit être avant l'heure de fin"
        )

    # 4. Vérifier les chevauchements avec les autres réservations
    statuts_actifs = ["créée", "payée", "utilisée"]

    chevauchement = db.query(models.Reservation).filter(
        models.Reservation.id != reservation_id,
        models.Reservation.place_id == reservation.place_id,
        models.Reservation.date == nouvelles_donnees.date,
        models.Reservation.debut < nouvelles_donnees.fin,
        models.Reservation.fin > nouvelles_donnees.debut,
        models.Reservation.statut.in_(statuts_actifs)
    ).first()

    if chevauchement:
        raise HTTPException(
            status_code=400,
            detail="Cette place est déjà réservée sur ce créneau"
        )

    # 5. Mettre à jour la réservation
    reservation.date = nouvelles_donnees.date
    reservation.debut = nouvelles_donnees.debut
    reservation.fin = nouvelles_donnees.fin

    db.commit()
    db.refresh(reservation)

    return reservation

@app.delete("/api/reservations/{reservation_id}")
def cancel_reservation(
    reservation_id: int,
    db: Session = Depends(get_db)
):
    # 1. Vérifier que la réservation existe
    reservation = db.query(models.Reservation).filter(
        models.Reservation.id == reservation_id
    ).first()

    if not reservation:
        raise HTTPException(
            status_code=404,
            detail="Réservation introuvable"
        )

    # 2. Vérifier que la réservation peut être annulée
    if reservation.statut not in ["créée", "payée"]:
        raise HTTPException(
            status_code=400,
            detail="Cette réservation ne peut plus être annulée"
        )

    # 3. Modifier le statut
    reservation.statut = "annulée"

    # 4. Enregistrer les modifications
    db.commit()
    db.refresh(reservation)

    return {
        "message": "Réservation annulée avec succès",
        "reservation_id": reservation.id,
        "statut": reservation.statut
    }

@app.get("/api/reservations", response_model=list[ReservationResponse])
def get_reservations(db: Session = Depends(get_db)):
    reservations = db.query(models.Reservation).order_by(
        models.Reservation.id
    ).all()

    return reservations

@app.post("/api/paiements", response_model=PaiementResponse)
def create_paiement(
    paiement_data: PaiementCreate,
    db: Session = Depends(get_db)
):
    # 1. Vérifier que la réservation existe
    reservation = db.query(models.Reservation).filter(
        models.Reservation.id == paiement_data.reservation_id
    ).first()

    if not reservation:
        raise HTTPException(
            status_code=404,
            detail="Réservation introuvable"
        )

    # 2. Vérifier le statut de la réservation
    if reservation.statut != "créée":
        raise HTTPException(
            status_code=400,
            detail="Cette réservation ne peut pas être payée"
        )

    # 3. Vérifier le montant
    if paiement_data.montant <= 0:
        raise HTTPException(
            status_code=400,
            detail="Le montant doit être supérieur à zéro"
        )

    # 4. Créer le paiement simulé
    nouveau_paiement = models.Paiement(
        reservation_id=paiement_data.reservation_id,
        montant=paiement_data.montant,
        statut="réussi"
    )

    # 5. Modifier le statut de la réservation
    reservation.statut = "payée"
    reservation.qr_token = secrets.token_urlsafe(32)

    db.add(nouveau_paiement)
    db.commit()
    db.refresh(nouveau_paiement)

    return nouveau_paiement

@app.post("/api/acces/entree")
def valider_entree(
    entree_data: EntreeCreate,
    db: Session = Depends(get_db)
):
    # 1. Rechercher la réservation avec le QR Token
    reservation = db.query(models.Reservation).filter(
        models.Reservation.qr_token == entree_data.qr_token
    ).first()

    # 2. Vérifier que le QR Token existe
    if not reservation:
        enregistrer_anomalie(
            db,
            "Tentative d'entrée avec QR Code invalide"
        )

        raise HTTPException(
            status_code=404,
            detail="QR Code invalide"
        )

    if reservation.statut == "annulée":
        enregistrer_anomalie(
            db,
            "Tentative d'entrée avec une réservation annulée",
            reservation.place_id
        )

        raise HTTPException(
            status_code=403,
            detail="Réservation annulée : accès refusé"
        )

    # 3. Vérifier que la réservation est payée
    if reservation.statut != "payée":
        raise HTTPException(
            status_code=400,
            detail="Réservation non payée ou déjà utilisée"
        )

    # 4. Vérifier la date et l'heure de réservation
    maintenant = datetime.now()

    debut_reservation = datetime.combine(
        reservation.date,
        reservation.debut
    )

    fin_reservation = datetime.combine(
        reservation.date,
        reservation.fin
    )

    if maintenant < debut_reservation or maintenant > fin_reservation:
        raise HTTPException(
            status_code=400,
            detail="Accès refusé : hors période de réservation"
        )

    # 5. Récupérer la place
    place = db.query(models.Place).filter(
        models.Place.id == reservation.place_id
    ).first()

    if not place:
        raise HTTPException(
            status_code=404,
            detail="Place introuvable"
        )

    if place.etat != "LIBRE":
        raise HTTPException(
            status_code=400,
            detail="Cette place n'est pas disponible"
        )

    # 6. Modifier les états
    reservation.statut = "utilisée"
    place.etat = "OCCUPÉE"

    # 7. Enregistrer l'événement d'entrée
    evenement = models.EvenementAcces(
        reservation_id=reservation.id,
        type="ENTREE",
        motif="Entrée autorisée par QR Code"
    )

    db.add(evenement)
    db.commit()

    return {
        "message": "Entrée autorisée",
        "reservation_id": reservation.id,
        "place": place.numero,
        "statut_reservation": reservation.statut,
        "etat_place": place.etat
    }

@app.post("/api/acces/sortie")
def valider_sortie(
    sortie_data: SortieCreate,
    db: Session = Depends(get_db)
):
    # 1. Rechercher la réservation avec le QR Token
    reservation = db.query(models.Reservation).filter(
        models.Reservation.qr_token == sortie_data.qr_token
    ).first()

    # 2. Vérifier que le QR Token existe
    if not reservation:
        raise HTTPException(
            status_code=404,
            detail="QR Code invalide"
        )

    # 3. Vérifier que le véhicule est bien entré
    if reservation.statut != "utilisée":
        raise HTTPException(
            status_code=400,
            detail="Sortie refusée : aucune entrée enregistrée"
        )

    # 4. Récupérer la place
    place = db.query(models.Place).filter(
        models.Place.id == reservation.place_id
    ).first()

    if not place:
        raise HTTPException(
            status_code=404,
            detail="Place introuvable"
        )

    # 5. Vérifier que la place est occupée
    if place.etat != "OCCUPÉE":
        raise HTTPException(
            status_code=400,
            detail="Erreur : la place n'est pas occupée"
        )

    # 6. Terminer la réservation
    reservation.statut = "terminée"

    # 7. Libérer la place
    place.etat = "LIBRE"
    place.derniere_mise_a_jour = datetime.now()

    # 8. Enregistrer l'événement de sortie
    evenement = models.EvenementAcces(
        reservation_id=reservation.id,
        type="SORTIE",
        motif="Sortie autorisée par QR Code"
    )

    db.add(evenement)
    db.commit()

    return {
        "message": "Sortie autorisée",
        "reservation_id": reservation.id,
        "place": place.numero,
        "statut_reservation": reservation.statut,
        "etat_place": place.etat
    }

@app.get("/api/compteurs")
def get_compteurs(db: Session = Depends(get_db)):

    # 1. Nombre total de places
    total_places = db.query(models.Place).count()

    # 2. Nombre de places libres
    places_libres = db.query(models.Place).filter(
        models.Place.etat == "LIBRE"
    ).count()

    # 3. Nombre de places occupées
    places_occupees = db.query(models.Place).filter(
        models.Place.etat == "OCCUPÉE"
    ).count()

    # 4. Nombre total d'entrées
    total_entrees = db.query(models.EvenementAcces).filter(
        models.EvenementAcces.type == "ENTREE"
    ).count()

    # 5. Nombre total de sorties
    total_sorties = db.query(models.EvenementAcces).filter(
        models.EvenementAcces.type == "SORTIE"
    ).count()

    # 6. Calcul du taux d'occupation
    if total_places > 0:
        taux_occupation = round(
            (places_occupees / total_places) * 100, 2
        )
    else:
        taux_occupation = 0

    return {
        "total_places": total_places,
        "places_libres": places_libres,
        "places_occupees": places_occupees,
        "total_entrees": total_entrees,
        "total_sorties": total_sorties,
        "taux_occupation": taux_occupation
    }

@app.get("/api/evenements")
def get_evenements(db: Session = Depends(get_db)):
    evenements = db.query(models.EvenementAcces).order_by(
        models.EvenementAcces.horodatage.desc()
    ).all()

    return evenements


@app.get("/api/anomalies")
def get_anomalies(db: Session = Depends(get_db)):
    anomalies = db.query(models.Anomalie).order_by(
        models.Anomalie.horodatage.desc()
    ).all()

    return anomalies

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def enregistrer_anomalie(db: Session, type_anomalie: str, place_id: int = None):
    anomalie = models.Anomalie(
        type=type_anomalie,
        place_id=place_id,
        statut="ouverte"
    )

    db.add(anomalie)
    db.commit()
    db.refresh(anomalie)

    return anomalie