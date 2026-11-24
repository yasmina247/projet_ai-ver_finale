import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Category = Literal["Mode", "Accessoires", "Maison", "Chaussures"]
Status = Literal["En stock", "Stock faible", "Rupture"]


class ProductIn(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    sku: str = Field(min_length=1, max_length=64)
    category: Category
    price: float = Field(ge=0, le=9_999_999)
    stock: int = Field(ge=0, le=1_000_000)
    status_override: Status | None = None
    image_url: str | None = Field(default=None, max_length=500)

    @field_validator("name", "sku")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Champ obligatoire.")
        return v

    @field_validator("sku")
    @classmethod
    def _sku_upper(cls, v: str) -> str:
        return v.upper()

    @field_validator("image_url")
    @classmethod
    def _img(cls, v: str | None) -> str | None:
        if v and not v.startswith(("https://", "http://", "/uploads/")):
            raise ValueError("URL d'image invalide.")
        return v or None


class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    sku: str
    category: str
    price: float
    stock: int
    status_override: str | None
    image_url: str | None
    status: str
    created_at: datetime