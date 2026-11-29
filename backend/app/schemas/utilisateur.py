from pydantic import BaseModel
from datetime import datetime


class InscriptionRequest(BaseModel):
    prenom: str          # Name
    nom: str             # Surname
    username: str
    mot_de_passe: str


class ConnexionRequest(BaseModel):
    username: str
    mot_de_passe: str


class UtilisateurResponse(BaseModel):
    id: int
    prenom: str
    nom: str
    username: str
    role: str | None = None
    date_inscription: datetime | None = None

    class Config:
        from_attributes = True
