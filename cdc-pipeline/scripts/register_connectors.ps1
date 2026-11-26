# ============================================================
# Register All Kafka Connect CDC Connectors (3 Pipelines)
# PowerShell Script
# ============================================================

$CONNECT_URL = "http://localhost:8083/connectors"
$HEADERS = @{ "Content-Type" = "application/json" }
$CONNECTORS_DIR = "$PSScriptRoot\..\connectors"

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "    REGISTERING ALL DEBEZIUM CDC CONNECTORS (3 Pipelines) " -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

# Wait for Kafka Connect to be ready
Write-Host "`n[0] Waiting for Kafka Connect to be ready..." -ForegroundColor Gray
$ready = $false
for ($i = 0; $i -lt 30; $i++) {
    try {
        $res = Invoke-RestMethod -Uri "http://localhost:8083/" -Method Get -ErrorAction Stop
        $ready = $true
        Write-Host "    Kafka Connect is READY!" -ForegroundColor Green
        break
    } catch {
        Write-Host "    Not ready yet... retrying in 10s ($($i+1)/30)" -ForegroundColor Yellow
        Start-Sleep -Seconds 10
    }
}
if (-not $ready) {
    Write-Host "[FAIL] Kafka Connect did not start in time." -ForegroundColor Red
    exit 1
}

# Function to register a connector
function Register-Connector {
    param([string]$Name, [string]$FilePath)
    Write-Host "`n[$Name]" -ForegroundColor Yellow
    $json = Get-Content -Raw -Path $FilePath
    try {
        $res = Invoke-RestMethod -Uri $CONNECT_URL -Method Post -Body $json -Headers $HEADERS -ErrorAction Stop
        Write-Host "  [OK] Registered successfully." -ForegroundColor Green
    } catch {
        $status = $_.Exception.Response.StatusCode.Value__
        if ($status -eq 409) {
            Write-Host "  [SKIP] Already exists." -ForegroundColor DarkYellow
        } else {
            Write-Host "  [WARN] $_" -ForegroundColor Red
        }
    }
}

# ===================== PIPELINE 1: Oracle → PostgreSQL =====================
Write-Host "`n--- PIPELINE 1: Oracle to PostgreSQL ---" -ForegroundColor Magenta
Register-Connector "Oracle Source"       "$CONNECTORS_DIR\01_oracle-source-connector.json"
Register-Connector "PG Sink (Oracle)"    "$CONNECTORS_DIR\02_postgres-sink-oracle-connector.json"

# ===================== PIPELINE 2: CSV → Source PG → Target PG =====================
Write-Host "`n--- PIPELINE 2: CSV to PostgreSQL (via Source PG CDC) ---" -ForegroundColor Magenta
Register-Connector "PG Source (CSV)"     "$CONNECTORS_DIR\03_pg-source-csv-connector.json"
Register-Connector "PG Sink (CSV)"       "$CONNECTORS_DIR\04_pg-sink-csv-connector.json"

# ===================== PIPELINE 3: PostgreSQL → MongoDB =====================
Write-Host "`n--- PIPELINE 3: PostgreSQL to MongoDB ---" -ForegroundColor Magenta
Register-Connector "PG Source (Mongo)"   "$CONNECTORS_DIR\05_pg-source-mongo-connector.json"
Register-Connector "MongoDB Sink (Authors)" "$CONNECTORS_DIR\06_mongo-sink-authors-connector.json"
Register-Connector "MongoDB Sink (Books)"   "$CONNECTORS_DIR\07_mongo-sink-books-connector.json"

# ===================== PIPELINE 4: PostgreSQL → Elasticsearch =====================
Write-Host "`n--- PIPELINE 4: PostgreSQL to Elasticsearch ---" -ForegroundColor Magenta
Register-Connector "PG Source (ES)"      "$CONNECTORS_DIR\08_pg-source-elasticsearch-connector.json"
Register-Connector "Elasticsearch Sink"  "$CONNECTORS_DIR\09_elasticsearch-sink-connector.json"

# ===================== PIPELINE 5: PostgreSQL → Oracle =====================
Write-Host "`n--- PIPELINE 5: PostgreSQL to Oracle ---" -ForegroundColor Magenta
Register-Connector "PG Source (Oracle)"  "$CONNECTORS_DIR\10_pg-source-oracle-connector.json"
Register-Connector "Oracle Sink"         "$CONNECTORS_DIR\11_oracle-sink-connector.json"

# ===================== PIPELINE 6: PostgreSQL → Iceberg Lakehouse (RustFS) =====================
Write-Host "`n--- PIPELINE 6: PostgreSQL to Iceberg Lakehouse (RustFS) ---" -ForegroundColor Magenta
Register-Connector "PG Source (Iceberg)" "$CONNECTORS_DIR\12_pg-source-iceberg-connector.json"
Register-Connector "Iceberg Sink"        "$CONNECTORS_DIR\13_iceberg-sink-connector.json"

# ===================== STATUS CHECK =====================
Write-Host "`n==========================================================" -ForegroundColor Cyan
Write-Host "  CONNECTOR STATUS" -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

try {
    $connectors = Invoke-RestMethod -Uri $CONNECT_URL -Method Get
    foreach ($c in $connectors) {
        $status = Invoke-RestMethod -Uri "$CONNECT_URL/$c/status" -Method Get
        $state = $status.connector.state
        $color = if ($state -eq "RUNNING") { "Green" } else { "Red" }
        Write-Host "  [$state] $c" -ForegroundColor $color
    }
} catch {
    Write-Host "  Could not fetch status: $_" -ForegroundColor Red
}
