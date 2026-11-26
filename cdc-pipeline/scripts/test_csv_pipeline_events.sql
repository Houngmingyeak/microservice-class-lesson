-- ============================================================
-- Test CDC events on Source PostgreSQL (Pipeline 2)
-- Run against cdc-pg-source (port 5433)
-- ============================================================

-- Connect: psql -h localhost -p 5433 -U postgres -d source_db

-- 1. Test INSERT (adds new product — Debezium captures as 'c' event)
INSERT INTO products (id, name, category, price, stock_qty)
VALUES (20, 'Google Pixel 9 Pro', 'Phone', 999.99, 85);

-- 2. Test UPDATE (updates existing — Debezium captures as 'u' event)
UPDATE products SET price = 2199.99, stock_qty = 42 WHERE id = 1;

-- 3. Test DELETE (removes record — Debezium captures as 'd' event)
DELETE FROM products WHERE id = 10;

-- Verify current state
SELECT * FROM products ORDER BY id;
