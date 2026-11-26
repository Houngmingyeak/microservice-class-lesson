# ============================================================
# Re-register and Fix MongoDB CDC Connectors (PowerShell)
# ============================================================

$CONNECT_URL = "http://localhost:8083/connectors"
$HEADERS = @{ "Content-Type" = "application/json" }
$CONNECTORS_DIR = "$PSScriptRoot\..\connectors"

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "    RE-REGISTERING MONGODB CDC CONNECTORS (Pipeline 3)   " -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

# 1. Delete existing mongo sink connectors
Write-Host "`n[1] Removing existing mongo sink connectors..." -ForegroundColor Yellow
try { Invoke-RestMethod -Uri "$CONNECT_URL/mongo-sink-authors-connector" -Method Delete -ErrorAction SilentlyContinue } catch {}
try { Invoke-RestMethod -Uri "$CONNECT_URL/mongo-sink-books-connector" -Method Delete -ErrorAction SilentlyContinue } catch {}
Start-Sleep -Seconds 2

# 2. Re-create connectors with fixed configuration
Write-Host "`n[2] Registering mongo-sink-authors-connector..." -ForegroundColor Yellow
$jsonAuthors = Get-Content -Raw -Path "$CONNECTORS_DIR\06_mongo-sink-authors-connector.json"
Invoke-RestMethod -Uri $CONNECT_URL -Method Post -Body $jsonAuthors -Headers $HEADERS

Write-Host "`n[3] Registering mongo-sink-books-connector..." -ForegroundColor Yellow
$jsonBooks = Get-Content -Raw -Path "$CONNECTORS_DIR\07_mongo-sink-books-connector.json"
Invoke-RestMethod -Uri $CONNECT_URL -Method Post -Body $jsonBooks -Headers $HEADERS

# 3. Wait and check status
Start-Sleep -Seconds 4
Write-Host "`n[4] Checking Connector & Task Status:" -ForegroundColor Cyan
$connectors = @("pg-source-mongo-authors-connector", "mongo-sink-authors-connector", "mongo-sink-books-connector")
foreach ($c in $connectors) {
    try {
        $status = Invoke-RestMethod -Uri "$CONNECT_URL/$c/status" -Method Get
        $cState = $status.connector.state
        $tState = $status.tasks[0].state
        $color = if ($tState -eq "RUNNING") { "Green" } else { "Red" }
        Write-Host "  * $c -> Connector: [$cState], Task: [$tState]" -ForegroundColor $color
        if ($tState -eq "FAILED") {
            Write-Host "    [ERROR TRACE]: $($status.tasks[0].trace)" -ForegroundColor Red
        }
    } catch {
        Write-Host "  * $c -> Error getting status" -ForegroundColor Red
    }
}

# 4. Check MongoDB databases
Write-Host "`n[5] Checking MongoDB Databases:" -ForegroundColor Cyan
docker exec -i cdc-mongodb mongosh -u mongod -p mongod --quiet --eval "
  print('--- All Databases in MongoDB ---');
  db.adminCommand('listDatabases').databases.forEach(d => print('  * ' + d.name + ' (' + d.sizeOnDisk + ' bytes)'));
  print('--- Authors in cdc_library ---');
  printjson(db.getSiblingDB('cdc_library').authors.find().toArray());
  print('--- Books in cdc_library ---');
  printjson(db.getSiblingDB('cdc_library').books.find().toArray());
"

Write-Host "`n==========================================================" -ForegroundColor Cyan
Write-Host "  DONE! Refresh IntelliJ Database Tool to see cdc_library" -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan
