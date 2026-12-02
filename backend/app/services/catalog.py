from datetime import datetime, timedelta

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.clock import ref_date
from app.services.inventory_products_service import _CACHE


def ref() -> datetime:
    return ref_date().to_pydatetime()


def bust_stock_cache() -> None:
    _CACHE["df"] = None


def stocks(db: Session, ids: list[int]) -> dict[int, int]:
    """Même règle que le service d'inventaire : reçu avant ref, moins vendu avant ref."""
    if not ids:
        return {}
    rows = db.execute(text("""
        SELECT product_id,
               COUNT(*) FILTER (WHERE sold_at IS NULL OR sold_at >= :ref) AS stock
        FROM inventory_items
        WHERE created_at < :ref AND product_id = ANY(:ids)
        GROUP BY product_id
    """), {"ref": ref(), "ids": ids}).all()
    return {int(r[0]): int(r[1]) for r in rows}


def status_times(status_db: str, ts: datetime) -> dict:
    """Dates de cycle de vie dérivées du statut (cohérent avec returned_at utilisé par les analyses)."""
    shipped = ts + timedelta(days=1) if status_db in ("Shipped", "Complete", "Returned") else None
    delivered = ts + timedelta(days=3) if status_db in ("Complete", "Returned") else None
    returned = ts + timedelta(days=5) if status_db == "Returned" else None
    return {"sh": shipped, "de": delivered, "re": returned,
            "dd": 2 if delivered else None,
            "ir": returned is not None and returned < ref(),
            "c": status_db == "Cancelled"}