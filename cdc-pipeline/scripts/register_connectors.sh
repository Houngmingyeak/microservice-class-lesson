#!/bin/bash
# ============================================================
# Register All Kafka Connect CDC Connectors (3 Pipelines)
# Bash Script
# ============================================================

set -e

CONNECT_URL="http://localhost:8083/connectors"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONNECTORS_DIR="$SCRIPT_DIR/../connectors"

echo "=========================================================="
echo "   REGISTERING ALL DEBEZIUM CDC CONNECTORS (3 Pipelines)  "
echo "=========================================================="

# Wait for Kafka Connect to be ready
echo -e "\n[0] Waiting for Kafka Connect to be ready..."
for i in $(seq 1 30); do
  STATUS=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:8083/ 2>/dev/null || true)
  if [ "$STATUS" = "200" ]; then
    echo "    Kafka Connect is READY!"
    break
  fi
  echo "    Not ready yet... retrying in 10s ($i/30)"
  sleep 10
done

register() {
  local name="$1"
  local file="$2"
  echo -e "\n[$name]"
  RESPONSE=$(curl -s -w "\n%{http_code}" -X POST -H "Content-Type: application/json" --data @"$file" "$CONNECT_URL" 2>/dev/null)
  HTTP_CODE=$(echo "$RESPONSE" | tail -1)
  BODY=$(echo "$RESPONSE" | head -n -1)

  if [ "$HTTP_CODE" = "201" ]; then
    echo "  [OK] Registered successfully."
  elif [ "$HTTP_CODE" = "409" ]; then
    echo "  [SKIP] Already exists."
  else
    echo "  [WARN] HTTP $HTTP_CODE — $BODY"
  fi
}

# PIPELINE 1: Oracle → PostgreSQL
echo -e "\n--- PIPELINE 1: Oracle to PostgreSQL ---"
register "Oracle Source"        "$CONNECTORS_DIR/01_oracle-source-connector.json"
register "PG Sink (Oracle)"     "$CONNECTORS_DIR/02_postgres-sink-oracle-connector.json"

# PIPELINE 2: CSV → Source PG → Target PG
echo -e "\n--- PIPELINE 2: CSV to PostgreSQL (via Source PG CDC) ---"
register "PG Source (CSV)"      "$CONNECTORS_DIR/03_pg-source-csv-connector.json"
register "PG Sink (CSV)"        "$CONNECTORS_DIR/04_pg-sink-csv-connector.json"

# PIPELINE 3: PostgreSQL → MongoDB
echo -e "\n--- PIPELINE 3: PostgreSQL to MongoDB ---"
register "PG Source (Mongo)"    "$CONNECTORS_DIR/05_pg-source-mongo-connector.json"
register "MongoDB Sink (Authors)" "$CONNECTORS_DIR/06_mongo-sink-authors-connector.json"
register "MongoDB Sink (Books)"   "$CONNECTORS_DIR/07_mongo-sink-books-connector.json"

# PIPELINE 4: PostgreSQL → Elasticsearch
echo -e "\n--- PIPELINE 4: PostgreSQL to Elasticsearch ---"
register "PG Source (ES)"       "$CONNECTORS_DIR/08_pg-source-elasticsearch-connector.json"
register "Elasticsearch Sink"   "$CONNECTORS_DIR/09_elasticsearch-sink-connector.json"

# PIPELINE 5: PostgreSQL → Oracle
echo -e "\n--- PIPELINE 5: PostgreSQL to Oracle ---"
register "PG Source (Oracle)"   "$CONNECTORS_DIR/10_pg-source-oracle-connector.json"
register "Oracle Sink"          "$CONNECTORS_DIR/11_oracle-sink-connector.json"

# PIPELINE 6: PostgreSQL → Iceberg Lakehouse (RustFS)
echo -e "\n--- PIPELINE 6: PostgreSQL to Iceberg Lakehouse (RustFS) ---"
register "PG Source (Iceberg)"  "$CONNECTORS_DIR/12_pg-source-iceberg-connector.json"
register "Iceberg Sink"         "$CONNECTORS_DIR/13_iceberg-sink-connector.json"

# STATUS
echo -e "\n=========================================================="
echo "  CONNECTOR STATUS"
echo "=========================================================="
curl -s "$CONNECT_URL" | jq -r '.[]' | while read c; do
  STATE=$(curl -s "$CONNECT_URL/$c/status" | jq -r '.connector.state')
  echo "  [$STATE] $c"
done
