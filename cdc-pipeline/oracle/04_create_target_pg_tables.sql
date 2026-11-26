-- ============================================================
-- ORACLE TARGET SCHEMA: Receive PostgreSQL CDC Events
-- Connect to Oracle FREEPDB1 as debezium user
-- ============================================================

CONNECT debezium/dbz@FREEPDB1;

-- Create target table in Oracle with Oracle-compatible data types
-- PostgreSQL SERIAL/INT -> Oracle NUMBER(10)
-- PostgreSQL VARCHAR -> Oracle VARCHAR2
-- PostgreSQL NUMERIC(12,2) -> Oracle NUMBER(12,2)
-- PostgreSQL TIMESTAMP -> Oracle TIMESTAMP
-- PostgreSQL BOOLEAN -> Oracle NUMBER(1) (0 or 1)
-- PostgreSQL TEXT/JSON -> Oracle CLOB
CREATE TABLE PG_SYNC_PRODUCTS (
    ID NUMBER(10) PRIMARY KEY,
    NAME VARCHAR2(200) NOT NULL,
    CATEGORY VARCHAR2(100),
    PRICE NUMBER(12, 2) DEFAULT 0.00,
    STOCK_QTY NUMBER(10) DEFAULT 0,
    CREATED_AT TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UPDATED_AT TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    SYNCED_AT TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Index for category searches
CREATE INDEX IDX_PG_PROD_CAT ON PG_SYNC_PRODUCTS(CATEGORY);

COMMIT;
EXIT;
