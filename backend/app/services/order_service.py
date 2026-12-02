from datetime import timedelta

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.services.catalog import bust_stock_cache, ref, status_times


class OrderError(Exception):
    pass


def place_order(db: Session, customer_id: int, product_id: int, qty: int, source: str = "whatsapp"):
    """Crée une commande « En attente » et réserve le stock. Retourne (order_id, total)."""
    price = db.scalar(text("SELECT retail_price FROM products WHERE id = :i"), {"i": product_id})
    if price is None:
        raise OrderError("Produit introuvable.")
    inv = list(db.scalars(text("""SELECT id FROM inventory_items WHERE product_id = :p AND sold_at IS NULL
                                  ORDER BY id LIMIT :n FOR UPDATE SKIP LOCKED"""),
                          {"p": product_id, "n": qty}).all())
    if len(inv) < qty:
        raise OrderError(f"Stock insuffisant ({len(inv)} disponible(s)).")
    ts, st = ref() - timedelta(hours=12), "Processing"
    t = status_times(st, ts)
    oid = db.scalar(text("""
        INSERT INTO orders (user_id, status, created_at, gender, num_of_item, is_cancelled,
                            shipped_at, delivered_at, returned_at, source)
        VALUES (:u, :s, :t, (SELECT gender FROM customers WHERE id = :u), :n, CAST(:c AS integer),
                CAST(:sh AS timestamp), CAST(:de AS timestamp), CAST(:re AS timestamp), :src)
        RETURNING order_id"""),
        {"u": customer_id, "s": st, "t": ts, "n": qty, "src": source, **t})
    db.execute(text("""
        INSERT INTO order_items (order_id, user_id, product_id, inventory_item_id, status, created_at,
                                 sale_price, shipped_at, delivered_at, returned_at, delivery_days,
                                 is_returned_at_cutoff)
        SELECT :o, :u, :p, x, :s, :t, :price, CAST(:sh AS timestamp), CAST(:de AS timestamp),
               CAST(:re AS timestamp), CAST(:dd AS numeric), CAST(:ir AS integer)
        FROM unnest(CAST(:inv AS bigint[])) AS x"""),
        {"o": oid, "u": customer_id, "p": product_id, "s": st, "t": ts,
         "price": price, "inv": inv, **t})
    db.execute(text("UPDATE inventory_items SET sold_at = :t WHERE id = ANY(:inv)"), {"t": ts, "inv": inv})
    db.commit()
    bust_stock_cache()
    return oid, float(price) * qty