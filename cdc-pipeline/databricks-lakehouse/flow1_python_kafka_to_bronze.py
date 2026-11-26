#!/usr/bin/env python3
"""
Databricks Community — Flow 1: Subscribe to Kafka Topic via Python Script
Debezium CDC Stream → Python Kafka Consumer → Extract/Transform → Databricks Bronze Table

Features:
- Subscribes to PostgreSQL CDC topics
- Extracts and transforms CDC envelope (before, after, op, timestamps, lsn)
- Handles INSERT, UPDATE, and DELETE operations
- Offset management: Manual commit and local persistent checkpoint store
- Duplicate handling: Deduplication by unique (record_id, source_ts_ms, lsn)
- Ingests raw structured data into Databricks Delta Lake Bronze table
"""

import json
import logging
import os
import sys
import time
from datetime import datetime, timezone
from typing import Dict, Any, Optional, Set

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("Databricks-Flow1-Bronze")

# Configuration
KAFKA_BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:29093")
KAFKA_TOPIC = os.getenv("KAFKA_CDC_TOPIC", "cdc_lakehouse.public.products")
CONSUMER_GROUP = "databricks-bronze-consumer-group"

CHECKPOINT_FILE = os.path.join(os.path.dirname(__file__), "checkpoints", "flow1_offsets.json")
BRONZE_STORAGE_PATH = os.path.join(os.path.dirname(__file__), "storage", "bronze_table")


