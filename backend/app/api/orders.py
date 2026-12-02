import re
from datetime import datetime, time, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.schemas.crud import OrderIn, OrderList, OrderOut, OrderStats
from app.services.catalog import bust_stock_cache, ref, status_times

router = APIRouter(prefix="/api/orders", tags=["Commandes"], dependencies=[Depends(get_current_user)])

TO_DB = {"En attente": "Processing", "Expédiée": "Shipped", "Livrée": "Complete",
         "Annulée": "Cancelled", "Retournée": "Returned"}
TO_UI = {v: k for k, v in TO_DB.items()}

LIST_SQL = """
SELECT o.order_id, o.user_id, o.status, o.created_at::date AS d,
       CONCAT_WS(' ', c.first_name, c.last_name) AS customer,
       t.total, t.n_items, t.n_products, t.product_id, t.product_name
FROM orders o
LEFT JOIN customers c ON c.id = o.user_id
LEFT JOIN LATERAL (
    SELECT COALESCE(SUM(oi.sale_price), 0) AS total, COUNT(*) AS n_items,
           COUNT(DISTINCT oi.product_id) AS n_products,
           MIN(oi.product_id) AS product_id, MIN(p.name) AS product_name
    FROM order_items oi LEFT JOIN products p ON p.id = oi.product_id
    WHERE oi.order_id = o.order_id) t ON TRUE
WHERE {where}
ORDER BY o.created_at DESC, o.order_id DESC
LIMIT :lim OFFSET :off
"""


def _out(r) -> dict:
    k, n = r["n_products"] or 0, r["n_items"] or 0
    name = r["product_name"] or "—"
    desc = name + (f" +{k - 1} autre(s)" if k > 1 else f" ×{n}" if n > 1 else "")
    return {"id": r["order_id"], "reference": f"#SS-{r['order_id']}", "customer_id": r["user_id"],
            "customer_name": r["customer"] or "Client supprimé", "description": desc,
            "order_date": r["d"], "total": float(r["total"] or 0),
            "status": TO_UI.get(r["status"], r["status"]), "product_id": r["product_id"], "quantity": n}


def _get(db: Session, oid: int) -> dict:
    r = db.execute(text(LIST_SQL.format(where="o.order_id = :oid")),
                   {"oid": oid, "lim": 1, "off": 0}).mappings().first()
    if not r:
        raise HTTPException(404, "Commande introuvable.")
    return _out(r)


@router.get("/stats", response_model=OrderStats)
def stats(db: Session = Depends(get_db)):
    by = dict(db.execute(text("SELECT status, COUNT(*) FROM orders GROUP BY status")).all())
    done = db.scalar(text("SELECT COUNT(*) FROM orders WHERE status = 'Complete' AND created_at >= :s"),
                     {"s": ref() - timedelta(days=30)}) or 0
    return {"to_process": int(by.get("Processing", 0)), "shipping": int(by.get("Shipped", 0)),
            "delivered_30d": int(done)}


@router.get("", response_model=OrderList)
def list_orders(search: str = "", status: str = "", page: int = Query(1, ge=1),
                page_size: int = Query(15, ge=1, le=100), db: Session = Depends(get_db)):
    where, p = ["TRUE"], {}
    if search.strip():
        num = re.sub(r"^(#|ss-)+", "", search.strip(), flags=re.I)
        where.append("(CAST(o.order_id AS TEXT) LIKE :n OR CONCAT_WS(' ', c.first_name, c.last_name) ILIKE :s)")
        p.update(n=f"{num}%", s=f"%{search.strip()}%")
    if status in TO_DB:
        where.append("o.status = :st")
        p["st"] = TO_DB[status]
    w = " AND ".join(where)
    total = db.scalar(text(f"""SELECT COUNT(*) FROM orders o LEFT JOIN customers c ON c.id = o.user_id
                               WHERE {w}"""), p) or 0
    rows = db.execute(text(LIST_SQL.format(where=w)),
                      {**p, "lim": page_size, "off": (page - 1) * page_size}).mappings().all()
    return {"items": [_out(r) for r in rows], "total": total, "page": page, "page_size": page_size}


