#!/usr/bin/env python3
"""
Validation Script: PostgreSQL to Oracle Data Consistency
Validates:
1. Row count match between PostgreSQL source and Oracle target
2. Field-by-field consistency (ID, NAME, CATEGORY, PRICE, STOCK_QTY)
3. Ensures all INSERT, UPDATE, and DELETE operations are correctly synchronized
"""

import os
import sys

try:
    import psycopg2
except ImportError:
    psycopg2 = None

try:
    import oracledb
except ImportError:
    oracledb = None

PG_CONFIG = {
    "host": "localhost",
    "port": 5433,
    "dbname": "source_db",
    "user": "postgres",
    "password": "postgres"
}

ORACLE_CONFIG = {
    "host": "localhost",
    "port": 1521,
    "service_name": "FREEPDB1",
    "user": "debezium",
    "password": "dbz"
}


def banner(title):
    print("\n" + "=" * 65)
    print(f"  {title}")
    print("=" * 65)


def validate():
    banner("VALIDATING POSTGRESQL -> ORACLE DATA CONSISTENCY")

    if psycopg2 is None or oracledb is None:
        print("  ⚠️ Missing database drivers. Run: pip install psycopg2-binary oracledb")
        return False

    # 1. Fetch from PostgreSQL source
    try:
        pg_conn = psycopg2.connect(**PG_CONFIG)
        pg_cur = pg_conn.cursor()
        pg_cur.execute("SELECT id, name, category, ROUND(price::numeric, 2), stock_qty FROM products ORDER BY id")
        pg_rows = {r[0]: (r[1], r[2], float(r[3]), r[4]) for r in pg_cur.fetchall()}
        pg_conn.close()
        print(f"  ℹ️ PostgreSQL (Source) Record Count: {len(pg_rows)}")
    except Exception as e:
        print(f"  ❌ Could not connect to PostgreSQL: {e}")
        return False

    # 2. Fetch from Oracle target
    try:
        dsn = f"{ORACLE_CONFIG['host']}:{ORACLE_CONFIG['port']}/{ORACLE_CONFIG['service_name']}"
        ora_conn = oracledb.connect(user=ORACLE_CONFIG['user'], password=ORACLE_CONFIG['password'], dsn=dsn)
        ora_cur = ora_conn.cursor()
        ora_cur.execute("SELECT ID, NAME, CATEGORY, ROUND(PRICE, 2), STOCK_QTY FROM PG_SYNC_PRODUCTS ORDER BY ID")
        ora_rows = {r[0]: (r[1], r[2], float(r[3]), r[4]) for r in ora_cur.fetchall()}
        ora_conn.close()
        print(f"  ℹ️ Oracle (Target PG_SYNC_PRODUCTS) Record Count: {len(ora_rows)}")
    except Exception as e:
        print(f"  ❌ Could not connect to Oracle DB: {e}")
        return False

    # 3. Compare records
    matched = 0
    mismatches = 0
    missing_in_oracle = []

    for pg_id, pg_val in pg_rows.items():
        if pg_id not in ora_rows:
            missing_in_oracle.append(pg_id)
            continue
        ora_val = ora_rows[pg_id]
        if pg_val == ora_val:
            matched += 1
        else:
            mismatches += 1
            print(f"  ❌ Mismatch for ID {pg_id}:")
            print(f"     PG:     {pg_val}")
            print(f"     Oracle: {ora_val}")

    extra_in_oracle = [oid for oid in ora_rows if oid not in pg_rows]

    print(f"\n  📊 Summary:")
    print(f"     Matched records:   {matched}")
    print(f"     Mismatched data:   {mismatches}")
    print(f"     Missing in Oracle: {len(missing_in_oracle)} {missing_in_oracle}")
    print(f"     Deleted in PG but left in Oracle: {len(extra_in_oracle)} {extra_in_oracle}")

    if len(missing_in_oracle) == 0 and mismatches == 0 and len(extra_in_oracle) == 0:
        print("\n  🎉 SUCCESS: PostgreSQL and Oracle are 100% consistent!")
        return True
    else:
        print("\n  ⚠️ Inconsistencies detected between PostgreSQL and Oracle.")
        return False


if __name__ == "__main__":
    validate()
