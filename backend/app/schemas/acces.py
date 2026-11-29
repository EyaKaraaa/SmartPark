from pydantic import BaseModel


class EntreeCreate(BaseModel):
    qr_token: str


class SortieCreate(BaseModel):
    qr_token: str