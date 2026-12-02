import re
from datetime import date
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

Status = Literal["En attente", "Expédiée", "Livrée", "Annulée", "Retournée"]


class ProductIn(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    sku: str = Field(min_length=1, max_length=64)
    category: str = Field(min_length=1, max_length=80)
    price: float = Field(ge=0, le=9_999_999)
    stock: int = Field(ge=0, le=1_000_000)

    @field_validator("name", "category")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Champ obligatoire.")
        return v

    @field_validator("sku")
    @classmethod
    def _sku(cls, v: str) -> str:
        v = v.strip().upper()
        if not v:
            raise ValueError("Champ obligatoire.")
        return v


class ProductOut(BaseModel):
    id: int
    name: str
    sku: str
    category: str
    price: float
    stock: int
    status: str


class ProductList(BaseModel):
    items: list[ProductOut]
    total: int
    page: int
    page_size: int


class CustomerIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    phone: str | None = Field(default=None, max_length=30)
    email: EmailStr
    age: int | None = Field(default=None, ge=10, le=110)
    gender: Literal["M", "F"] | None = None
    city: str | None = Field(default=None, max_length=80)
    state: str | None = Field(default=None, max_length=80)
    country: str | None = Field(default=None, max_length=80)
    street_address: str | None = Field(default=None, max_length=200)
    postal_code: str | None = Field(default=None, max_length=20)

    @field_validator("full_name")
    @classmethod
    def _name(cls, v: str) -> str:
        v = " ".join(v.split())
        if len(v) < 2:
            raise ValueError("Nom invalide.")
        return v

    @field_validator("phone")
    @classmethod
    def _phone(cls, v: str | None) -> str | None:
        if not v or not v.strip():
            return None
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
    id: int
    full_name: str
    phone: str | None
    email: str | None
    total_spent: float
    orders_count: int
    segment: str


class CustomerList(BaseModel):
    items: list[CustomerOut]
    total: int
    page: int
    page_size: int


class CustomerStats(BaseModel):
    active: int
    new_this_month: int
    return_rate: float


class OrderIn(BaseModel):
    customer_id: int
    product_id: int | None = None      # requis à la création
    quantity: int = Field(default=1, ge=1, le=100)
    order_date: date
    status: Status = "En attente"


class OrderOut(BaseModel):
    id: int
    reference: str
    customer_id: int | None
    customer_name: str
    description: str
    order_date: date
    total: float
    status: str
    product_id: int | None
    quantity: int


class OrderList(BaseModel):
    items: list[OrderOut]
    total: int
    page: int
    page_size: int


class OrderStats(BaseModel):
    to_process: int
    shipping: int
    delivered_30d: int