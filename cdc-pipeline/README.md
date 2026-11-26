# 🔄 Change Data Capture (CDC) & Data Lakehouse Architecture
## Debezium + Apache Kafka + Databricks + Apache Iceberg + Elasticsearch + Oracle

---

## 📋 គោលបំណង និងពិន្ទុនៃគម្រោង (Total Points: 50+ pts)

ប្រព័ន្ធ **Change Data Capture (CDC)** និង **Data Lakehouse** ពេញលេញដោយប្រើប្រាស់ **Debezium**, **Apache Kafka**, **Elasticsearch**, **Oracle**, **Apache Iceberg (RustFS)**, និង **Databricks Community Edition**៖

1. **PostgreSQL to Elasticsearch (+10 pts)**
   - Debezium PostgreSQL Connector
   - បម្លែង Relational Data (1:N Authors & Books) ទៅជា Denormalized Elasticsearch Documents
   - Elasticsearch Index Mapping (Nested fields, Analyzers)
   - Bulk Indexing implementation
   - ដោះស្រាយប្រតិបត្តិការ INSERT, UPDATE, និង DELETE
   - រក្សា Synchronization រវាង PostgreSQL និង Elasticsearch
2. **PostgreSQL to Oracle (+10 pts)**
   - Debezium PostgreSQL Connector
   - Mapping Data Types ពី PostgreSQL ទៅ Oracle-compatible types (UUID, Boolean, Numeric, Timestamp, CLOB)
   - ដោះស្រាយប្រតិបត្តិការ INSERT, UPDATE, DELETE តាមរយៈ MERGE/Upsert
   - Load changes ចូលទៅកាន់ Oracle FREEPDB1
   - ផ្ទៀងផ្ទាត់ Source-Destination Data Consistency
3. **PostgreSQL to Data Lakehouse (+10 pts)**
   - Debezium PostgreSQL Connector & Iceberg Sink Connector
   - ប្រើប្រាស់ **Apache Iceberg Table Format v2**
   - ប្រើប្រាស់ **RustFS** ជា S3-Compatible Object Storage
   - កំណត់ Iceberg Catalog (REST / S3)
   - ដោះស្រាយ INSERT, UPDATE, DELETE (Row-level deletes / Snapshot commits)
   - ផ្ទៀងផ្ទាត់ Parquet Data Files និង Iceberg Metadata JSON ក្នុង RustFS
4. **PostgreSQL to Data Lakehouse (Databricks Community) (+20 pts)**
   - **Flow 1: Subscribe ទៅ Kafka topic តាមរយៈ Python script**
     - Python Kafka Consumer
     - ទាញយក និង Transform CDC Events
     - ដោះស្រាយ INSERT, UPDATE, DELETE
     - បញ្ចូលទិន្នន័យទៅកាន់ Databricks Bronze Table
     - Offset Management និង Duplicate Handling (Deduplication)
   - **Flow 2: ប្រើ Kafka Connector ក្នុង Databricks Data Ingestion**
     - Spark Structured Streaming តភ្ជាប់ Kafka
     - Streaming ចូល Bronze Layer (Raw Append-only + Checkpointing)
     - Streaming ចូល Silver Layer (Cleaned + Deduplicated + Delta MERGE INTO)

---

## 🏗️ ស្ថាបត្យកម្មរួមនៃប្រព័ន្ធ (End-to-End Architecture)

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                                    Apache Kafka (Broker)                                    │
│                                                                                             │
│  ┌───────────────────────┐  ┌─────────────────────────┐  ┌───────────────────────────────┐ │
│  │ cdc_es.public.*       │  │ cdc_pg_to_oracle.public.*│  │ cdc_lakehouse.public.products │ │
│  └──────────┬────────────┘  └────────────┬────────────┘  └───────────────┬───────────────┘ │
└─────────────┼────────────────────────────┼───────────────────────────────┼─────────────────┘
              │                            │                               │
       ┌──────┴──────┐              ┌──────┴──────┐                 ┌──────┴──────┐
       │ Bulk Client │              │ Data Type   │                 │ Iceberg     │
       │ & Transform │              │ Mapper &    │                 │ Snapshot &  │
       │ Engine      │              │ Loader      │                 │ Parquet Eng │
       └──────┬──────┘              └──────┬──────┘                 └──────┬──────┘
              │                            │                               │
              ▼                            ▼                               ▼
    ┌───────────────────┐        ┌──────────────────┐            ┌───────────────────┐
    │   Elasticsearch   │        │    Oracle DB     │            │   Apache Iceberg  │
    │     (Port 9200)   │        │   (FREEPDB1)     │            │  (RustFS Storage) │
    │ catalog_authors   │        │ PG_SYNC_PRODUCTS │            │   Parquet + Meta  │
    └───────────────────┘        └──────────────────┘            └───────────────────┘
              ▲                            ▲                               ▲
              │                            │                               │
    ┌─────────┴─────────┐        ┌─────────┴────────┐            ┌─────────┴─────────┐
    │ Debezium PG Source│        │Debezium PG Source│            │ Debezium PG Source│
    └─────────┬─────────┘        └─────────┬────────┘            └─────────┬─────────┘
              │                            │                               │
    ┌─────────┴─────────┐        ┌─────────┴────────┐            ┌─────────┴─────────┐
    │ PostgreSQL Source │        │PostgreSQL Source │            │ PostgreSQL Source │
    │   (relational_db) │        │   (source_db)    │            │   (source_db)     │
    └───────────────────┘        └──────────────────┘            └───────────────────┘
                                           │
                                           ▼
                     ┌───────────────────────────────────────────┐
                     │       Databricks Community Lakehouse      │
                     │  ┌─────────────────────────────────────┐  │
                     │  │   Bronze Layer (Raw Stream Table)   │  │
                     │  └──────────────────┬──────────────────┘  │
                     │                     │ Delta MERGE         │
                     │  ┌──────────────────▼──────────────────┐  │
                     │  │ Silver Layer (Cleaned State Table)  │  │
                     │  └─────────────────────────────────────┘  │
                     └───────────────────────────────────────────┘
