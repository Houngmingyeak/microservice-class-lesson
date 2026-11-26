#!/usr/bin/env python3
"""
CDC Consistency Validator
Validates source (Oracle) and destination (PostgreSQL) data consistency.
Checks record counts, compares row by row, and validates INSERT, UPDATE, DELETE sync.
"""

import sys
import time

try:
    import psycopg2
except ImportError:
    psycopg2 = None

try:
    import oracledb
except ImportError:
    oracledb = None


def check_dependencies():
    missing = []
    if psycopg2 is None:
        missing.append("psycopg2-binary")
    if oracledb is None:
        missing.append("oracledb")
    if missing:
        print(f"[WARN] To run validation directly, install required drivers: pip install {' '.join(missing)}")
        return False
    return True


def run_validation(oracle_cfg, pg_cfg):
    print("=" * 65)
    print("      DEBEZIUM CDC SOURCE & SINK CONSISTENCY VALIDATION       ")
    print("=" * 65)

    if not check_dependencies():
        print("[!] Simulation mode or manual SQL check recommended.")
        return

    try:
        # 1. Connect to Oracle
        print("[1] Connecting to Oracle Database...")
        dsn = f"{oracle_cfg['host']}:{oracle_cfg['port']}/{oracle_cfg['service_name']}"
        ora_conn = oracledb.connect(user=oracle_cfg['user'], password=oracle_cfg['password'], dsn=dsn)
        ora_cursor = ora_conn.cursor()

        # 2. Connect to PostgreSQL
        print("[2] Connecting to PostgreSQL Database...")
        pg_conn = psycopg2.connect(
            host=pg_cfg['host'],
            port=pg_cfg['port'],
            user=pg_cfg['user'],
            password=pg_cfg['password'],
            dbname=pg_cfg['dbname']
        )
        pg_cursor = pg_conn.cursor()

        # 3. Fetch Oracle Data
        ora_cursor.execute("SELECT ID, FIRST_NAME, LAST_NAME, EMAIL, PHONE_NUMBER, CITY FROM DEBEZIUM.CUSTOMERS ORDER BY ID")
        ora_rows = {row[0]: row for row in ora_cursor.fetchall()}
        ora_count = len(ora_rows)

        # 4. Fetch PostgreSQL Data
        pg_cursor.execute("SELECT id, first_name, last_name, email, phone_number, city FROM customers ORDER BY id")
        pg_rows = {row[0]: row for row in pg_cursor.fetchall()}
        pg_count = len(pg_rows)

        print("-" * 65)
        print(f" Source (Oracle) Record Count     : {ora_count}")
        print(f" Target (PostgreSQL) Record Count : {pg_count}")
        print("-" * 65)

        # 5. Compare Record Integrity
        mismatched = []
        missing_in_target = []

        for cid, ora_data in ora_rows.items():
            if cid not in pg_rows:
                missing_in_target.append(cid)
            else:
                pg_data = pg_rows[cid]
                # Compare fields: first_name, last_name, email, phone_number, city
                if ora_data[1:] != pg_data[1:]:
                    mismatched.append({
                        "id": cid,
                        "oracle": ora_data[1:],
                        "postgres": pg_data[1:]
                    })

        orphan_in_target = [cid for cid in pg_rows if cid not in ora_rows]

        # 6. Display Detailed Summary
        print("\n=== CONSISTENCY SUMMARY ===")
        if not missing_in_target and not mismatched and not orphan_in_target:
            print(">>> [STATUS: PASS] 100% DATA CONSISTENCY ACHIEVED! <<<")
            print(f"Total synchronized records: {ora_count}")
        else:
            print(">>> [STATUS: MISMATCH DETECTED] <<<")
            if missing_in_target:
                print(f"  [-] Missing in Target (PostgreSQL) : IDs {missing_in_target}")
            if orphan_in_target:
                print(f"  [-] Orphan records in Target       : IDs {orphan_in_target}")
            if mismatched:
                print(f"  [-] Field discrepancies ({len(mismatched)} records):")
                for diff in mismatched:
                    print(f"      ID {diff['id']}: Oracle={diff['oracle']} | Postgres={diff['postgres']}")

        ora_conn.close()
        pg_conn.close()

    except Exception as e:
        print(f"[ERROR] Validation failed: {e}")


if __name__ == "__main__":
    oracle_config = {
        "host": "localhost",
        "port": 1521,
        "service_name": "FREEPDB1",
        "user": "debezium",
        "password": "dbz"
    }

    postgres_config = {
        "host": "localhost",
        "port": 5432,
        "dbname": "target_db",
        "user": "postgres",
        "password": "postgres"
    }

    run_validation(oracle_config, postgres_config)
