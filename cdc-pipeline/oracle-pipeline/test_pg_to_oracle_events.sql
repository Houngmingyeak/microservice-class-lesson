-- ============================================================
-- TEST SCRIPT: PostgreSQL to Oracle CDC Events
-- Execute on postgres-source (source_db)
-- docker exec -i cdc-pg-source psql -U postgres -d source_db < test_pg_to_oracle_events.sql
-- ============================================================

-- 1. INSERT operations
INSERT INTO products (id, name, category, price, stock_qty)
VALUES (201, 'MacBook Pro 16 M3 Max', 'Computers', 3499.00, 15)
ON CONFLICT (id) DO UPDATE SET name = EXCLUDED.name, price = EXCLUDED.price;

INSERT INTO products (id, name, category, price, stock_qty)
VALUES (202, 'Sony WH-1000XM5 Headphones', 'Audio', 399.99, 40)
ON CONFLICT (id) DO UPDATE SET name = EXCLUDED.name, price = EXCLUDED.price;

-- 2. UPDATE operation
UPDATE products
SET price = 3299.00,
    stock_qty = 12,
    updated_at = CURRENT_TIMESTAMP
WHERE id = 201;

-- 3. DELETE operation
INSERT INTO products (id, name, category, price, stock_qty)
VALUES (999, 'Temporary Obsolete Gadget', 'Misc', 19.99, 1)
ON CONFLICT (id) DO NOTHING;

DELETE FROM products WHERE id = 999;