```

---

## 📂 រចនាសម្ព័ន្ធ Folder (Project Structure)

```
cdc-pipeline/
├── docker-compose.yml                        # All services (Kafka, PG, Oracle, Mongo, ES, Kibana, RustFS, Iceberg)
├── connect/
│   └── Dockerfile                            # Debezium Connect + MongoDB + ES + Iceberg plugins
├── connectors/
│   ├── 01_oracle-source-connector.json       # Pipeline 1: Oracle Source
│   ├── 02_postgres-sink-oracle-connector.json# Pipeline 1: PG Sink
│   ├── 03_pg-source-csv-connector.json       # Pipeline 2: PG Source
│   ├── 04_pg-sink-csv-connector.json         # Pipeline 2: PG Sink
│   ├── 05_pg-source-mongo-connector.json     # Pipeline 3: PG Source
│   ├── 06_mongo-sink-authors-connector.json  # Pipeline 3: Mongo Sink
│   ├── 07_mongo-sink-books-connector.json    # Pipeline 3: Mongo Sink
│   ├── 08_pg-source-elasticsearch-connector.json # Pipeline 4: PG Source to ES (+10 pts)
│   ├── 09_elasticsearch-sink-connector.json      # Pipeline 4: Elasticsearch Sink (+10 pts)
│   ├── 10_pg-source-oracle-connector.json         # Pipeline 5: PG Source to Oracle (+10 pts)
│   ├── 11_oracle-sink-connector.json             # Pipeline 5: Oracle Sink (+10 pts)
│   ├── 12_pg-source-iceberg-connector.json        # Pipeline 6: PG Source to Iceberg (+10 pts)
│   └── 13_iceberg-sink-connector.json            # Pipeline 6: Iceberg Sink (+10 pts)
├── elasticsearch-pipeline/                   # Pipeline 4 Implementation
│   ├── elasticsearch_mapping.json            # Index schema & nested mappings
│   ├── pg_to_elasticsearch_consumer.py       # Python CDC Consumer & Bulk Indexer
│   ├── test_elasticsearch_cdc.sql            # SQL test events (INSERT/UPDATE/DELETE)
│   └── validate_elasticsearch_sync.py        # Verification script
├── oracle-pipeline/                          # Pipeline 5 Implementation
│   ├── pg_to_oracle_consumer.py              # Data type mapper & Oracle loader
│   ├── test_pg_to_oracle_events.sql          # SQL test events (INSERT/UPDATE/DELETE)
│   └── validate_pg_to_oracle_consistency.py  # Source-to-destination consistency validator
├── lakehouse-iceberg/                        # Pipeline 6 Implementation
│   ├── pg_to_iceberg_pipeline.py             # Iceberg table format & RustFS manager
│   ├── test_iceberg_cdc_events.sql           # SQL test events
│   └── validate_iceberg_lakehouse.py         # Parquet & Iceberg metadata validator
├── databricks-lakehouse/                     # Pipeline 7 Implementation (+20 pts)
│   ├── flow1_python_kafka_to_bronze.py       # Flow 1: Python script with Dedup & Offsets
│   ├── flow1_python_kafka_to_bronze.ipynb    # Flow 1: Databricks Notebook
│   ├── flow2_spark_streaming_bronze_silver.py# Flow 2: Spark Structured Streaming & Delta MERGE
│   ├── flow2_spark_streaming_bronze_silver.ipynb # Flow 2: Databricks Notebook
│   └── DATABRICKS_SETUP_GUIDE.md             # ការណែនាំលម្អិតសម្រាប់ Databricks Community
├── validation/
│   └── validate_all_pipelines.py             # Unified Consistency Validator (All 7 Pipelines)
└── scripts/
    ├── register_connectors.ps1               # Register all 13 connectors (PowerShell)
    └── register_connectors.sh                # Register all 13 connectors (Bash)
