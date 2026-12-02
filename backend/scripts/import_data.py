import sys
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine, text

from app.core.config import settings

DATA_DIR = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(r"C:\Users\A\Downloads\The_look\data\clean")
FILES = {
    "customers": "users.parquet",
    "products": "products.parquet",
    "orders": "orders_train.parquet",
    "order_items": "order_items_train.parquet",
    "inventory_items": "inventory_items.parquet",
}

POST_SQL = """
ALTER TABLE products        ADD PRIMARY KEY (id);
ALTER TABLE customers       ADD PRIMARY KEY (id);
ALTER TABLE orders          ADD PRIMARY KEY (order_id);
ALTER TABLE order_items     ADD PRIMARY KEY (id);
ALTER TABLE inventory_items ADD PRIMARY KEY (id);
CREATE INDEX IF NOT EXISTS ix_orders_created   ON orders(created_at);
CREATE INDEX IF NOT EXISTS ix_orders_user      ON orders(user_id);
CREATE INDEX IF NOT EXISTS ix_oi_order         ON order_items(order_id);
CREATE INDEX IF NOT EXISTS ix_oi_product       ON order_items(product_id);
CREATE INDEX IF NOT EXISTS ix_inv_product      ON inventory_items(product_id);

CREATE TABLE IF NOT EXISTS shop_settings (
    id SERIAL PRIMARY KEY,
    store_name VARCHAR(120) NOT NULL DEFAULT 'Ma boutique',
    currency VARCHAR(10) NOT NULL DEFAULT 'EURO',
    stock_critical_threshold INTEGER NOT NULL DEFAULT 30,
    enable_whatsapp BOOLEAN NOT NULL DEFAULT TRUE,
    sector VARCHAR(80) NOT NULL DEFAULT 'Prêt-à-porter & Mode',
    city VARCHAR(80) NOT NULL DEFAULT '',
    address VARCHAR(255) NOT NULL DEFAULT '',
    shipping_fee NUMERIC(10,2) NOT NULL DEFAULT 0,
    whatsapp_number VARCHAR(30) NOT NULL DEFAULT '',
    whatsapp_tone VARCHAR(80) NOT NULL DEFAULT 'Chaleureux & accueillant (recommandé)',
    welcome_message TEXT NOT NULL DEFAULT 'Bonjour ! Bienvenue dans notre boutique. Comment puis-je vous aider aujourd’hui ?',
    notify_stock BOOLEAN NOT NULL DEFAULT TRUE,
    notify_orders BOOLEAN NOT NULL DEFAULT TRUE,
    notify_weekly_report BOOLEAN NOT NULL DEFAULT TRUE,
    notify_sms BOOLEAN NOT NULL DEFAULT FALSE
);
INSERT INTO shop_settings (store_name)
SELECT 'Ma boutique' WHERE NOT EXISTS (SELECT 1 FROM shop_settings);
"""

engine = create_engine(settings.DATABASE_URL)
for table, fname in FILES.items():
    f = DATA_DIR / fname
    if not f.exists():
        raise SystemExit(f"Fichier introuvable : {f}")
    df = pd.read_parquet(f)
    print(f"{fname} -> {table} ({len(df)} lignes)...")
    df.to_sql(table, engine, if_exists="replace", index=False, chunksize=50_000)

with engine.begin() as conn:
    conn.execute(text(POST_SQL))
print("Import terminé.")