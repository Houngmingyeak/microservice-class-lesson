#!/usr/bin/env python3
"""
PostgreSQL to Oracle CDC Consumer & Sync Engine
Subscribes to Debezium PostgreSQL CDC events → Maps data types → Loads to Oracle

Features:
- Consumes PostgreSQL CDC events from Kafka topic (e.g. cdc_pg_to_oracle.public.products)
- Explicit data type mapper: PostgreSQL types → Oracle-compatible types
  * PostgreSQL SERIAL / BIGSERIAL / INT -> Oracle NUMBER
  * PostgreSQL NUMERIC / DECIMAL -> Oracle NUMBER(p, s)
  * PostgreSQL BOOLEAN -> Oracle NUMBER(1) (0 / 1)
  * PostgreSQL TIMESTAMP / TIMESTAMPTZ -> Oracle TIMESTAMP
  * PostgreSQL TEXT / JSONB -> Oracle CLOB / VARCHAR2
- Handles INSERT (MERGE/INSERT), UPDATE (MERGE/UPDATE), and DELETE
- Transaction management and source-to-destination consistency preservation
"""

import json
import logging
import os
import sys
import time
from datetime import datetime
from typing import Dict, Any, Optional

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("PG-Oracle-CDC")

# Configuration
KAFKA_BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:29093")
ORACLE_HOST = os.getenv("ORACLE_HOST", "localhost")
ORACLE_PORT = int(os.getenv("ORACLE_PORT", "1521"))
ORACLE_SERVICE = os.getenv("ORACLE_SERVICE", "FREEPDB1")
ORACLE_USER = os.getenv("ORACLE_USER", "debezium")
ORACLE_PASS = os.getenv("ORACLE_PASSWORD", "dbz")

TARGET_TABLE = "PG_SYNC_PRODUCTS"

try:
    import oracledb
except ImportError:
    oracledb = None


class PostgresToOracleTypeMapper:
    """Maps PostgreSQL data values and types to Oracle-compatible representations."""

    @staticmethod
    def map_value(val: Any) -> Any:
        if val is None:
            return None
        # Convert boolean to Oracle NUMBER(1)
        if isinstance(val, bool):
            return 1 if val else 0
        # Convert dict/list (JSON) to string
        if isinstance(val, (dict, list)):
            return json.dumps(val)
        # Convert timestamps / epoch millis if integer
        if isinstance(val, str) and ("T" in val or "-" in val) and len(val) >= 19:
            try:
                # ISO datetime to string format Oracle understands
                clean_ts = val.replace("T", " ").split("+")[0].split("Z")[0]
                return clean_ts
            except Exception:
                return val
        return val

    @classmethod
    def transform_record(cls, record: Dict[str, Any]) -> Dict[str, Any]:
        """Transform all record fields to Oracle-safe types."""
        if not record:
            return {}
        transformed = {}
        for k, v in record.items():
            # Oracle column names are conventionally uppercase
            transformed[k.upper()] = cls.map_value(v)
        return transformed