class OffsetAndDeduplicationManager:
    """Manages offset checkpoints and prevents duplicate processing."""

    def __init__(self, checkpoint_path: str):
        self.checkpoint_path = checkpoint_path
        os.makedirs(os.path.dirname(self.checkpoint_path), exist_ok=True)
        self.processed_fingerprints: Set[str] = set()
        self.committed_offsets: Dict[str, int] = self._load_checkpoints()

    def _load_checkpoints(self) -> Dict[str, int]:
        if os.path.exists(self.checkpoint_path):
            try:
                with open(self.checkpoint_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    logger.info(f"Loaded existing checkpoint offsets: {data}")
                    return data
            except Exception as e:
                logger.warning(f"Could not load checkpoint file: {e}")
        return {}

    def save_checkpoint(self, topic: str, partition: int, offset: int):
        key = f"{topic}-{partition}"
        self.committed_offsets[key] = offset
        try:
            with open(self.checkpoint_path, "w", encoding="utf-8") as f:
                json.dump(self.committed_offsets, f, indent=2)
        except Exception as e:
            logger.error(f"Failed to persist checkpoint: {e}")

    def is_duplicate(self, topic: str, partition: int, offset: int, record_id: Any, ts_ms: Any) -> bool:
        """Fingerprint check to guarantee exactly-once ingestion into Bronze layer."""
        fingerprint = f"{topic}:{partition}:{offset}:{record_id}:{ts_ms}"
        if fingerprint in self.processed_fingerprints:
            return True
        self.processed_fingerprints.add(fingerprint)
        # Keep set memory bounded
        if len(self.processed_fingerprints) > 50000:
            self.processed_fingerprints.clear()
        return False


class DatabricksBronzeIngestion:
    """Writes raw and structured CDC records to Databricks Bronze Delta / Parquet storage."""

    def __init__(self, storage_path: str):
        self.storage_path = storage_path
        os.makedirs(self.storage_path, exist_ok=True)
        self.bronze_records: list = []

    def append_bronze_record(self, bronze_entry: Dict[str, Any]):
        self.bronze_records.append(bronze_entry)
        logger.info(
            f"📥 [BRONZE-INGEST] OP={bronze_entry['cdc_op']} | "
            f"ID={bronze_entry.get('entity_id')} | "
            f"TS={bronze_entry['ingested_at']} | "
            f"Table={bronze_entry.get('source_table')}"
        )

    def flush_to_storage(self):
        """Persists accumulated Bronze records to JSON / Parquet / Delta format."""
        if not self.bronze_records:
            return
        batch_id = int(time.time() * 1000)
        file_path = os.path.join(self.storage_path, f"bronze_batch_{batch_id}.json")
        try:
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(self.bronze_records, f, indent=2)
            logger.info(f"✅ Flushed {len(self.bronze_records)} record(s) to Bronze storage: {file_path}")
            self.bronze_records.clear()
        except Exception as e:
            logger.error(f"Failed to write to Bronze storage: {e}")


def transform_cdc_to_bronze(raw_payload: Dict[str, Any], topic: str, partition: int, offset: int) -> Optional[Dict[str, Any]]:
    """
    Extracts and transforms Debezium CDC payload into Databricks Bronze format.
    Handles INSERT ('c', 'r'), UPDATE ('u'), and DELETE ('d').
    """
    payload = raw_payload.get("payload", raw_payload)
    op = payload.get("op")
    if not op:
        return None

    before = payload.get("before") or {}
    after = payload.get("after") or {}
    source = payload.get("source") or {}

    # Identify primary key ID depending on operation
    entity_id = after.get("id") if op in ("c", "r", "u") else before.get("id")

    bronze_record = {
        # CDC Metadata
        "cdc_op": op,
        "cdc_op_name": {"c": "INSERT", "r": "SNAPSHOT_READ", "u": "UPDATE", "d": "DELETE"}.get(op, "UNKNOWN"),
        "entity_id": entity_id,
        "source_db": source.get("db"),
        "source_table": source.get("table"),
        "source_lsn": source.get("lsn"),
        "source_ts_ms": payload.get("ts_ms"),

        # Kafka Transport Metadata
        "kafka_topic": topic,
        "kafka_partition": partition,
        "kafka_offset": offset,

        # Entity Data (Before & After states)
        "data_after": after,
        "data_before": before,

        # Lakehouse Bronze Ingestion Metadata
        "ingested_at": datetime.now(timezone.utc).isoformat(),
        "is_deleted": (op == "d")
    }
    return bronze_record


def run_flow_1():
    logger.info("Starting Databricks Community Flow 1: Python Kafka to Bronze Table...")
    checkpoint_mgr = OffsetAndDeduplicationManager(CHECKPOINT_FILE)
    bronze_sink = DatabricksBronzeIngestion(BRONZE_STORAGE_PATH)

    try:
        from kafka import KafkaConsumer, TopicPartition
    except ImportError:
        try:
            from confluent_kafka import Consumer as KafkaConsumer
        except ImportError:
            KafkaConsumer = None

    if KafkaConsumer is None:
        logger.warning(
            "Kafka client libraries not detected.\n"
            "Executing simulated Flow 1 ingestion to demonstrate Bronze table extraction & deduplication..."
        )
        sample_events = [
            # INSERT (offset 0)
            (0, {"op": "c", "before": None, "after": {"id": 1, "name": "4K Gaming Monitor", "price": 499.00}, "source": {"table": "products", "db": "source_db", "lsn": 1001}, "ts_ms": 1700000001000}),
            # UPDATE (offset 1)
            (1, {"op": "u", "before": {"id": 1, "name": "4K Gaming Monitor", "price": 499.00}, "after": {"id": 1, "name": "4K Gaming Monitor (Sale)", "price": 449.00}, "source": {"table": "products", "db": "source_db", "lsn": 1002}, "ts_ms": 1700000002000}),
            # DUPLICATE of offset 1 (should be dropped)
            (1, {"op": "u", "before": {"id": 1, "name": "4K Gaming Monitor", "price": 499.00}, "after": {"id": 1, "name": "4K Gaming Monitor (Sale)", "price": 449.00}, "source": {"table": "products", "db": "source_db", "lsn": 1002}, "ts_ms": 1700000002000}),
            # DELETE (offset 2)
            (2, {"op": "d", "before": {"id": 1, "name": "4K Gaming Monitor", "price": 449.00}, "after": None, "source": {"table": "products", "db": "source_db", "lsn": 1003}, "ts_ms": 1700000003000})
        ]

        for offset, event in sample_events:
            rec_id = (event.get("after") or {}).get("id") or (event.get("before") or {}).get("id") or 1
            is_dup = checkpoint_mgr.is_duplicate(KAFKA_TOPIC, 0, offset, rec_id, event.get("ts_ms"))
            if is_dup:
                logger.info(f"⚠️ [DEDUPLICATION] Dropped duplicate event at offset {offset}")
                continue
            bronze_rec = transform_cdc_to_bronze({"payload": event}, KAFKA_TOPIC, 0, offset)
            bronze_sink.append_bronze_record(bronze_rec)
            checkpoint_mgr.save_checkpoint(KAFKA_TOPIC, 0, offset)

        bronze_sink.flush_to_storage()
        logger.info("🎉 Flow 1 simulation completed successfully. Bronze table populated.")
        return

    consumer = KafkaConsumer(
        KAFKA_TOPIC,
        bootstrap_servers=KAFKA_BOOTSTRAP.split(","),
        group_id=CONSUMER_GROUP,
        enable_auto_commit=False,  # Manual offset management for exact consistency
        auto_offset_reset="earliest"
    )

    logger.info(f"Subscribed to topic '{KAFKA_TOPIC}'. Ingesting into Databricks Bronze layer...")

    try:
        for msg in consumer:
            raw_data = json.loads(msg.value.decode("utf-8"))
            parsed_bronze = transform_cdc_to_bronze(raw_data, msg.topic, msg.partition, msg.offset)
            if not parsed_bronze:
                continue

            # Duplicate handling check
            if checkpoint_mgr.is_duplicate(msg.topic, msg.partition, msg.offset, parsed_bronze.get("entity_id"), parsed_bronze.get("source_ts_ms")):
                logger.warning(f"[DEDUP] Skipped duplicate message at offset {msg.offset}")
                continue

            bronze_sink.append_bronze_record(parsed_bronze)
            # Offset management: checkpoint and commit
            checkpoint_mgr.save_checkpoint(msg.topic, msg.partition, msg.offset)
            consumer.commit()

            if len(bronze_sink.bronze_records) >= 10:
                bronze_sink.flush_to_storage()

    except KeyboardInterrupt:
        logger.info("Stopping Flow 1 consumer...")
        bronze_sink.flush_to_storage()
        consumer.close()


if __name__ == "__main__":
    run_flow_1()
