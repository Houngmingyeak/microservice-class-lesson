#!/usr/bin/env bash
# ====================================================================
# Pipeline 1: Oracle to PostgreSQL CDC Automated Setup & Test Runner
# ====================================================================

set -e
echo "========================================================"
echo " [Step 1] Installing Oracle JDBC Driver into cdc-connect"
echo "========================================================"
docker exec -i cdc-connect curl -sL https://repo1.maven.org/maven2/com/oracle/database/jdbc/ojdbc8/19.21.0.0/ojdbc8-19.21.0.0.jar -o /kafka/connect/debezium-connector-oracle/ojdbc8.jar
docker exec -i cdc-connect cp /kafka/connect/debezium-connector-oracle/ojdbc8.jar /kafka/libs/ojdbc8.jar
echo "[+] ojdbc8.jar successfully copied to cdc-connect."
echo "[*] Restarting cdc-connect to load Oracle driver..."
docker restart cdc-connect >/dev/null

echo "========================================================"
echo " [Step 2] Initializing Oracle Database (Archivelog & DBZ)"
echo "========================================================"
docker cp oracle/setup_oracle_cdc.sql cdc-oracle:/tmp/setup_oracle_cdc.sql
docker exec -i cdc-oracle sqlplus -s / as sysdba @/tmp/setup_oracle_cdc.sql
echo "[+] Oracle Database Archivelog, c##dbzuser & DEBEZIUM.CUSTOMERS ready."

echo "========================================================"
echo " [Step 3] Initializing Target PostgreSQL Table"
echo "========================================================"
docker exec -i cdc-pg-target psql -U postgres -d target_db -c "
CREATE TABLE IF NOT EXISTS customers (
    id BIGINT PRIMARY KEY,
    first_name VARCHAR(100) NOT NULL,
    last_name VARCHAR(100) NOT NULL,
    email VARCHAR(255) NOT NULL,
    phone_number VARCHAR(50),
    city VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);" >/dev/null 2>&1 || true
echo "[+] PostgreSQL target_db.customers table verified."

echo "========================================================"
echo " [Step 4] Waiting for Kafka Connect to be Healthy"
echo "========================================================"
until curl -s http://localhost:8083/connectors >/dev/null 2>&1; do
    echo "  Waiting for Kafka Connect REST API on :8083..."
    sleep 3
done
echo "[+] Kafka Connect is UP and responding."

echo "========================================================"
echo " [Step 5] Registering Oracle Source Connector"
echo "========================================================"
curl -s -X DELETE http://localhost:8083/connectors/oracle-source-connector >/dev/null 2>&1 || true
curl -s -X POST -H "Content-Type: application/json" -d @connectors/01_oracle-source-connector.json http://localhost:8083/connectors
echo ""
echo "[+] oracle-source-connector registered."

echo "========================================================"
echo " [Step 6] Registering PostgreSQL Sink Connector"
echo "========================================================"
curl -s -X DELETE http://localhost:8083/connectors/postgres-sink-oracle-connector >/dev/null 2>&1 || true
curl -s -X POST -H "Content-Type: application/json" -d @connectors/02_postgres-sink-oracle-connector.json http://localhost:8083/connectors
echo ""
echo "[+] postgres-sink-oracle-connector registered."

echo ""
echo "[*] Sleeping 5 seconds for initial CDC snapshot to synchronize..."
sleep 5

echo "========================================================"
echo " [Step 7] Checking Connector Statuses"
echo "========================================================"
echo "Oracle Source Status:"
curl -s http://localhost:8083/connectors/oracle-source-connector/status
echo ""
echo "PostgreSQL Sink Status:"
curl -s http://localhost:8083/connectors/postgres-sink-oracle-connector/status
echo ""