class OracleSyncManager:
    """Manages Oracle database connections, table creation, and CDC loading."""

    def __init__(self):
        self.conn = None
        self._connect()

    def _connect(self):
        if oracledb is None:
            logger.warning("`oracledb` python package not installed. Operating in simulation mode.")
            return
        try:
            dsn = f"{ORACLE_HOST}:{ORACLE_PORT}/{ORACLE_SERVICE}"
            self.conn = oracledb.connect(user=ORACLE_USER, password=ORACLE_PASS, dsn=dsn)
            self.conn.autocommit = False
            logger.info(f"Connected to Oracle database at {dsn}")
            self._ensure_table_exists()
        except Exception as e:
            logger.warning(f"Could not connect to Oracle DB ({e}). Will log operations.")
            self.conn = None

    def _ensure_table_exists(self):
        if not self.conn:
            return
        cur = self.conn.cursor()
        create_sql = f"""
        BEGIN
            EXECUTE IMMEDIATE '
                CREATE TABLE {TARGET_TABLE} (
                    ID NUMBER(10) PRIMARY KEY,
                    NAME VARCHAR2(200) NOT NULL,
                    CATEGORY VARCHAR2(100),
                    PRICE NUMBER(12, 2) DEFAULT 0.00,
                    STOCK_QTY NUMBER(10) DEFAULT 0,
                    CREATED_AT TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UPDATED_AT TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    SYNCED_AT TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )';
        EXCEPTION
            WHEN OTHERS THEN
                IF SQLCODE != -955 THEN
                    RAISE;
                END IF;
        END;
        """
        try:
            cur.execute(create_sql)
            self.conn.commit()
            logger.info(f"Ensured Oracle target table '{TARGET_TABLE}' exists.")
        except Exception as e:
            logger.warning(f"Notice on Oracle table creation: {e}")
        finally:
            cur.close()

    def handle_upsert(self, record: Dict[str, Any]):
        """Perform MERGE / Upsert into Oracle target table."""
        rec = PostgresToOracleTypeMapper.transform_record(record)
        rec_id = rec.get("ID")
        if not rec_id:
            logger.warning(f"Skipping record with no primary key: {record}")
            return

        if not self.conn:
            logger.info(f"[SIMULATION] Oracle UPSERT {TARGET_TABLE} -> ID: {rec_id}, Name: {rec.get('NAME')}")
            return

        cur = self.conn.cursor()
        merge_sql = f"""
        MERGE INTO {TARGET_TABLE} tgt
        USING (SELECT :id AS ID, :name AS NAME, :category AS CATEGORY, :price AS PRICE, :stock_qty AS STOCK_QTY FROM DUAL) src
        ON (tgt.ID = src.ID)
        WHEN MATCHED THEN
            UPDATE SET tgt.NAME = src.NAME,
                       tgt.CATEGORY = src.CATEGORY,
                       tgt.PRICE = src.PRICE,
                       tgt.STOCK_QTY = src.STOCK_QTY,
                       tgt.UPDATED_AT = CURRENT_TIMESTAMP,
                       tgt.SYNCED_AT = CURRENT_TIMESTAMP
        WHEN NOT MATCHED THEN
            INSERT (ID, NAME, CATEGORY, PRICE, STOCK_QTY, CREATED_AT, UPDATED_AT, SYNCED_AT)
            VALUES (src.ID, src.NAME, src.CATEGORY, src.PRICE, src.STOCK_QTY, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
        """
        try:
            cur.execute(merge_sql, {
                "id": rec_id,
                "name": rec.get("NAME"),
                "category": rec.get("CATEGORY"),
                "price": rec.get("PRICE") or 0.0,
                "stock_qty": rec.get("STOCK_QTY") or 0
            })
            self.conn.commit()
            logger.info(f"[ORACLE-LOAD] Upserted record ID={rec_id} into {TARGET_TABLE}")
        except Exception as e:
            self.conn.rollback()
            logger.error(f"Oracle UPSERT error for ID={rec_id}: {e}")
        finally:
            cur.close()

    def handle_delete(self, record: Dict[str, Any]):
        """Perform DELETE from Oracle target table."""
        rec = PostgresToOracleTypeMapper.transform_record(record)
        rec_id = rec.get("ID")
        if not rec_id:
            return

        if not self.conn:
            logger.info(f"[SIMULATION] Oracle DELETE {TARGET_TABLE} -> ID: {rec_id}")
            return

        cur = self.conn.cursor()
        del_sql = f"DELETE FROM {TARGET_TABLE} WHERE ID = :id"
        try:
            cur.execute(del_sql, {"id": rec_id})
            self.conn.commit()
            logger.info(f"[ORACLE-DELETE] Deleted record ID={rec_id} from {TARGET_TABLE}")
        except Exception as e:
            self.conn.rollback()
            logger.error(f"Oracle DELETE error for ID={rec_id}: {e}")
        finally:
            cur.close()


def parse_cdc_envelope(raw_bytes: bytes) -> Dict[str, Any]:
    if not raw_bytes:
        return {}
    data = json.loads(raw_bytes.decode("utf-8"))
    payload = data.get("payload", data)
    return {
        "op": payload.get("op"),
        "before": payload.get("before"),
        "after": payload.get("after"),
        "ts_ms": payload.get("ts_ms")
    }


def start_consumer():
    logger.info("Starting PostgreSQL to Oracle CDC Consumer...")
    sync_manager = OracleSyncManager()

    try:
        from kafka import KafkaConsumer
    except ImportError:
        try:
            from confluent_kafka import Consumer as KafkaConsumer
        except ImportError:
            KafkaConsumer = None

    if KafkaConsumer is None:
        logger.warning(
            "Neither `kafka-python` nor `confluent-kafka` is installed.\n"
            "Run: pip install kafka-python oracledb\n"
            "Demonstrating type mapping & loading test cases:"
        )
        sample_pg_insert = {
            "id": 101,
            "name": "Cloud Native Architecture Book",
            "category": "Technology",
            "price": 54.99,
            "stock_qty": 30,
            "is_active": True,
            "metadata": {"tags": ["cloud", "docker"]}
        }
        mapped = PostgresToOracleTypeMapper.transform_record(sample_pg_insert)
        logger.info(f"PostgreSQL -> Oracle Type Mapping sample:\n{json.dumps(mapped, indent=2, default=str)}")
        sync_manager.handle_upsert(sample_pg_insert)
        sync_manager.handle_delete({"id": 101})
        return

    consumer = KafkaConsumer(
        "cdc_pg_to_oracle.public.products",
        "cdc_csv.public.products",
        bootstrap_servers=KAFKA_BOOTSTRAP.split(","),
        auto_offset_reset="earliest",
        enable_auto_commit=True,
        group_id="pg-oracle-sync-group"
    )

    logger.info(f"Subscribed to CDC topics on {KAFKA_BOOTSTRAP}. Listening for PostgreSQL mutations...")

    try:
        for msg in consumer:
            cdc = parse_cdc_envelope(msg.value)
            op = cdc.get("op")
            if not op:
                continue

            if op in ("c", "r", "u"):
                sync_manager.handle_upsert(cdc.get("after"))
            elif op == "d":
                sync_manager.handle_delete(cdc.get("before"))

    except KeyboardInterrupt:
        logger.info("Stopping PostgreSQL to Oracle CDC Consumer.")
        consumer.close()


if __name__ == "__main__":
    start_consumer()
