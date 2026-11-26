#!/usr/bin/env python3
"""
CSV to Source PostgreSQL Importer (Pipeline 2)

This script imports CSV data into the SOURCE PostgreSQL database.
Once data is inserted, Debezium PostgreSQL Connector captures the
WAL changes and publishes CDC events to Kafka topics.
A JDBC Sink Connector then loads those events into the TARGET PostgreSQL.

Usage:
    pip install psycopg2-binary
    python csv_to_source_pg.py [csv_file_path]
"""

import csv
import os
import sys

try:
    import psycopg2
except ImportError:
    print("[ERROR] psycopg2 not installed. Run: pip install psycopg2-binary")
    sys.exit(1)


# Source PostgreSQL connection config (cdc-pg-source container, port 5433)
PG_CONFIG = {
    "host": "localhost",
    "port": 5433,
    "dbname": "source_db",
    "user": "postgres",
    "password": "postgres"
}


def import_csv_to_postgres(csv_path, pg_config=None):
    """Read CSV file and INSERT/UPSERT records into source PostgreSQL products table."""
    if pg_config is None:
        pg_config = PG_CONFIG

    if not os.path.exists(csv_path):
        print(f"[ERROR] CSV file not found: {csv_path}")
        return

    print("=" * 60)
    print("  CSV → Source PostgreSQL Importer (Pipeline 2)")
    print("=" * 60)
    print(f"[*] CSV File   : {csv_path}")
    print(f"[*] Target DB  : {pg_config['dbname']}@{pg_config['host']}:{pg_config['port']}")

    conn = psycopg2.connect(**pg_config)
    conn.autocommit = False
    cur = conn.cursor()

    filename = os.path.basename(csv_path)
    inserted = 0
    updated = 0
    skipped = 0

    with open(csv_path, mode="r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                record_id = int(row["id"])
                name = row["name"].strip()
                category = row.get("category", "").strip()
                price = float(row.get("price", 0))
                stock_qty = int(row.get("stock_qty", 0))

                # Check if record already exists (handle duplicates)
                cur.execute("SELECT id FROM products WHERE id = %s", (record_id,))
                existing = cur.fetchone()

                if existing:
                    # UPDATE existing record (triggers CDC UPDATE event)
                    cur.execute("""
                        UPDATE products
                        SET name = %s, category = %s, price = %s, stock_qty = %s, updated_at = CURRENT_TIMESTAMP
                        WHERE id = %s
                    """, (name, category, price, stock_qty, record_id))
                    updated += 1
                    print(f"  [UPDATE] ID={record_id} name='{name}' (duplicate handled)")
                else:
                    # INSERT new record (triggers CDC INSERT event)
                    cur.execute("""
                        INSERT INTO products (id, name, category, price, stock_qty)
                        VALUES (%s, %s, %s, %s, %s)
                    """, (record_id, name, category, price, stock_qty))
                    inserted += 1
                    print(f"  [INSERT] ID={record_id} name='{name}'")

            except Exception as e:
                skipped += 1
                print(f"  [SKIP]   Row error: {e}")

    conn.commit()
    cur.close()
    conn.close()

    print("-" * 60)
    print(f"[DONE] Inserted: {inserted} | Updated: {updated} | Skipped: {skipped}")
    print("[INFO] Debezium will now capture these changes via PostgreSQL WAL")
    print("       and publish CDC events to Kafka topic automatically.")


if __name__ == "__main__":
    csv_file = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "sample_data.csv"
    )
    import_csv_to_postgres(csv_file)
