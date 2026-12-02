from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.schemas.crud import ProductIn, ProductList, ProductOut
from app.services.catalog import bust_stock_cache, ref, stocks

router = APIRouter(prefix="/api/products", tags=["Produits"], dependencies=[Depends(get_current_user)])
LOW_STOCK = 12
DUP_SKU = "Cette référence SKU existe déjà."


def _out(r, stock: int) -> dict:
    status = "Rupture" if stock <= 0 else "Stock faible" if stock < LOW_STOCK else "En stock"
    return {"id": r["id"], "name": r["name"], "sku": r["sku"] or "", "category": r["category"] or "",
            "price": float(r["retail_price"] or 0), "stock": stock, "status": status}


def _get(db: Session, pid: int) -> dict:
    r = db.execute(text("SELECT id, name, sku, category, retail_price FROM products WHERE id = :i"),
                   {"i": pid}).mappings().first()
    if not r:
        raise HTTPException(404, "Produit introuvable.")
    return _out(r, stocks(db, [pid]).get(pid, 0))


def _set_stock(db: Session, pid: int, target: int) -> None:
    diff = target - stocks(db, [pid]).get(pid, 0)
    if diff > 0:
        db.execute(text("""
            INSERT INTO inventory_items (product_id, created_at, cost, product_category, product_name,
                   product_brand, product_retail_price, product_department, product_sku,
                   product_distribution_center_id)
            SELECT p.id, :ts, p.cost, p.category, p.name, p.brand, p.retail_price, p.department,
                   p.sku, p.distribution_center_id
            FROM products p, generate_series(1, :n)
            WHERE p.id = :pid"""),
                   {"pid": pid, "ts": ref() - timedelta(days=1), "n": diff})
    elif diff < 0:
        ids = db.scalars(text("""SELECT id FROM inventory_items
                                 WHERE product_id = :pid AND sold_at IS NULL AND created_at < :ref
                                 ORDER BY id DESC LIMIT :n"""),
                         {"pid": pid, "ref": ref(), "n": -diff}).all()
        if len(ids) < -diff:
            raise HTTPException(409, "Impossible de réduire le stock : unités déjà vendues.")
        db.execute(text("DELETE FROM inventory_items WHERE id = ANY(:ids)"), {"ids": list(ids)})


@router.get("/categories", response_model=list[str])
def categories(db: Session = Depends(get_db)):
    return list(db.scalars(text("SELECT DISTINCT category FROM products WHERE category IS NOT NULL ORDER BY 1")).all())


@router.get("", response_model=ProductList)
def list_products(search: str = "", category: str = "", page: int = Query(1, ge=1),
                  page_size: int = Query(15, ge=1, le=100), db: Session = Depends(get_db)):
    where, p = ["TRUE"], {}
    if search.strip():
        where.append("(p.name ILIKE :s OR p.sku ILIKE :s)")
        p["s"] = f"%{search.strip()}%"
    if category:
        where.append("p.category = :c")
        p["c"] = category
    w = " AND ".join(where)
    total = db.scalar(text(f"SELECT COUNT(*) FROM products p WHERE {w}"), p) or 0
    rows = db.execute(text(f"""SELECT p.id, p.name, p.sku, p.category, p.retail_price FROM products p
                               WHERE {w} ORDER BY p.id DESC LIMIT :lim OFFSET :off"""),
                      {**p, "lim": page_size, "off": (page - 1) * page_size}).mappings().all()
    st = stocks(db, [r["id"] for r in rows])
    return {"items": [_out(r, st.get(r["id"], 0)) for r in rows],
            "total": total, "page": page, "page_size": page_size}


@router.post("", response_model=ProductOut, status_code=201)
def create_product(data: ProductIn, db: Session = Depends(get_db)):
    if db.scalar(text("SELECT 1 FROM products WHERE sku = :sku"), {"sku": data.sku}):
        raise HTTPException(409, DUP_SKU)
    pid = db.scalar(text("""INSERT INTO products (name, sku, category, retail_price, cost)
                            VALUES (:name, :sku, :category, :price, :cost) RETURNING id"""),
                    {"name": data.name, "sku": data.sku, "category": data.category,
                     "price": data.price, "cost": round(data.price * 0.6, 2)})
    _set_stock(db, pid, data.stock)
    db.commit()
    bust_stock_cache()
    return _get(db, pid)


@router.put("/{product_id}", response_model=ProductOut)
def update_product(product_id: int, data: ProductIn, db: Session = Depends(get_db)):
    if db.scalar(text("SELECT 1 FROM products WHERE sku = :sku AND id <> :i"), {"sku": data.sku, "i": product_id}):
        raise HTTPException(409, DUP_SKU)
    if not db.execute(text("""UPDATE products SET name = :name, sku = :sku, category = :category,
                              retail_price = :price WHERE id = :i RETURNING id"""),
                      {"name": data.name, "sku": data.sku, "category": data.category,
                       "price": data.price, "i": product_id}).first():
        raise HTTPException(404, "Produit introuvable.")
    db.execute(text("""UPDATE inventory_items SET product_name = :name, product_sku = :sku,
                    product_category = :category, product_retail_price = :price
                    WHERE product_id = :i"""),
            {"name": data.name, "sku": data.sku, "category": data.category,
            "price": data.price, "i": product_id})
    _set_stock(db, product_id, data.stock)
    db.commit()
    bust_stock_cache()
    return _get(db, product_id)


@router.delete("/{product_id}", status_code=204)
def delete_product(product_id: int, db: Session = Depends(get_db)):
    if db.scalar(text("SELECT 1 FROM order_items WHERE product_id = :i LIMIT 1"), {"i": product_id}):
        raise HTTPException(409, "Ce produit est lié à des commandes : suppression impossible.")
    db.execute(text("DELETE FROM inventory_items WHERE product_id = :i"), {"i": product_id})
    if not db.execute(text("DELETE FROM products WHERE id = :i RETURNING id"), {"i": product_id}).first():
        raise HTTPException(404, "Produit introuvable.")
    db.commit()
    bust_stock_cache()
    return Response(status_code=204)