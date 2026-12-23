-- ====================================================================
-- Test script to trigger CDC events (INSERT, UPDATE, DELETE) in Oracle
-- Run this inside Oracle PDB (FREEPDB1) as user 'debezium'
-- ====================================================================

CONNECT debezium/dbz@FREEPDB1;

-- 1. Test INSERT Operation
DELETE FROM CUSTOMERS WHERE ID = 10;
INSERT INTO CUSTOMERS (ID, FIRST_NAME, LAST_NAME, EMAIL, PHONE_NUMBER, CITY)
VALUES (10, 'Sreymom', 'Heng', 'sreymom.heng@istad.co', '+85512998877', 'Kandal');
COMMIT;

-- 2. Test UPDATE Operation
UPDATE CUSTOMERS 
SET CITY = 'Phnom Penh Prime', PHONE_NUMBER = '+85599000111'
WHERE ID = 1;
COMMIT;

-- 3. Test DELETE Operation
DELETE FROM CUSTOMERS WHERE ID = 3;
COMMIT;

SELECT ID, FIRST_NAME, LAST_NAME, EMAIL, CITY FROM CUSTOMERS ORDER BY ID;

EXIT;
