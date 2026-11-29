from pydantic import BaseModel, Field
from datetime import date, time


class ReservationCreate(BaseModel):
    utilisateur_id: int
    place_id: int
    date: date
    debut: time
    fin: time


class ReservationResponse(BaseModel):
    id: int
    utilisateur_id: int
    place_id: int
    date: date
    debut: time
    fin: time
    statut: str
    qr_token: str | None = None

    class Config:
        from_attributes = True

class ReservationUpdate(BaseModel):
    date: date
    debut: time
    fin: time
    place_id: int | None = None   # optionnel : changer de place