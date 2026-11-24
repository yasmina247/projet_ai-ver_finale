import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.db.session import get_db
from app.models import Product, User
from app.schemas.product import ProductIn, ProductOut

router = APIRouter(prefix="/api/products", tags=["products"])

MAX_IMAGE_BYTES = 2 * 1024 * 1024
DUP_SKU = "Cette référence SKU existe déjà."


def _image_ext(data: bytes) -> str | None:
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def _get_owned(db: Session, user: User, product_id: uuid.UUID) -> Product:
    p = db.scalar(select(Product).where(Product.id == product_id, Product.user_id == user.id))
    if not p:
        raise HTTPException(404, "Produit introuvable.")
    return p


@router.get("", response_model=list[ProductOut])
def list_products(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.scalars(
        select(Product).where(Product.user_id == user.id).order_by(Product.created_at.desc())
    ).all()


@router.post("", response_model=ProductOut, status_code=201)
def create_product(data: ProductIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    p = Product(user_id=user.id, **data.model_dump())
    db.add(p)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, DUP_SKU)
    db.refresh(p)
    return p


@router.put("/{product_id}", response_model=ProductOut)
def update_product(
    product_id: uuid.UUID, data: ProductIn,
    user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    p = _get_owned(db, user, product_id)
    for k, v in data.model_dump().items():
        setattr(p, k, v)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, DUP_SKU)
    db.refresh(p)
    return p


@router.delete("/{product_id}", status_code=204)
def delete_product(product_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.delete(_get_owned(db, user, product_id))
    db.commit()
    return Response(status_code=204)


@router.post("/upload-image")
async def upload_image(file: UploadFile = File(...), user: User = Depends(get_current_user)):
    data = await file.read(MAX_IMAGE_BYTES + 1)
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(413, "Image trop lourde (2 Mo max).")
    ext = _image_ext(data)
    if not ext:
        raise HTTPException(415, "Format non supporté (JPG, PNG ou WEBP).")
    folder = Path(settings.UPLOAD_DIR) / "products"
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{uuid.uuid4().hex}.{ext}"
    (folder / name).write_bytes(data)
    return {"url": f"/uploads/products/{name}"}