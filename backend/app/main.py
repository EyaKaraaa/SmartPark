from fastapi import FastAPI, Depends
from sqlalchemy.orm import Session
from fastapi.middleware.cors import CORSMiddleware
from app.database.connection import engine, Base, SessionLocal
from app.models import models

from fastapi import HTTPException
from datetime import datetime
import secrets

from app.schemas.reservation import ReservationCreate, ReservationResponse
from app.schemas.reservation import ReservationUpdate
from app.schemas.paiement import PaiementCreate, PaiementResponse
from app.schemas.acces import EntreeCreate, SortieCreate
from app.schemas.utilisateur import (
    InscriptionRequest, ConnexionRequest, UtilisateurResponse
)
from app.security import hacher_mot_de_passe, verifier_mot_de_passe

import re
from datetime import date as Date, time as Time

from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP

from app.schemas.smartpark import (
    AccessValidateRequest,
    AccessPassageRequest,
    WalkInRequest,
    WalkInPaymentRequest
)
# Création des tables
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="ParkMind API",
    description="Smart Parking Management System",
    version="1.0.0"
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5500"],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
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


STATUTS_ACTIFS = ["créée", "payée", "utilisée"]


def reservation_to_dict(reservation, db: Session):
    """Réservation + numéro de place, envoyée à l'application mobile."""
    place = db.query(models.Place).filter(
        models.Place.id == reservation.place_id
    ).first()
    return {
        "id": reservation.id,
        "utilisateur_id": reservation.utilisateur_id,
        "place_id": reservation.place_id,
        "place_numero": place.numero if place else None,
        "date": reservation.date,
        "debut": reservation.debut,
        "fin": reservation.fin,
        "statut": reservation.statut,
        "qr_token": reservation.qr_token,
    }


# ---------------- Comptes (application mobile) ----------------

USERNAME_REGEX = re.compile(r"^[a-z0-9_.]{3,30}$")


@app.post("/api/auth/register", response_model=UtilisateurResponse, status_code=201)
def inscription(data: InscriptionRequest, db: Session = Depends(get_db)):
    prenom = data.prenom.strip()
    nom = data.nom.strip()
    username = data.username.strip().lower()
    mot_de_passe = data.mot_de_passe

    if not prenom or not nom:
        raise HTTPException(400, "Le prénom et le nom sont obligatoires")

    if not USERNAME_REGEX.match(username):
        raise HTTPException(
            400,
            "Nom d'utilisateur invalide : 3 à 30 caractères (lettres, chiffres, _ ou .)"
        )

    if (len(mot_de_passe) < 6
            or not re.search(r"[A-Za-z]", mot_de_passe)
            or not re.search(r"[0-9]", mot_de_passe)):
        raise HTTPException(
            400,
            "Le mot de passe doit contenir au moins 6 caractères, avec des lettres et des chiffres"
        )

    existe = db.query(models.Utilisateur).filter(
        models.Utilisateur.username == username
    ).first()
    if existe:
        raise HTTPException(409, "Nom d'utilisateur déjà utilisé")

    utilisateur = models.Utilisateur(
        prenom=prenom,
        nom=nom,
        username=username,
        mot_de_passe=hacher_mot_de_passe(mot_de_passe),
        role="client",
        date_inscription=datetime.now(),
    )
    db.add(utilisateur)
    db.commit()
    db.refresh(utilisateur)
    return utilisateur


@app.post("/api/auth/login", response_model=UtilisateurResponse)
def connexion(data: ConnexionRequest, db: Session = Depends(get_db)):
    utilisateur = db.query(models.Utilisateur).filter(
        models.Utilisateur.username == data.username.strip().lower()
    ).first()

    if not utilisateur or not verifier_mot_de_passe(data.mot_de_passe, utilisateur.mot_de_passe):
        raise HTTPException(401, "Nom d'utilisateur ou mot de passe incorrect")

    return utilisateur


@app.get("/api/utilisateurs/{utilisateur_id}/reservations")
def reservations_utilisateur(utilisateur_id: int, db: Session = Depends(get_db)):
    """Toutes les réservations d'un utilisateur (les plus récentes d'abord)."""
    reservations = db.query(models.Reservation).filter(
        models.Reservation.utilisateur_id == utilisateur_id
    ).order_by(
        models.Reservation.date.desc(), models.Reservation.debut.desc()
    ).all()
    return [reservation_to_dict(r, db) for r in reservations]


