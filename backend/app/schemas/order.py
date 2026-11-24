import uuid
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Status = Literal["En attente", "À préparer", "Expédiée", "Livrée", "Annulée"]


class OrderIn(BaseModel):
    reference: str = Field(min_length=1, max_length=40)
    customer_name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="Commande manuelle", max_length=255)
    order_date: date
    total: float = Field(ge=0, le=9_999_999)
    status: Status = "En attente"

    @field_validator("reference", "customer_name")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Champ obligatoire.")
        return v


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    reference: str
    customer_name: str
    description: str
    order_date: date
    total: float
    status: str
    source: str


class OrderStats(BaseModel):
    to_process: int
    shipping: int
    delivered_this_month: int