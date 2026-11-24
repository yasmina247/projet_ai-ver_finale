import uuid
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import Order, User
from app.schemas.order import OrderIn, OrderOut, OrderStats

router = APIRouter(prefix="/api/orders", tags=["orders"])
DUP_REF = "Cet ID de commande existe déjà."


def _get_owned(db: Session, user: User, order_id: uuid.UUID) -> Order:
    o = db.scalar(select(Order).where(Order.id == order_id, Order.user_id == user.id))
    if not o:
        raise HTTPException(404, "Commande introuvable.")
    return o


@router.get("", response_model=list[OrderOut])
def list_orders(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.scalars(
        select(Order).where(Order.user_id == user.id).order_by(Order.order_date.desc(), Order.created_at.desc())
    ).all()


@router.get("/stats", response_model=OrderStats)
def order_stats(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    month_start = date.today().replace(day=1)

    def count(*conds) -> int:
        return db.scalar(select(func.count()).select_from(Order).where(Order.user_id == user.id, *conds)) or 0

    return OrderStats(
        to_process=count(Order.status.in_(["En attente", "À préparer"])),
        shipping=count(Order.status == "Expédiée"),
        delivered_this_month=count(Order.status == "Livrée", Order.order_date >= month_start),
    )


@router.post("", response_model=OrderOut, status_code=201)
def create_order(data: OrderIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    o = Order(user_id=user.id, **data.model_dump())
    db.add(o)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, DUP_REF)
    db.refresh(o)
    return o


@router.put("/{order_id}", response_model=OrderOut)
def update_order(
    order_id: uuid.UUID, data: OrderIn,
    user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    o = _get_owned(db, user, order_id)
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(o, k, v)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, DUP_REF)
    db.refresh(o)
    return o


@router.delete("/{order_id}", status_code=204)
def delete_order(order_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.delete(_get_owned(db, user, order_id))
    db.commit()
    return Response(status_code=204)