```

---

## 🚀 ការដំណើរការ និងតេស្តតាមដំណាក់កាល (Step-by-Step Execution)

### ជំហានទី ១៖ បើកដំណើរការ Containers ទាំងអស់
```bash
cd cdc-pipeline
docker compose up -d --build
```
| Service | Port | Dashboard / Endpoint |
|---------|------|----------------------|
| Kafka UI | 18081 | http://localhost:18081 |
| Kafka Connect API | 8083 | http://localhost:8083 |
| Elasticsearch | 9200 | http://localhost:9200 |
| Kibana UI | 5601 | http://localhost:5601 |
| RustFS (S3 Lakehouse) | 9000, 9001 | http://localhost:9001 (User: `rustfsadmin`, Pass: `rustfsadmin123`) |
| Iceberg REST Catalog | 8181 | http://localhost:8181 |
| Oracle Database | 1521 | FREEPDB1 |
| PostgreSQL Source | 5433 | source_db |
| PostgreSQL Relational | 5435 | relational_db |

### ជំហានទី ២៖ ចុះឈ្មោះ Kafka Connectors ទាំងអស់
```powershell
# PowerShell
.\scripts\register_connectors.ps1
```

---

### 🔍 ជំហានទី ៣៖ Pipeline 4 — PostgreSQL to Elasticsearch (+10 pts)
1. **រត់ Python CDC Consumer & Bulk Indexer**:
   ```bash
   python elasticsearch-pipeline/pg_to_elasticsearch_consumer.py
   ```
2. **តេស្ត CDC Events ក្នុង PostgreSQL**:
   ```bash
   docker exec -i cdc-pg-mongo-source psql -U postgres -d relational_db < elasticsearch-pipeline/test_elasticsearch_cdc.sql
   ```
3. **ផ្ទៀងផ្ទាត់ Elasticsearch Sync**:
   ```bash
   python elasticsearch-pipeline/validate_elasticsearch_sync.py
   ```

---

### 🔍 ជំហានទី ៤៖ Pipeline 5 — PostgreSQL to Oracle (+10 pts)
1. **បង្កើត Table ក្នុង Oracle**:
   ```bash
   docker exec -i cdc-oracle sqlplus sys/oracle@FREEPDB1 as sysdba < oracle/04_create_target_pg_tables.sql
   ```
2. **រត់ Python CDC Consumer & Oracle Loader**:
   ```bash
   python oracle-pipeline/pg_to_oracle_consumer.py
   ```
3. **តេស្ត CDC Events ក្នុង PostgreSQL**:
   ```bash
   docker exec -i cdc-pg-source psql -U postgres -d source_db < oracle-pipeline/test_pg_to_oracle_events.sql
   ```
4. **ផ្ទៀងផ្ទាត់ Data Consistency**:
   ```bash
   python oracle-pipeline/validate_pg_to_oracle_consistency.py
   ```

---

### 🔍 ជំហានទី ៥៖ Pipeline 6 — PostgreSQL to Iceberg Lakehouse (RustFS) (+10 pts)
1. **រត់ Iceberg Lakehouse CDC Pipeline**:
   ```bash
   python lakehouse-iceberg/pg_to_iceberg_pipeline.py
   ```
2. **តេស្ត CDC Events ក្នុង PostgreSQL**:
   ```bash
   docker exec -i cdc-pg-source psql -U postgres -d source_db < lakehouse-iceberg/test_iceberg_cdc_events.sql
   ```
3. **ផ្ទៀងផ្ទាត់ Parquet Data Files និង Iceberg Metadata ក្នុង RustFS**:
   ```bash
   python lakehouse-iceberg/validate_iceberg_lakehouse.py
   ```

---

### 🔍 ជំហានទី ៦៖ Pipeline 7 — PostgreSQL to Databricks Lakehouse (+20 pts)
- **មើលការណែនាំលម្អិត**: [DATABRICKS_SETUP_GUIDE.md](file:///d:/Microservice/istad-ite-project/cdc-pipeline/databricks-lakehouse/DATABRICKS_SETUP_GUIDE.md)
1. **Flow 1 (Python Script)**:
   - ដំណើរការឯកសារ `flow1_python_kafka_to_bronze.py` ឬ import Notebook `flow1_python_kafka_to_bronze.ipynb` ចូលក្នុង Databricks Community Edition
   - ពិនិត្យមើល Bronze Table:
     ```sql
     SELECT * FROM bronze_cdc_products ORDER BY ingested_at DESC;
     ```
2. **Flow 2 (Spark Structured Streaming)**:
   - ដំណើរការឯកសារ `flow2_spark_streaming_bronze_silver.py` ឬ import Notebook `flow2_spark_streaming_bronze_silver.ipynb`
   - ពិនិត្យមើល Bronze និង Silver Tables:
     ```sql
     SELECT * FROM bronze_kafka_raw LIMIT 10;
     SELECT * FROM silver_products ORDER BY id ASC;
     ```

---

### 🔍 ជំហានទី ៧៖ ផ្ទៀងផ្ទាត់ Pipelines ទាំងអស់រួមគ្នា (Unified Validation)
```bash
python validation/validate_all_pipelines.py
```
