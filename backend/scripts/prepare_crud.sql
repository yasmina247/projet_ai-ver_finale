ALTER TABLE products  ADD COLUMN IF NOT EXISTS sku VARCHAR(64);
ALTER TABLE customers ADD COLUMN IF NOT EXISTS phone VARCHAR(20);
UPDATE products SET sku = 'SKU-' || id WHERE sku IS NULL;
CREATE INDEX IF NOT EXISTS ix_products_sku ON products(sku);

-- Les tables importées par to_sql n'ont pas d'auto-incrément : on ajoute des séquences
DO $$
DECLARE t record;
BEGIN
  FOR t IN SELECT * FROM (VALUES ('products','id'),('customers','id'),('orders','order_id'),
                                 ('order_items','id'),('inventory_items','id')) AS v(tbl,col) LOOP
    EXECUTE format('CREATE SEQUENCE IF NOT EXISTS %I', t.tbl||'_'||t.col||'_seq');
    EXECUTE format('SELECT setval(%L, (SELECT COALESCE(MAX(%I),0)+1 FROM %I), false)',
                   t.tbl||'_'||t.col||'_seq', t.col, t.tbl);
    EXECUTE format('ALTER TABLE %I ALTER COLUMN %I SET DEFAULT nextval(%L)',
                   t.tbl, t.col, t.tbl||'_'||t.col||'_seq');
  END LOOP;
END $$;

ALTER TABLE orders ADD COLUMN IF NOT EXISTS source VARCHAR(20);