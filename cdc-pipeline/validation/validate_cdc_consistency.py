#!/usr/bin/env python3
"""
CDC Consistency Validator
Validates source (Oracle) and destination (PostgreSQL) data consistency.
Checks record counts, compares row by row, and validates INSERT, UPDATE, DELETE sync.
Supports direct DB connections (oracledb + psycopg2) or automated Docker CLI fallback.
"""

import sys
import subprocess
import time

try:
    import psycopg2
except ImportError:
    psycopg2 = None

try:
    import oracledb
except ImportError:
    oracledb = None


def fetch_via_docker():
    """Fallback: fetch records directly via Docker exec if Python DB drivers are missing."""
    print("[*] Python DB drivers missing; falling back to Docker CLI query mode...")
    
    # 1. Oracle
    ora_cmd = [
        "docker", "exec", "-i", "cdc-oracle", "sqlplus", "-s", "debezium/dbz@FREEPDB1"
    ]
    ora_sql = "SET PAGESIZE 0 FEEDBACK OFF VERIFY OFF HEADING OFF ECHO OFF;\nSELECT ID || '|' || FIRST_NAME || '|' || LAST_NAME || '|' || EMAIL || '|' || PHONE_NUMBER || '|' || CITY FROM CUSTOMERS ORDER BY ID;\nEXIT;\n"
    res_ora = subprocess.run(ora_cmd, input=ora_sql, text=True, capture_output=True)
    
    ora_rows = {}
    for line in res_ora.stdout.strip().splitlines():
        line = line.strip()
        if not line or line.startswith("ERROR") or "SP2-" in line:
            continue
        parts = [p.strip() for p in line.split("|")]
        if len(parts) >= 6:
            try:
                ora_rows[int(parts[0])] = tuple(parts)
            except ValueError:
                pass

    # 2. PostgreSQL
    pg_cmd = [
        "docker", "exec", "-i", "cdc-pg-target", "psql", "-U", "postgres", "-d", "target_db",
        "-t", "-A", "-F", "|", "-c",
        "SELECT id, first_name, last_name, email, phone_number, city FROM customers ORDER BY id;"
    ]
    res_pg = subprocess.run(pg_cmd, text=True, capture_output=True)
    
    pg_rows = {}
    for line in res_pg.stdout.strip().splitlines():
        line = line.strip()
        if not line:
            continue
        parts = [p.strip() for p in line.split("|")]
        if len(parts) >= 6:
            try:
                pg_rows[int(parts[0])] = tuple(parts)
            except ValueError:
                pass

    return ora_rows, pg_rows


def run_validation(oracle_cfg, pg_cfg):
    print("=" * 65)
    print("      DEBEZIUM CDC SOURCE & SINK CONSISTENCY VALIDATION       ")
    print("=" * 65)

    ora_rows = {}
    pg_rows = {}

    if oracledb is not None and psycopg2 is not None:
        try:
            print("[1] Connecting to Oracle Database...")
            dsn = f"{oracle_cfg['host']}:{oracle_cfg['port']}/{oracle_cfg['service_name']}"
            ora_conn = oracledb.connect(user=oracle_cfg['user'], password=oracle_cfg['password'], dsn=dsn)
            ora_cursor = ora_conn.cursor()

            print("[2] Connecting to PostgreSQL Database...")
            pg_conn = psycopg2.connect(
                host=pg_cfg['host'],
                port=pg_cfg['port'],
                user=pg_cfg['user'],
                password=pg_cfg['password'],
                dbname=pg_cfg['dbname']
            )
            pg_cursor = pg_conn.cursor()

            ora_cursor.execute("SELECT ID, FIRST_NAME, LAST_NAME, EMAIL, PHONE_NUMBER, CITY FROM DEBEZIUM.CUSTOMERS ORDER BY ID")
            ora_rows = {row[0]: tuple(str(x) for x in row) for row in ora_cursor.fetchall()}

            pg_cursor.execute("SELECT id, first_name, last_name, email, phone_number, city FROM customers ORDER BY id")
            pg_rows = {row[0]: tuple(str(x) for x in row) for row in pg_cursor.fetchall()}

            ora_conn.close()
            pg_conn.close()
        except Exception as e:
            print(f"[!] Direct connection failed ({e}); switching to Docker fallback...")
            ora_rows, pg_rows = fetch_via_docker()
    else:
        ora_rows, pg_rows = fetch_via_docker()

    ora_count = len(ora_rows)
    pg_count = len(pg_rows)

    print("-" * 65)
    print(f" Source (Oracle) Record Count     : {ora_count}")
    print(f" Target (PostgreSQL) Record Count : {pg_count}")
    print("-" * 65)

    # Compare Record Integrity
    mismatched = []
    missing_in_target = []

    for cid, ora_data in ora_rows.items():
        if cid not in pg_rows:
            missing_in_target.append(cid)
        else:
            pg_data = pg_rows[cid]
            if ora_data[1:] != pg_data[1:]:
                mismatched.append({
                    "id": cid,
                    "oracle": ora_data[1:],
                    "postgres": pg_data[1:]
                })

    orphan_in_target = [cid for cid in pg_rows if cid not in ora_rows]

    print("\n=== CONSISTENCY SUMMARY ===")
    if ora_count > 0 and not missing_in_target and not mismatched and not orphan_in_target:
        print(">>> [STATUS: PASS] 100% DATA CONSISTENCY ACHIEVED! <<<")
        print(f"Total synchronized records: {ora_count}")
        print("\nVerified Records in Target:")
        for cid, data in sorted(pg_rows.items()):
            print(f"  [ID {cid}] {data[1]} {data[2]} | {data[3]} | {data[4]} | {data[5]}")
        return True
    else:
        print(">>> [STATUS: MISMATCH DETECTED / PENDING SYNC] <<<")
        if missing_in_target:
            print(f"  [-] Missing in Target (PostgreSQL) : IDs {missing_in_target}")
        if orphan_in_target:
            print(f"  [-] Orphan records in Target       : IDs {orphan_in_target}")
        if mismatched:
            print(f"  [-] Field discrepancies ({len(mismatched)} records):")
            for diff in mismatched:
                print(f"      ID {diff['id']}: Oracle={diff['oracle']} | Postgres={diff['postgres']}")
        return False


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
        "port": 5434,
        "dbname": "target_db",
        "user": "postgres",
        "password": "postgres"
    }

    run_validation(oracle_config, postgres_config)
