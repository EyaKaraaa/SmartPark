from pydantic import BaseModel
from datetime import datetime
from typing import Literal


class AccessValidateRequest(BaseModel):
    gateType: Literal["ENTRY", "EXIT"]
    qrToken: str
    deviceId: str
    scannedAt: datetime


class AccessPassageRequest(BaseModel):
    authorizationId: str
    deviceId: str
    detectedAt: datetime


class WalkInRequest(BaseModel):
    deviceId: str
    gateType: Literal["ENTRY"]


class WalkInPaymentRequest(BaseModel):
    sessionId: int