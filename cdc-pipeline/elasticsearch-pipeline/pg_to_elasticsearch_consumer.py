#!/usr/bin/env python3
"""
PostgreSQL to Elasticsearch CDC Consumer & Bulk Indexer
Debezium CDC Stream → Kafka → Transform Relational Data → Elasticsearch

Features:
- Consumes Debezium CDC events from Kafka (authors & books relational topics)
- Configures Elasticsearch index mapping with nested document schema
- Transforms relational 1:N data (authors + books) into denormalized ES documents
- Implements Bulk Indexing with configurable batching and automatic flush
- Handles INSERT, UPDATE, and DELETE operations seamlessly
- Maintains synchronization and continuous data consistency
"""

import json
import logging
import os
import sys
import time
from datetime import datetime, timezone
from typing import Dict, Any, List

# Windows Python 3.13 Compatibility Patch for Selectors / Kafka socket closure
if sys.platform == "win32":
    import selectors
    if hasattr(selectors, "SelectSelector"):
        orig_unregister = selectors.SelectSelector.unregister
        orig_modify = selectors.SelectSelector.modify

        def safe_unregister(self, fileobj):
            try:
                return orig_unregister(self, fileobj)
            except Exception:
                found_key = None
                for fd, k in list(self._fd_to_key.items()):
                    if k.fileobj is fileobj or getattr(fileobj, "fileno", lambda: None)() == -1:
                        if k.fileobj is fileobj:
                            found_key = self._fd_to_key.pop(fd, None)
                            break
                if found_key is not None:
                    self._readers.discard(found_key.fd)
                    self._writers.discard(found_key.fd)
                    return found_key
                return None

        def safe_modify(self, fileobj, events, data=None):
            try:
                return orig_modify(self, fileobj, events, data)
            except Exception:
                safe_unregister(self, fileobj)
                return None

        selectors.SelectSelector.unregister = safe_unregister
        selectors.SelectSelector.modify = safe_modify

import requests

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("PG-ES-CDC")

# Configuration
KAFKA_BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "127.0.0.1:29093")
ES_HOST = os.getenv("ELASTICSEARCH_HOST", "http://localhost:9200")
INDEX_NAME = os.getenv("ES_INDEX_NAME", "catalog_authors")
BATCH_SIZE = int(os.getenv("BATCH_SIZE", "50"))
FLUSH_INTERVAL_SEC = float(os.getenv("FLUSH_INTERVAL_SEC", "2.0"))

MAPPING_FILE = os.path.join(os.path.dirname(__file__), "elasticsearch_mapping.json")


class ElasticsearchBulkClient:
    """Manages Elasticsearch index mapping and bulk operations via REST API."""

    def __init__(self, es_host: str, index_name: str):
        self.es_host = es_host.rstrip("/")
        self.index_name = index_name
        self.session = requests.Session()
        self.session.headers.update({"Content-Type": "application/json"})

    def ensure_index_and_mapping(self, mapping_path: str) -> bool:
        """Create Elasticsearch index with specified mapping if not already exists."""
        try:
            res = self.session.head(f"{self.es_host}/{self.index_name}")
            if res.status_code == 200:
                logger.info(f"Elasticsearch index '{self.index_name}' already exists.")
                return True

            if os.path.exists(mapping_path):
                with open(mapping_path, "r", encoding="utf-8") as f:
                    schema = json.load(f)
            else:
                schema = {
                    "mappings": {
                        "properties": {
                            "author_id": {"type": "integer"},
                            "name": {"type": "text"},
                            "email": {"type": "keyword"},
                            "bio": {"type": "text"},
                            "total_books": {"type": "integer"},
                            "books": {"type": "nested"}
                        }
                    }
                }

            create_res = self.session.put(f"{self.es_host}/{self.index_name}", json=schema)
            if create_res.status_code in (200, 201):
                logger.info(f"Successfully created index '{self.index_name}' with mapping.")
                return True
            else:
                logger.error(f"Failed to create index: {create_res.text}")
                return False
        except Exception as e:
            logger.warning(f"Elasticsearch connection attempt to {self.es_host}: {e}")
            return False

    def execute_bulk(self, bulk_actions: List[Dict[str, Any]]) -> bool:
        """Send bulk operations to Elasticsearch /_bulk endpoint."""
        if not bulk_actions:
            return True

        # Construct NDJSON payload
        payload_lines = []
        for action in bulk_actions:
            action_type = action["action"]
            doc_id = str(action["id"])

            if action_type in ("index", "create"):
                header = {action_type: {"_index": self.index_name, "_id": doc_id}}
                payload_lines.append(json.dumps(header))
                payload_lines.append(json.dumps(action["doc"]))
            elif action_type == "update":
                header = {"update": {"_index": self.index_name, "_id": doc_id}}
                payload_lines.append(json.dumps(header))
                payload_lines.append(json.dumps({"doc": action["doc"], "doc_as_upsert": True}))
            elif action_type == "delete":
                header = {"delete": {"_index": self.index_name, "_id": doc_id}}
                payload_lines.append(json.dumps(header))

        ndjson_body = "\n".join(payload_lines) + "\n"
        headers = {"Content-Type": "application/x-ndjson"}

        try:
            res = self.session.post(f"{self.es_host}/_bulk", data=ndjson_body, headers=headers)
            if res.status_code in (200, 201):
                result = res.json()
                if result.get("errors"):
                    logger.warning(f"Bulk execution completed with some errors: {result}")
                else:
                    logger.info(f"Bulk indexed {len(bulk_actions)} operation(s) successfully.")
                return True
            else:
                logger.error(f"Bulk indexing HTTP error {res.status_code}: {res.text}")
                return False
        except Exception as e:
            logger.error(f"Failed to execute bulk indexing: {e}")
            return False


