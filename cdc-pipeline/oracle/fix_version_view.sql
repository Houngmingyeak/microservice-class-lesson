-- Fix Oracle 26ai banner for Debezium compatibility
ALTER SESSION SET CONTAINER = CDB$ROOT;

CREATE OR REPLACE VIEW SYS.V_$VERSION AS 
SELECT 
    REPLACE(banner, 'Oracle AI Database', 'Oracle Database') AS banner,
    REPLACE(banner_full, 'Oracle AI Database', 'Oracle Database') AS banner_full,
    banner_legacy,
    con_id 
FROM SYS.GV_$VERSION 
WHERE inst_id = USERENV('Instance');

GRANT SELECT ON SYS.V_$VERSION TO PUBLIC;

-- Verify query
SELECT BANNER_FULL FROM V$VERSION WHERE BANNER_FULL LIKE 'Oracle Database%';
SELECT BANNER FROM V$VERSION WHERE BANNER LIKE 'Oracle Database%';

EXIT;
