-- ============================================================
-- TEST SCRIPT: PostgreSQL to Iceberg Lakehouse CDC Events
-- Execute on postgres-source (source_db)
-- docker exec -i cdc-pg-source psql -U postgres -d source_db < test_iceberg_cdc_events.sql
-- ============================================================

-- 1. INSERT new lakehouse products
INSERT INTO products (id, name, category, price, stock_qty)
VALUES (301, '4K Ultra-Wide Curved Monitor 34-inch', 'Displays', 799.50, 10)
ON CONFLICT (id) DO UPDATE SET name = EXCLUDED.name, price = EXCLUDED.price;

INSERT INTO products (id, name, category, price, stock_qty)
VALUES (302, 'Thunderbolt 4 Docking Station', 'Accessories', 249.00, 25)
ON CONFLICT (id) DO UPDATE SET name = EXCLUDED.name, price = EXCLUDED.price;

-- 2. UPDATE existing record
UPDATE products
SET price = 749.00,
    stock_qty = 8,
    updated_at = CURRENT_TIMESTAMP
WHERE id = 301;

-- 3. DELETE operation
INSERT INTO products (id, name, category, price, stock_qty)
VALUES (998, 'Defective Monitor Arm', 'Displays', 49.99, 1)
ON CONFLICT (id) DO NOTHING;

DELETE FROM products WHERE id = 998;