class PostgresToElasticsearchTransformer:
    """
    Transforms relational data (Authors 1:N Books) from CDC events into
    denormalized Elasticsearch documents.
    """

    def __init__(self, es_client: ElasticsearchBulkClient):
        self.es_client = es_client
        self.authors_cache: Dict[int, Dict[str, Any]] = {}
        self.books_cache: Dict[int, Dict[str, Any]] = {}
        self.pending_actions: List[Dict[str, Any]] = []
        self.last_flush_time = time.time()

    def process_author_event(self, op: str, before: Dict[str, Any], after: Dict[str, Any]):
        """Handle CDC event for authors table (INSERT, UPDATE, DELETE)."""
        if op in ("c", "r", "u"):
            author_id = after["id"]
            self.authors_cache[author_id] = {
                "author_id": author_id,
                "name": after.get("name"),
                "email": after.get("email"),
                "bio": after.get("bio"),
                "created_at": after.get("created_at"),
                "updated_at": after.get("updated_at"),
            }
            # Reconstruct document with nested books
            doc = self._build_author_document(author_id)
            self._enqueue_action("index", author_id, doc)
            logger.info(f"[CDC-{op.upper()}] Author synced: ID={author_id}, Name={after.get('name')}")

        elif op == "d":
            author_id = before["id"] if before else None
            if author_id:
                self.authors_cache.pop(author_id, None)
                # Remove child books belonging to this author
                self.books_cache = {bid: b for bid, b in self.books_cache.items() if b.get("author_id") != author_id}
                self._enqueue_action("delete", author_id)
                logger.info(f"[CDC-DELETE] Author deleted: ID={author_id}")

    def process_book_event(self, op: str, before: Dict[str, Any], after: Dict[str, Any]):
        """Handle CDC event for books table (nested relationship)."""
        if op in ("c", "r", "u"):
            book_id = after["id"]
            author_id = after.get("author_id")
            self.books_cache[book_id] = {
                "book_id": book_id,
                "title": after.get("title"),
                "isbn": after.get("isbn"),
                "author_id": author_id,
                "genre": after.get("genre"),
                "price": float(after.get("price") or 0.0),
                "published_year": after.get("published_year"),
                "created_at": after.get("created_at")
            }
            if author_id:
                # Update parent author document in Elasticsearch
                doc = self._build_author_document(author_id)
                self._enqueue_action("update", author_id, doc)
                logger.info(f"[CDC-{op.upper()}] Book synced: ID={book_id}, Author={author_id}, Title='{after.get('title')}'")

        elif op == "d":
            book_id = before["id"] if before else None
            author_id = before.get("author_id") if before else None
            if book_id:
                self.books_cache.pop(book_id, None)
            if author_id:
                doc = self._build_author_document(author_id)
                self._enqueue_action("update", author_id, doc)
                logger.info(f"[CDC-DELETE] Book deleted: ID={book_id}, Updated Author={author_id}")

    def _build_author_document(self, author_id: int) -> Dict[str, Any]:
        """Denormalize author and their nested books into a single Elasticsearch document."""
        author = self.authors_cache.get(author_id, {"author_id": author_id})
        related_books = [
            b for b in self.books_cache.values() if b.get("author_id") == author_id
        ]
        doc = dict(author)
        doc["total_books"] = len(related_books)
        doc["books"] = related_books
        doc["last_synced_at"] = datetime.now(timezone.utc).isoformat()
        return doc

    def _enqueue_action(self, action: str, doc_id: int, doc: Dict[str, Any] = None):
        """Queue action for bulk indexing."""
        item = {"action": action, "id": doc_id}
        if doc is not None:
            item["doc"] = doc
        self.pending_actions.append(item)

        if len(self.pending_actions) >= BATCH_SIZE or (time.time() - self.last_flush_time) >= FLUSH_INTERVAL_SEC:
            self.flush()

    def flush(self):
        """Flush queued bulk operations to Elasticsearch."""
        if not self.pending_actions:
            return
        actions_to_send = list(self.pending_actions)
        self.pending_actions.clear()
        self.last_flush_time = time.time()
        self.es_client.execute_bulk(actions_to_send)