@router.post("", response_model=OrderOut, status_code=201)
def create_order(data: OrderIn, db: Session = Depends(get_db)):
    if not data.product_id:
        raise HTTPException(422, "Produit requis.")
    if not db.scalar(text("SELECT 1 FROM customers WHERE id = :i"), {"i": data.customer_id}):
        raise HTTPException(404, "Client introuvable.")
    price = db.scalar(text("SELECT retail_price FROM products WHERE id = :i"), {"i": data.product_id})
    if price is None:
        raise HTTPException(404, "Produit introuvable.")
    inv = list(db.scalars(text("""SELECT id FROM inventory_items WHERE product_id = :p AND sold_at IS NULL
                                  ORDER BY id LIMIT :n FOR UPDATE SKIP LOCKED"""),
                          {"p": data.product_id, "n": data.quantity}).all())
    if len(inv) < data.quantity:
        raise HTTPException(409, f"Stock insuffisant ({len(inv)} disponible(s)).")
    ts, st = datetime.combine(data.order_date, time(12)), TO_DB[data.status]
    t = status_times(st, ts)
    oid = db.scalar(text("""
        INSERT INTO orders (user_id, status, created_at, gender, num_of_item, is_cancelled,
                            shipped_at, delivered_at, returned_at)
        VALUES (:u, :s, :t, (SELECT gender FROM customers WHERE id = :u), :n, CAST(:c AS integer),
                CAST(:sh AS timestamp), CAST(:de AS timestamp), CAST(:re AS timestamp))
        RETURNING order_id"""),
        {"u": data.customer_id, "s": st, "t": ts, "n": data.quantity, **t})
    db.execute(text("""
        INSERT INTO order_items (order_id, user_id, product_id, inventory_item_id, status, created_at,
                                 sale_price, shipped_at, delivered_at, returned_at, delivery_days,
                                 is_returned_at_cutoff)
        SELECT :o, :u, :p, x, :s, :t, :price, CAST(:sh AS timestamp), CAST(:de AS timestamp),
               CAST(:re AS timestamp), CAST(:dd AS numeric), CAST(:ir AS integer)
        FROM unnest(CAST(:inv AS bigint[])) AS x"""),
        {"o": oid, "u": data.customer_id, "p": data.product_id, "s": st, "t": ts,
         "price": price, "inv": inv, **t})
    db.execute(text("UPDATE inventory_items SET sold_at = :t WHERE id = ANY(:inv)"), {"t": ts, "inv": inv})
    db.commit()
    bust_stock_cache()
    return _get(db, oid)


@router.put("/{order_id}", response_model=OrderOut)
def update_order(order_id: int, data: OrderIn, db: Session = Depends(get_db)):
    """Seuls client, date et statut sont modifiables (produit et quantité figés)."""
    cur = db.scalar(text("SELECT created_at FROM orders WHERE order_id = :o"), {"o": order_id})
    if cur is None:
        raise HTTPException(404, "Commande introuvable.")
    cur = cur.replace(tzinfo=None)
    ts = cur if cur.date() == data.order_date else datetime.combine(data.order_date, time(12))
    st = TO_DB[data.status]
    p = {"u": data.customer_id, "s": st, "t": ts, "o": order_id, **status_times(st, ts)}
    db.execute(text("""
        UPDATE orders SET user_id = :u, status = :s, created_at = :t, is_cancelled = CAST(:c AS integer),
               gender = (SELECT gender FROM customers WHERE id = :u),
               shipped_at = CAST(:sh AS timestamp), delivered_at = CAST(:de AS timestamp),
               returned_at = CAST(:re AS timestamp)
        WHERE order_id = :o"""), p)
    db.execute(text("""
        UPDATE order_items SET user_id = :u, status = :s, created_at = :t,
               shipped_at = CAST(:sh AS timestamp), delivered_at = CAST(:de AS timestamp),
               returned_at = CAST(:re AS timestamp), delivery_days = CAST(:dd AS numeric),
               is_returned_at_cutoff = CAST(:ir AS integer)
        WHERE order_id = :o"""), p)
    db.execute(text("""UPDATE inventory_items SET sold_at = :t WHERE id IN
                       (SELECT inventory_item_id FROM order_items WHERE order_id = :o)"""), p)
    db.commit()
    bust_stock_cache()
    return _get(db, order_id)


@router.delete("/{order_id}", status_code=204)
def delete_order(order_id: int, db: Session = Depends(get_db)):
    db.execute(text("""UPDATE inventory_items SET sold_at = NULL WHERE id IN
                       (SELECT inventory_item_id FROM order_items WHERE order_id = :o)"""), {"o": order_id})
    db.execute(text("DELETE FROM order_items WHERE order_id = :o"), {"o": order_id})
    if not db.execute(text("DELETE FROM orders WHERE order_id = :o RETURNING order_id"), {"o": order_id}).first():
        raise HTTPException(404, "Commande introuvable.")
    db.commit()
    bust_stock_cache()
    return Response(status_code=204)