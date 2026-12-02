from datetime import timedelta
from app.services.segmentation_service import NEW, segments_for
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.schemas.crud import CustomerIn, CustomerList, CustomerOut, CustomerStats
from app.services.catalog import ref

router = APIRouter(prefix="/api/customers", tags=["Clients"], dependencies=[Depends(get_current_user)])
NAME = "CONCAT_WS(' ', c.first_name, c.last_name)"


def _enrich(db: Session, rows) -> list[dict]:
    ids = [r["id"] for r in rows]
    agg = {}
    if ids:
        agg = {int(r[0]): (int(r[1]), float(r[2])) for r in db.execute(text("""
            SELECT o.user_id, COUNT(DISTINCT o.order_id), COALESCE(SUM(oi.sale_price), 0)
            FROM orders o JOIN order_items oi ON oi.order_id = o.order_id
            WHERE o.user_id = ANY(:ids) AND oi.status <> 'Cancelled'
            GROUP BY o.user_id"""), {"ids": ids}).all()}
    seg = segments_for(db, ids)
    out = []
    for r in rows:
        n, total = agg.get(r["id"], (0, 0.0))
        out.append({"id": r["id"], "full_name": r["full_name"] or "", "phone": r["phone"], "email": r["email"],
                    "total_spent": round(total, 2), "orders_count": n,
                    "segment": seg.get(r["id"], NEW)})
    return out


def _get(db: Session, cid: int) -> dict:
    r = db.execute(text(f"""SELECT c.id, {NAME} AS full_name, c.email, c.phone
                            FROM customers c WHERE c.id = :i"""), {"i": cid}).mappings().first()
    if not r:
        raise HTTPException(404, "Client introuvable.")
    return _enrich(db, [r])[0]


def _check_dups(db: Session, data: CustomerIn, exclude: int = 0) -> None:
    if db.scalar(text("SELECT 1 FROM customers WHERE lower(email) = :e AND id <> :x"),
                 {"e": data.email, "x": exclude}):
        raise HTTPException(409, "Cet e-mail existe déjà.")
    if data.phone and db.scalar(text("SELECT 1 FROM customers WHERE phone = :p AND id <> :x"),
                                {"p": data.phone, "x": exclude}):
        raise HTTPException(409, "Ce téléphone existe déjà.")


def _split(name: str) -> tuple[str, str]:
    first, _, last = name.partition(" ")
    return first, last


@router.get("/stats", response_model=CustomerStats)
def stats(db: Session = Depends(get_db)):
    r, since = ref(), ref() - timedelta(days=30)
    p = {"ref": r, "since": since}
    active = db.scalar(text("""SELECT COUNT(DISTINCT user_id) FROM orders
                               WHERE created_at >= :since AND created_at < :ref"""), p) or 0
    new = db.scalar(text("SELECT COUNT(*) FROM customers WHERE created_at >= :since"), p) or 0
    buyers = db.scalar(text("SELECT COUNT(DISTINCT user_id) FROM orders")) or 0
    back = db.scalar(text("SELECT COUNT(*) FROM (SELECT 1 FROM orders GROUP BY user_id HAVING COUNT(*) >= 2) t")) or 0
    return {"active": active, "new_this_month": new,
            "return_rate": round(back / buyers * 100, 1) if buyers else 0.0}


@router.get("", response_model=CustomerList)
def list_customers(search: str = "", page: int = Query(1, ge=1),
                   page_size: int = Query(15, ge=1, le=100), db: Session = Depends(get_db)):
    where, p = "TRUE", {}
    if search.strip():
        where = f"({NAME} ILIKE :s OR c.email ILIKE :s)"
        p["s"] = f"%{search.strip()}%"
    total = db.scalar(text(f"SELECT COUNT(*) FROM customers c WHERE {where}"), p) or 0
    rows = db.execute(text(f"""SELECT c.id, {NAME} AS full_name, c.email, c.phone FROM customers c
                               WHERE {where} ORDER BY c.id DESC LIMIT :lim OFFSET :off"""),
                      {**p, "lim": page_size, "off": (page - 1) * page_size}).mappings().all()
    return {"items": _enrich(db, rows), "total": total, "page": page, "page_size": page_size}


@router.post("", response_model=CustomerOut, status_code=201)
def create_customer(data: CustomerIn, db: Session = Depends(get_db)):
    _check_dups(db, data)
    first, last = _split(data.full_name)
    p = {**data.model_dump(exclude={"full_name"}), "f": first, "l": last}
    cid = db.scalar(text("""
        INSERT INTO customers (first_name, last_name, email, phone, age, gender, city, state, country,
                               street_address, postal_code, traffic_source, created_at)
        VALUES (:f, :l, :email, :phone, :age, :gender, :city, :state, :country,
                :street_address, :postal_code, 'Dashboard', now())
        RETURNING id"""), p)
    db.commit()
    return _get(db, cid)


@router.put("/{customer_id}", response_model=CustomerOut)
def update_customer(customer_id: int, data: CustomerIn, db: Session = Depends(get_db)):
    _check_dups(db, data, customer_id)
    first, last = _split(data.full_name)
    p = {**data.model_dump(exclude={"full_name"}), "f": first, "l": last, "i": customer_id}
    if not db.execute(text("""
        UPDATE customers SET first_name = :f, last_name = :l, email = :email, phone = :phone,
               age = COALESCE(:age, age), gender = COALESCE(:gender, gender),
               city = COALESCE(:city, city), state = COALESCE(:state, state),
               country = COALESCE(:country, country),
               street_address = COALESCE(:street_address, street_address),
               postal_code = COALESCE(:postal_code, postal_code)
        WHERE id = :i RETURNING id"""), p).first():
        raise HTTPException(404, "Client introuvable.")
    db.commit()
    return _get(db, customer_id)


@router.delete("/{customer_id}", status_code=204)
def delete_customer(customer_id: int, db: Session = Depends(get_db)):
    if db.scalar(text("SELECT 1 FROM orders WHERE user_id = :i LIMIT 1"), {"i": customer_id}):
        raise HTTPException(409, "Ce client a des commandes : suppression impossible.")
    if not db.execute(text("DELETE FROM customers WHERE id = :i RETURNING id"), {"i": customer_id}).first():
        raise HTTPException(404, "Client introuvable.")
    db.commit()
    return Response(status_code=204)