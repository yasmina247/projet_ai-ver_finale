UPDATE products p SET sku = x.product_sku
FROM (SELECT DISTINCT ON (product_id) product_id, product_sku
      FROM inventory_items WHERE product_sku IS NOT NULL
      ORDER BY product_id, id) x
WHERE x.product_id = p.id AND (p.sku IS NULL OR p.sku LIKE 'SKU-%');
UPDATE products SET sku = 'SKU-' || id WHERE sku IS NULL;