@app.get("/api/reservations/{reservation_id}")
def get_reservation(reservation_id: int, db: Session = Depends(get_db)):
    reservation = db.query(models.Reservation).filter(
        models.Reservation.id == reservation_id
    ).first()
    if not reservation:
        raise HTTPException(404, "Réservation introuvable")
    return reservation_to_dict(reservation, db)


@app.get("/api/places/disponibilite")
def disponibilite_places(
    date: Date,
    debut: Time,
    fin: Time,
    exclure: int | None = None,
    db: Session = Depends(get_db)
):
    """
    Pour chaque place : est-elle libre entre 'debut' et 'fin' ce jour-là ?
    'exclure' = id d'une réservation à ignorer (celle qu'on est en train de modifier).
    """
    requete = db.query(models.Reservation.place_id).filter(
        models.Reservation.date == date,
        models.Reservation.statut.in_(STATUTS_ACTIFS),
        models.Reservation.debut < fin,
        models.Reservation.fin > debut,
    )
    if exclure is not None:
        requete = requete.filter(models.Reservation.id != exclure)
    prises = {ligne[0] for ligne in requete.all()}

    # Si le créneau demandé contient "maintenant", une place occupée en ce moment est prise
    maintenant = datetime.now()
    inclut_maintenant = (
        date == maintenant.date() and debut <= maintenant.time() < fin
    )

    places = db.query(models.Place).order_by(models.Place.id).all()
    return [
        {
            "id": place.id,
            "numero": place.numero,
            "libre": place.id not in prises
            and not (inclut_maintenant and place.etat == "OCCUPÉE"),
        }
        for place in places
    ]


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

