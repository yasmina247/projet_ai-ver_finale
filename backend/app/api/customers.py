import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import Customer, User
from app.schemas.customer import CustomerIn, CustomerOut, CustomerStats

router = APIRouter(prefix="/api/customers", tags=["customers"])


def _dup_message(exc: IntegrityError) -> str:
    return "Ce téléphone existe déjà." if "uq_customers_user_phone" in str(exc.orig) else "Cet e-mail existe déjà."


def _get_owned(db: Session, user: User, customer_id: uuid.UUID) -> Customer:
    c = db.scalar(select(Customer).where(Customer.id == customer_id, Customer.user_id == user.id))
    if not c:
        raise HTTPException(404, "Client introuvable.")
    return c


@router.get("", response_model=list[CustomerOut])
def list_customers(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.scalars(
        select(Customer).where(Customer.user_id == user.id).order_by(Customer.created_at.desc())
    ).all()


@router.get("/stats", response_model=CustomerStats)
def customer_stats(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    month_start = datetime(now.year, now.month, 1, tzinfo=timezone.utc)

    def count(*conds) -> int:
        return db.scalar(select(func.count()).select_from(Customer).where(Customer.user_id == user.id, *conds)) or 0

    total = count()
    returning = count(Customer.orders_count >= 2)
    return CustomerStats(
        active=total,
        new_this_month=count(Customer.created_at >= month_start),
        return_rate=round(returning / total * 100, 1) if total else 0.0,
    )


@router.post("", response_model=CustomerOut, status_code=201)
def create_customer(data: CustomerIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c = Customer(user_id=user.id, **data.model_dump())
    db.add(c)
    try:
        db.commit()
    except IntegrityError as e:
        db.rollback()
        raise HTTPException(409, _dup_message(e))
    db.refresh(c)
    return c


@router.put("/{customer_id}", response_model=CustomerOut)
def update_customer(
    customer_id: uuid.UUID, data: CustomerIn,
    user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    c = _get_owned(db, user, customer_id)
    for k, v in data.model_dump().items():
        setattr(c, k, v)
    try:
        db.commit()
    except IntegrityError as e:
        db.rollback()
        raise HTTPException(409, _dup_message(e))
    db.refresh(c)
    return c


@router.delete("/{customer_id}", status_code=204)
def delete_customer(customer_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.delete(_get_owned(db, user, customer_id))
    db.commit()
    return Response(status_code=204)