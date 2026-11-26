# 📘 ការណែនាំការប្រើប្រាស់ Databricks Community Edition សម្រាប់ CDC Data Lakehouse
## PostgreSQL CDC → Apache Kafka → Databricks Medallion Lakehouse (Bronze & Silver)

---

## 🎯 គោលបំណងនៃលំហាត់ (+20 ពិន្ទុ)

ស្ថាបត្យកម្ម Data Lakehouse ទំនើបលើ **Databricks Community Edition** ដោយប្រើបច្ចេកទេស **Change Data Capture (CDC)** ពី PostgreSQL តាមរយៈ Apache Kafka៖
- **Flow 1**: Subscribe ទៅ Kafka topic តាមរយៈ **Python script** រួចបញ្ចូលទិន្នន័យទៅក្នុង **Bronze Table** (ដោះស្រាយ Offset Management និង Deduplication)
- **Flow 2**: ប្រើប្រាស់ **Kafka Connector** ជាមួយ **Spark Structured Streaming** ក្នុង Databricks ដើម្បីទាញទិន្នន័យទៅកាន់ **Bronze Layer** (Raw) និង **Silver Layer** (Cleaned & Merged State ដោយប្រើ `MERGE INTO` សម្រាប់ INSERT, UPDATE, DELETE)

---

## 🏗️ ស្ថាបត្យកម្ម Medallion Lakehouse

```
┌─────────────────┐       ┌─────────────────┐       ┌────────────────────────┐
│   PostgreSQL    │ ────> │  Debezium CDC   │ ────> │      Apache Kafka      │
│  (Database WAL) │       │   (Connector)   │       │  cdc_lakehouse.products│
└─────────────────┘       └─────────────────┘       └───────────┬────────────┘
                                                                │
                     ┌──────────────────────────────────────────┴──────────────────────────────────────────┐
                     │                                                                                     │
                     ▼ [Flow 1: Python Consumer]                                                           ▼ [Flow 2: Spark Structured Streaming]
          ┌───────────────────────┐                                                             ┌─────────────────────────────────────────┐
          │  Python Kafka Client  │                                                             │       Spark Structured Streaming        │
          │  - Offset Management  │                                                             │         format("kafka")                 │
          │  - Deduplication Check│                                                             └────────────────────┬────────────────────┘
          └──────────┬────────────┘                                                                                  │
                     │                                                      ┌────────────────────────────────────────┴────────────────────────────────────────┐
                     ▼                                                      ▼                                                                                 ▼
      ┌─────────────────────────────┐                    ┌─────────────────────────────────────┐                           ┌─────────────────────────────────────────────┐
      │     DELTA BRONZE TABLE      │                    │         DELTA BRONZE TABLE          │                           │             DELTA SILVER TABLE              │
      │   (Raw CDC Events Stream)   │                    │       (Append-only Raw Kafka)       │                           │        (Cleaned, Deduplicated State)        │
      │  - cdc_op, before, after    │                    │  - key, value, partition, offset    │                           │  - MERGE INTO (INSERT, UPDATE, DELETE)      │
      │  - ingested_at, lsn         │                    │  - Checkpointing for fault-tolerance│                           │  - Watermarking 10 mins                     │
      └─────────────────────────────┘                    └─────────────────────────────────────┘                           └─────────────────────────────────────────────┘
```

---

## 🚀 ជំហានអនុវត្តនៅលើ Databricks Community Edition

