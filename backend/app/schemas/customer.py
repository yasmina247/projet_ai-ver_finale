import re
import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

Segment = Literal["Fidèle", "Régulier", "Occasionnel"]


class CustomerIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    phone: str = Field(max_length=30)
    email: EmailStr
    total_spent: float = Field(default=0, ge=0, le=999_999_999)
    orders_count: int = Field(default=0, ge=0, le=1_000_000)
    segment: Segment = "Occasionnel"

    @field_validator("full_name")
    @classmethod
    def _name(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 2:
            raise ValueError("Nom invalide.")
        return v

    @field_validator("phone")
    @classmethod
    def _phone(cls, v: str) -> str:
        s = re.sub(r"[\s.\-()]", "", v)
        m = re.fullmatch(r"(?:\+212|00212|0)([5-7]\d{8})", s)
        if not m:
            raise ValueError("Téléphone marocain invalide (ex : +212 661248890).")
        return f"+212 {m.group(1)}"

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        return v.lower()


class CustomerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    full_name: str
    phone: str
    email: str
    total_spent: float
    orders_count: int
    segment: str


class CustomerStats(BaseModel):
    active: int
    new_this_month: int
    return_rate: float