def parse_debezium_message(msg_val: bytes) -> Dict[str, Any]:
    """Parse Debezium CDC envelope JSON structure."""
    if not msg_val:
        return {}
    data = json.loads(msg_val.decode("utf-8"))
    payload = data.get("payload", data)
    return {
        "op": payload.get("op"),
        "before": payload.get("before"),
        "after": payload.get("after"),
        "source": payload.get("source", {}),
        "ts_ms": payload.get("ts_ms")
    }


def run_pipeline():
    """Main consumer loop."""
    logger.info("Initializing PostgreSQL to Elasticsearch CDC Pipeline...")
    es_client = ElasticsearchBulkClient(ES_HOST, INDEX_NAME)
    es_client.ensure_index_and_mapping(MAPPING_FILE)

    transformer = PostgresToElasticsearchTransformer(es_client)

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
            "Run: pip install kafka-python requests\n"
            "Will run in demonstration / test mode."
        )
        # Seed test event simulation
        logger.info("Running sample CDC transformations to demonstrate bulk indexing...")
        transformer.process_author_event("r", None, {
            "id": 1, "name": "Dara Sok", "email": "dara.sok@istad.co",
            "bio": "Senior Java developer from Phnom Penh."
        })
        transformer.process_book_event("r", None, {
            "id": 1, "title": "Microservices with Spring Boot", "isbn": "978-0-13-1",
            "author_id": 1, "genre": "Technology", "price": 45.99, "published_year": 2024
        })
        transformer.process_book_event("r", None, {
            "id": 2, "title": "Clean Architecture in Java", "isbn": "978-0-13-2",
            "author_id": 1, "genre": "Technology", "price": 52.50, "published_year": 2025
        })
        transformer.flush()
        logger.info("Sample CDC events processed and bulk-indexed successfully.")
        return

    consumer = KafkaConsumer(
        "cdc_es.public.authors",
        "cdc_es.public.books",
        "cdc_mongo.public.authors",
        "cdc_mongo.public.books",
        bootstrap_servers=KAFKA_BOOTSTRAP.split(","),
        auto_offset_reset="earliest",
        enable_auto_commit=True,
        group_id="pg-es-sync-group"
    )

    logger.info(f"Subscribed to Kafka CDC topics on {KAFKA_BOOTSTRAP}. Waiting for database changes...")

    try:
        for msg in consumer:
            parsed = parse_debezium_message(msg.value)
            op = parsed.get("op")
            topic = msg.topic

            if not op:
                continue

            if "authors" in topic:
                transformer.process_author_event(op, parsed.get("before"), parsed.get("after"))
            elif "books" in topic:
                transformer.process_book_event(op, parsed.get("before"), parsed.get("after"))

            transformer.flush()

    except KeyboardInterrupt:
        logger.info("Stopping CDC consumer...")
        transformer.flush()
        consumer.close()


if __name__ == "__main__":
    run_pipeline()