@app.post("/api/reservations")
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

    # 4. (Règle "une seule réservation active par utilisateur" retirée :
    #     l'application permet plusieurs réservations qui ne se chevauchent pas)
    statuts_actifs = STATUTS_ACTIFS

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

    return reservation_to_dict(nouvelle_reservation, db)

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

    # 4. Nouvelle place (optionnelle)
    nouvelle_place_id = nouvelles_donnees.place_id or reservation.place_id
    if not db.query(models.Place).filter(models.Place.id == nouvelle_place_id).first():
        raise HTTPException(status_code=404, detail="Place introuvable")

    # 5. Vérifier les chevauchements avec les autres réservations
    statuts_actifs = STATUTS_ACTIFS

    chevauchement = db.query(models.Reservation).filter(
        models.Reservation.id != reservation_id,
        models.Reservation.place_id == nouvelle_place_id,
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

    # 6. Mettre à jour la réservation
    reservation.place_id = nouvelle_place_id
    reservation.date = nouvelles_donnees.date
    reservation.debut = nouvelles_donnees.debut
    reservation.fin = nouvelles_donnees.fin

    db.commit()
    db.refresh(reservation)

    return reservation_to_dict(reservation, db)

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
        enregistrer_anomalie(
            db,
            "Tentative d'entrée avec une réservation non payée",
            reservation.place_id
        )

        raise HTTPException(
            status_code=403,
            detail="Réservation non payée : accès refusé"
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

    if not reservation:
        raise HTTPException(
            status_code=404,
            detail="QR Code invalide"
        )

    # 2. Vérifier que le véhicule est bien entré
    if reservation.statut != "utilisée":
        enregistrer_anomalie(
            db,
            "Tentative de sortie sans entrée préalable",
            reservation.place_id
        )
        raise HTTPException(
            status_code=403,
            detail="Sortie refusée : aucune entrée préalable enregistrée"
        )

    # 3. Récupérer la place
    place = db.query(models.Place).filter(
        models.Place.id == reservation.place_id
    ).first()

    if not place:
        raise HTTPException(
            status_code=404,
            detail="Place introuvable"
        )

    if place.etat != "OCCUPÉE":
        raise HTTPException(
            status_code=400,
            detail="Erreur : la place n'est pas occupée"
        )

    # 4. Terminer la réservation et libérer la place
    reservation.statut = "terminée"
    reservation.sortie_reelle = datetime.now()

    place.etat = "LIBRE"
    place.derniere_mise_a_jour = datetime.now()

    # 5. Enregistrer l'événement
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

@app.post("/api/access/validate")
def validate_access(
    data: AccessValidateRequest,
    db: Session = Depends(get_db)
):
    maintenant = datetime.now()

    # 1. Rechercher une réservation
    reservation = db.query(models.Reservation).filter(
        models.Reservation.qr_token == data.qrToken
    ).first()

    # 2. Si aucune réservation, rechercher un ticket Walk-in
    session = None

    if not reservation:
        session = db.query(models.SessionSansReservation).filter(
            models.SessionSansReservation.ticket_token == data.qrToken
        ).first()

    if not reservation and not session:
        raise HTTPException(404, "QR Code invalide")

    # 3. Vérification d'une réservation classique
    if reservation:

        debut = reservation.start_at or datetime.combine(
            reservation.date, reservation.debut
        )
        fin = reservation.end_at or datetime.combine(
            reservation.date, reservation.fin
        )

        if data.gateType == "ENTRY":
            if reservation.statut != "payée":
                raise HTTPException(403, "Réservation non payée ou déjà utilisée")

            if maintenant < debut or maintenant > fin:
                raise HTTPException(403, "Hors période de réservation")

        elif data.gateType == "EXIT":
            if reservation.statut != "utilisée":
                raise HTTPException(403, "Véhicule non enregistré à l'intérieur")

        place_id = reservation.place_id

    # 4. Vérification d'une session Walk-in
    else:

        if data.gateType != "EXIT":
            raise HTTPException(
                403,
                "Ce ticket Walk-in ne peut pas être utilisé pour une nouvelle entrée"
            )

        if session.statut != "EN_COURS":
            raise HTTPException(
                403,
                "Aucune session Walk-in active"
            )

        # Vérifier le paiement avant la sortie
        paiement = db.query(models.Paiement).filter(
            models.Paiement.session_id == session.id,
            models.Paiement.statut == "réussi"
        ).first()

        if not paiement:
            raise HTTPException(
                status_code=400,
                detail="Paiement obligatoire avant la sortie"
            )

        place_id = session.place_id

    # 5. Vérifier la place
    place = db.query(models.Place).filter(
        models.Place.id == place_id
    ).first()

    if not place:
        raise HTTPException(404, "Place introuvable")

    if data.gateType == "ENTRY" and place.etat != "LIBRE":
        raise HTTPException(409, "Place indisponible")

    if data.gateType == "EXIT" and place.etat != "OCCUPÉE":
        raise HTTPException(409, "Place non occupée")

    # 6. Créer une autorisation temporaire
    autorisation = models.AutorisationAcces(
        authorization_id=secrets.token_urlsafe(24),
        reservation_id=reservation.id if reservation else None,
        session_id=session.id if session else None,
        gate_type=data.gateType,
        device_id=data.deviceId,
        scanned_at=maintenant,
        expires_at=maintenant + timedelta(minutes=2),
        used=False
    )

    db.add(autorisation)
    db.commit()
    db.refresh(autorisation)

    return {
        "authorized": True,
        "authorizationId": autorisation.authorization_id,
        "reservationId": reservation.id if reservation else None,
        "sessionId": session.id if session else None,
        "spaceId": place.id,
        "spaceNumber": place.numero,
        "gateType": data.gateType,
        "expiresAt": autorisation.expires_at,
        "message": "Autorisation temporaire accordée"
    }

@app.post("/api/access/payment")
def pay_walk_in(
    data: WalkInPaymentRequest,
    db: Session = Depends(get_db)
):
    # 1. Rechercher la session
    session = db.query(models.SessionSansReservation).filter(
        models.SessionSansReservation.id == data.sessionId
    ).first()

    if not session:
        raise HTTPException(404, "Session introuvable")

    if session.statut != "EN_COURS":
        raise HTTPException(400, "Cette session n'est pas active")

    # 2. Vérifier si un paiement existe déjà
    paiement_existant = db.query(models.Paiement).filter(
        models.Paiement.session_id == session.id,
        models.Paiement.statut == "réussi"
    ).first()

    if paiement_existant:
        raise HTTPException(400, "Cette session est déjà payée")

    # 3. Calculer la durée réelle
    maintenant = datetime.now()

    duree_secondes = (
        maintenant - session.date_entree
    ).total_seconds()

    if duree_secondes <= 0:
        raise HTTPException(400, "Durée de stationnement invalide")

    # 4. Calculer le tarif : 3 DT par heure
    montant = (
        Decimal(str(duree_secondes)) * Decimal("3") / Decimal("3600")
    ).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)

    # 5. Enregistrer le montant
    session.montant = float(montant)

    # 6. Créer le paiement simulé
    paiement = models.Paiement(
        session_id=session.id,
        reservation_id=None,
        type_paiement="WALK_IN",
        montant=float(montant),
        statut="réussi"
    )

    db.add(paiement)
    db.commit()
    db.refresh(paiement)

    return {
        "success": True,
        "sessionId": session.id,
        "durationSeconds": int(duree_secondes),
        "hourlyRate": 3,
        "amountTnd": float(montant),
        "paymentStatus": "PAID",
        "message": "Paiement Walk-in effectué avec succès"
    }

@app.post("/api/access/passage")
def confirm_passage(
    data: AccessPassageRequest,
    db: Session = Depends(get_db)
):
    # 1. Rechercher l'autorisation
    autorisation = db.query(models.AutorisationAcces).filter(
        models.AutorisationAcces.authorization_id
        == data.authorizationId
    ).first()

    if not autorisation:
        raise HTTPException(404, "Autorisation introuvable")

    if autorisation.used:
        raise HTTPException(403, "Autorisation déjà utilisée")

    maintenant = datetime.now()

    if maintenant > autorisation.expires_at:
        raise HTTPException(403, "Autorisation expirée")

    if autorisation.device_id != data.deviceId:
        raise HTTPException(403, "Téléphone non autorisé")

    # 2. Traiter une session Walk-in
    if autorisation.session_id is not None:

        session = db.query(models.SessionSansReservation).filter(
            models.SessionSansReservation.id
            == autorisation.session_id
        ).first()

        if not session:
            raise HTTPException(404, "Session introuvable")

        place = db.query(models.Place).filter(
            models.Place.id == session.place_id
        ).first()

        if not place:
            raise HTTPException(404, "Place introuvable")

        # Entrée Walk-in
        if autorisation.gate_type == "ENTRY":

            if session.statut != "EN_ATTENTE":
                raise HTTPException(403, "Session déjà utilisée")

            if session.device_entree != data.deviceId:
                raise HTTPException(403, "Téléphone non autorisé")

            if place.etat != "LIBRE":
                raise HTTPException(409, "Place indisponible")

            session.statut = "EN_COURS"
            session.date_entree = data.detectedAt
            place.etat = "OCCUPÉE"

            type_evenement = "ENTREE"
            message = "Entrée Walk-in confirmée"

        # Sortie Walk-in
        elif autorisation.gate_type == "EXIT":

            if session.statut != "EN_COURS":
                raise HTTPException(403, "Session Walk-in non active")

            if place.etat != "OCCUPÉE":
                raise HTTPException(409, "Place non occupée")

            # Vérifier le paiement
            paiement = db.query(models.Paiement).filter(
                models.Paiement.session_id == session.id,
                models.Paiement.statut == "réussi"
            ).first()

            if not paiement:
                raise HTTPException(
                    403,
                    "Paiement obligatoire avant la sortie"
                )

            # Confirmer la sortie
            session.statut = "CLOSED"
            session.date_sortie = data.detectedAt

            place.etat = "LIBRE"
            place.derniere_mise_a_jour = data.detectedAt

            type_evenement = "SORTIE"
            message = "Sortie Walk-in confirmée"

        else:
            raise HTTPException(400, "Type de passage invalide")

        evenement = models.EvenementAcces(
            session_id=session.id,
            type=type_evenement,
            horodatage=data.detectedAt,
            motif=message + " par détection caméra"
        )

    # 3. Traiter une réservation classique
    else:

        reservation = db.query(models.Reservation).filter(
            models.Reservation.id == autorisation.reservation_id
        ).first()

        if not reservation:
            raise HTTPException(404, "Réservation introuvable")

        place = db.query(models.Place).filter(
            models.Place.id == reservation.place_id
        ).first()

        if not place:
            raise HTTPException(404, "Place introuvable")

        if autorisation.gate_type == "ENTRY":

            if reservation.statut != "payée" or place.etat != "LIBRE":
                raise HTTPException(403, "Entrée impossible")

            reservation.statut = "utilisée"
            reservation.entree_reelle = data.detectedAt
            place.etat = "OCCUPÉE"

            type_evenement = "ENTREE"
            message = "Entrée confirmée"

        elif autorisation.gate_type == "EXIT":

            if reservation.statut != "utilisée" or place.etat != "OCCUPÉE":
                raise HTTPException(403, "Sortie impossible")

            reservation.statut = "terminée"
            reservation.sortie_reelle = data.detectedAt

            place.etat = "LIBRE"
            place.derniere_mise_a_jour = data.detectedAt

            type_evenement = "SORTIE"
            message = "Sortie confirmée"

        else:
            raise HTTPException(400, "Type de passage invalide")

        evenement = models.EvenementAcces(
            reservation_id=reservation.id,
            type=type_evenement,
            horodatage=data.detectedAt,
            motif=message + " par détection caméra"
        )

    # 4. Consommer l'autorisation
    autorisation.used = True
    autorisation.passage_at = data.detectedAt

    db.add(evenement)
    db.commit()

    return {
        "success": True,
        "message": message,
        "spaceId": place.id,
        "spaceNumber": place.numero,
        "spaceStatus": place.etat
    }

@app.post("/api/access/walk-in")
def create_walk_in(
    data: WalkInRequest,
    db: Session = Depends(get_db)
):
        # 1. Expirer les sessions Walk-in dont l'autorisation est expirée
    maintenant = datetime.now()

    sessions_expirees = db.query(
        models.SessionSansReservation
    ).join(
        models.AutorisationAcces,
        models.AutorisationAcces.session_id == models.SessionSansReservation.id
    ).filter(
        models.SessionSansReservation.statut == "EN_ATTENTE",
        models.AutorisationAcces.expires_at <= maintenant,
        models.AutorisationAcces.used == False
    ).all()

    for session_expiree in sessions_expirees:
        session_expiree.statut = "EXPIREE"

    db.commit()
    # 1. Récupérer les places déjà attribuées à des sessions en attente
    places_en_attente = db.query(
        models.SessionSansReservation.place_id
    ).filter(
        models.SessionSansReservation.statut == "EN_ATTENTE"
    ).all()

    ids_places_en_attente = [p[0] for p in places_en_attente]

    # 2. Chercher une place libre qui n'est pas déjà attribuée
    place = db.query(models.Place).filter(
        models.Place.etat == "LIBRE",
        ~models.Place.id.in_(ids_places_en_attente)
    ).order_by(models.Place.id).first()

    if not place:
        raise HTTPException(
            status_code=409,
            detail="Aucune place disponible"
        )

    maintenant = datetime.now()

    # 2. Créer une session temporaire
    session = models.SessionSansReservation(
        ticket_token="SPK1:WALKIN:" + secrets.token_urlsafe(16),
        place_id=place.id,
        device_entree=data.deviceId,
        date_entree=maintenant,
        statut="EN_ATTENTE"
    )

    db.add(session)
    db.flush()

    # 3. Créer une autorisation temporaire
    autorisation = models.AutorisationAcces(
        authorization_id=secrets.token_urlsafe(24),
        session_id=session.id,
        gate_type="ENTRY",
        device_id=data.deviceId,
        scanned_at=maintenant,
        expires_at=maintenant + timedelta(minutes=2),
        used=False
    )

    db.add(autorisation)
    db.commit()

    return {
        "authorized": True,
        "authorizationId": autorisation.authorization_id,
        "sessionId": session.id,
        "ticketToken": session.ticket_token,
        "spaceId": place.id,
        "spaceNumber": place.numero,
        "message": "Session Walk-in créée. En attente du passage réel."
    }

@app.get("/api/walk-in/sessions")
def get_walk_in_sessions(db: Session = Depends(get_db)):
    maintenant = datetime.now()

    sessions_expirees = db.query(
        models.SessionSansReservation
    ).join(
        models.AutorisationAcces,
        models.AutorisationAcces.session_id == models.SessionSansReservation.id
    ).filter(
        models.SessionSansReservation.statut == "EN_ATTENTE",
        models.AutorisationAcces.expires_at <= maintenant,
        models.AutorisationAcces.used == False
    ).all()

    for session_expiree in sessions_expirees:
        session_expiree.statut = "EXPIREE"

    db.commit()

    sessions = db.query(
        models.SessionSansReservation
    ).order_by(
        models.SessionSansReservation.id
    ).all()

    return [
        {
            "id": session.id,
            "ticket_token": session.ticket_token,
            "place_id": session.place_id,
            "device_entree": session.device_entree,
            "date_entree": session.date_entree,
            "date_sortie": session.date_sortie,
            "montant": session.montant,
            "statut": session.statut
        }
        for session in sessions
    ]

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

@app.put("/api/anomalies/{anomalie_id}/resoudre")
def resoudre_anomalie(anomalie_id: int, db: Session = Depends(get_db)):

    anomalie = db.query(models.Anomalie).filter(
        models.Anomalie.id == anomalie_id
    ).first()

    if not anomalie:
        raise HTTPException(
            status_code=404,
            detail="Anomalie introuvable"
        )

    if anomalie.statut == "résolue":
        raise HTTPException(
            status_code=400,
            detail="Cette anomalie est déjà résolue"
        )

    anomalie.statut = "résolue"

    db.commit()
    db.refresh(anomalie)

    return {
        "message": "Anomalie résolue avec succès",
        "id": anomalie.id,
        "type": anomalie.type,
        "statut": anomalie.statut
    }
