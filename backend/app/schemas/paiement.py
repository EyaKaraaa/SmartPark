from pydantic import BaseModel


class PaiementCreate(BaseModel):
    reservation_id: int
    montant: float


class PaiementResponse(BaseModel):
    id: int
    reservation_id: int
    montant: float
    statut: str

    class Config:
        from_attributes = True