### ជំហានទី ១៖ បង្កើតគណនី Databricks Community (ឥតគិតថ្លៃ)
1. ចូលទៅកាន់គេហទំព័រ [https://community.cloud.databricks.com/](https://community.cloud.databricks.com/)
2. ចុះឈ្មោះគណនី Free Community Edition

### ជំហានទី ២៖ បង្កើត Compute Cluster
1. ចូលទៅកាន់ម៉ឺនុយ **Compute** នៅខាងឆ្វេងដៃ
2. ចុចប៊ូតុង **Create Compute**
3. ដាក់ឈ្មោះ Cluster (ឧទាហរណ៍ `cdc-lakehouse-cluster`)
4. ជ្រើសរើស **Databricks Runtime Version**: `14.3 LTS (Apache Spark 3.5.0, Scala 2.12)`
5. ចុច **Create Cluster** (រង់ចាំប្រហែល ២-៣ នាទីឱ្យ Cluster Active)

### ជំហានទី ៣៖ Import Notebooks ចូលក្នុង Workspace
1. ចូលទៅកាន់ម៉ឺនុយ **Workspace** -> **Users** -> ជ្រើសរើស Folder របស់អ្នក
2. ចុចសញ្ញាព្រួញចុះក្រោម (Dropdown) -> ជ្រើសរើស **Import**
3. Import ឯកសារទាំងពីរ៖
   - `flow1_python_kafka_to_bronze.ipynb`
   - `flow2_spark_streaming_bronze_silver.ipynb`

---

## 🔬 សេចក្ដីលម្អិតនៃ Flow ទាំងពីរ

### 🌊 Flow 1: Subscribe ទៅ Kafka topic តាមរយៈ Python Script
- **ឯកសារកូដ**: `flow1_python_kafka_to_bronze.py` និង `flow1_python_kafka_to_bronze.ipynb`
- **មុខងារស្នូល**:
  1. **Python Kafka Consumer**: តភ្ជាប់ទៅកាន់ Kafka CDC topic
  2. **Extract & Transform**: ទាញយក metadata `op`, `before`, `after`, `source.ts_ms`, `source.lsn`
  3. **Handle INSERT, UPDATE, DELETE**:
     - `c` (Create) / `r` (Read Snapshot) -> កត់ត្រាជា INSERT
     - `u` (Update) -> កត់ត្រា Previous និង Current State
     - `d` (Delete) -> កត់ត្រាជា Tombstone / Soft-Delete flag (`is_deleted = true`)
  4. **Offset Management**: រក្សាទុក checkpoint នៃ offset ទៅក្នុង file/storage ដើម្បីធានាថាមិនបាត់បង់ទិន្នន័យពេល Restart
  5. **Duplicate Handling**: ត្រួតពិនិត្យ fingerprint `(topic, partition, offset, entity_id, ts_ms)` ដើម្បីជៀសវាងការបញ្ចូលទិន្នន័យស្ទួន

### ⚡ Flow 2: ប្រើ Kafka Connector ក្នុង Databricks Data Ingestion (Spark Structured Streaming)
- **ឯកសារកូដ**: `flow2_spark_streaming_bronze_silver.py` និង `flow2_spark_streaming_bronze_silver.ipynb`
- **មុខងារស្នូល**:
  1. **Kafka as Data Source**:
     ```python
     spark.readStream.format("kafka") \
       .option("kafka.bootstrap.servers", "localhost:29093") \
       .option("subscribe", "cdc_lakehouse.public.products") \
       .load()
     ```
  2. **Bronze Layer**: ទទួល Raw Payload ទាំងអស់ក្នុងទម្រង់ Append-only រួមជាមួយ Kafka offset, partition, timestamp និងមាន `checkpointLocation`
  3. **Silver Layer (Transformation & Medallion)**:
     - ប្រើប្រាស់ `from_json` ជាមួយ strongly-typed schema
     - Watermarking: `.withWatermark("timestamp", "10 minutes")`
     - Deduplication: `.dropDuplicates(["id", "source_ts_ms"])`
     - **Delta Lake MERGE INTO**:
       - `whenNotMatchedInsert`: នៅពេល `op IN ('c', 'r')`
       - `whenMatchedUpdate`: នៅពេល `op = 'u'`
       - `whenMatchedDelete`: នៅពេល `op = 'd'`
  4. **Fault-Tolerance Checkpointing**: ការពារទិន្នន័យមិនឱ្យបាត់បង់ពេល Failover

---

## 📊 SQL Query សម្រាប់ផ្ទៀងផ្ទាត់ទិន្នន័យក្នុង Databricks

### 1. មើលទិន្នន័យក្នុង Bronze Table (Raw CDC Stream):
```sql
SELECT 
    cdc_op, 
    entity_id, 
    source_table, 
    kafka_offset, 
    ingested_at 
FROM bronze_cdc_products 
ORDER BY ingested_at DESC;
```

### 2. មើលទិន្នន័យក្នុង Silver Table (Cleaned & Synced Current State):
```sql
SELECT 
    id, 
    name, 
    category, 
    price, 
    stock_qty, 
    last_synced_at 
FROM silver_products 
ORDER BY id ASC;
```

---

## 💡 គន្លឹះតភ្ជាប់ Local Kafka ទៅកាន់ Databricks Community Cloud
ប្រសិនបើអ្នកចង់ឱ្យ Databricks Community Cloud តភ្ជាប់មកកាន់ Local Kafka របស់អ្នក៖
1. ប្រើប្រាស់ **ngrok**:
   ```bash
   ngrok tcp 29093
   ```
2. យក Forwarding URL (ឧទាហរណ៍ `0.tcp.ap.ngrok.io:12345`) ទៅដាក់ក្នុង `KAFKA_BOOTSTRAP` នៃ Notebook។
3. ឬក៏រត់កូដក្នុង **Simulation Mode** ដែលមានភ្ជាប់ស្រាប់នៅក្នុង Notebook ដើម្បីទទួលបានលទ្ធផលភ្លាមៗដោយពុំបាច់ប្រើ Public IP!
