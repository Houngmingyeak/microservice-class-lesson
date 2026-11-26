-- ============================================================
-- PIPELINE 2: Source PostgreSQL — CSV Ingestion Source Database
-- This DB receives CSV data imports, then Debezium captures
-- changes via WAL (logical replication) and streams to Kafka.
-- ============================================================

-- Enable pgoutput plugin (default in PG 16, just ensure schema exists)

-- Products table (to demonstrate one-to-many later)
CREATE TABLE IF NOT EXISTS products (
    id SERIAL PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    category VARCHAR(100),
    price NUMERIC(12, 2) NOT NULL DEFAULT 0.00,
    stock_qty INT NOT NULL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create a publication for Debezium to track all changes
-- (Debezium uses this for logical decoding)
CREATE PUBLICATION dbz_publication FOR ALL TABLES;
