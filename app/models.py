from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class CreateOperationRequest(BaseModel):
    operationId: str
    amount: str = Field(pattern=r"^\d+\.\d{2}$")
    currency: str = Field(pattern=r"^RUB$")
    description: Optional[str] = None


class OperationResponse(BaseModel):
    operationId: str
    amount: str
    currency: str
    description: Optional[str]
    status: str
    providerPaymentId: Optional[str]


class ProviderPaymentRequest(BaseModel):
    operationId: str
    amount: str
    currency: str


class ProviderPaymentResponse(BaseModel):
    providerPaymentId: str
    status: str


class ReceiptRequest(BaseModel):
    providerPaymentId: str
    operationId: str
    result: str = Field(pattern=r"^(COMPLETED|REJECTED)$")
    message: str
    occurredAt: datetime


class EventResponse(BaseModel):
    eventId: int
    type: str
    fromStatus: Optional[str]
    toStatus: str
    message: str
    occurredAt: datetime
