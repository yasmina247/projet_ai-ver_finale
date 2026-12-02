import logging
from functools import lru_cache

import pandas as pd
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.services.catalog import ref
from app.services.ml_loader import ARTIFACTS_DIR, get_model

log = logging.getLogger(__name__)
NEW = "Nouveau"


@lru_cache(maxsize=1)
def segment_names() -> dict[int, str]:
    """Nom de chaque cluster, déduit du montant moyen (faible -> Occasionnel, élevé -> Fidèle)."""
    df = pd.read_parquet(ARTIFACTS_DIR / "customer_segmentation" / "segments.parquet")
    order = df.groupby("segment")["monetary"].mean().sort_values().index.tolist()
    names = {}
    for i, s in enumerate(order):
        names[int(s)] = "Occasionnel" if i == 0 else "Fidèle" if i == len(order) - 1 else "Régulier"
    return names


def _rfm(db: Session, ids: list[int]) -> pd.DataFrame:
    r = ref()
    rows = db.execute(text("""
        SELECT o.user_id, MAX(o.created_at) AS last_order, COUNT(DISTINCT o.order_id) AS frequency,
               SUM(oi.sale_price) AS monetary, COUNT(*) AS n_items, MAX(c.age) AS age
        FROM orders o
        JOIN order_items oi ON oi.order_id = o.order_id
        LEFT JOIN customers c ON c.id = o.user_id
        WHERE o.user_id = ANY(:ids) AND o.created_at < :ref
          AND oi.status <> 'Cancelled'
          AND NOT (oi.returned_at IS NOT NULL AND oi.returned_at < :ref)
        GROUP BY o.user_id"""), {"ids": ids, "ref": r}).all()
    df = pd.DataFrame(rows, columns=["user_id", "last_order", "frequency", "monetary", "n_items", "age"])
    if df.empty:
        return df

    def days(ts):
        ts = pd.Timestamp(ts)
        ts = ts.tz_localize(None) if ts.tzinfo else ts
        return (r - ts).days

    df["recency"] = df["last_order"].map(days)
    for c in ("frequency", "monetary", "n_items", "age"):
        df[c] = df[c].astype(float)
    df["avg_basket"] = df["monetary"] / df["frequency"]
    return df.set_index("user_id")


def raw_segments(db: Session, ids: list[int]) -> dict[int, int]:
    if not ids:
        return {}
    df = _rfm(db, ids)
    if df.empty:
        return {}
    mdl = get_model("segmentation")
    X = mdl["imputer"].transform(df[mdl["features"]].copy())
    X = mdl["outlier"].transform(X)
    X = mdl["scaler"].transform(X)
    labels = mdl["model"].predict(X)
    return {int(uid): int(lab) for uid, lab in zip(df.index, labels)}


def segments_for(db: Session, ids: list[int]) -> dict[int, str]:
    try:
        names = segment_names()
        return {uid: names.get(lab, f"Segment {lab}") for uid, lab in raw_segments(db, ids).items()}
    except Exception:
        log.exception("Segmentation indisponible")
        return {}