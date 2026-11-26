#!/bin/bash
# ============================================================
# Re-register and Fix MongoDB CDC Connectors
# ============================================================

CONNECT_URL="http://localhost:8083/connectors"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$SCRIPT_DIR/.."
CONNECTORS_DIR="$ROOT_DIR/connectors"

echo "=========================================================="
echo "    RE-REGISTERING MONGODB CDC CONNECTORS (Pipeline 3)   "
echo "=========================================================="

# 1. Delete existing mongo sink connectors
echo -e "\n[1] Removing existing mongo sink connectors..."
curl -s -X DELETE "$CONNECT_URL/mongo-sink-authors-connector" 2>/dev/null || true
curl -s -X DELETE "$CONNECT_URL/mongo-sink-books-connector" 2>/dev/null || true
sleep 2

# 2. Re-create connectors with fixed configuration
echo -e "\n[2] Registering mongo-sink-authors-connector..."
curl -s -X POST -H "Content-Type: application/json" \
  --data @"$CONNECTORS_DIR/06_mongo-sink-authors-connector.json" \
  "$CONNECT_URL"
echo ""

echo -e "\n[3] Registering mongo-sink-books-connector..."
curl -s -X POST -H "Content-Type: application/json" \
  --data @"$CONNECTORS_DIR/07_mongo-sink-books-connector.json" \
  "$CONNECT_URL"
echo ""

# 3. Wait and check status
sleep 4
echo -e "\n[4] Checking Connector & Task Status:"
for c in pg-source-mongo-authors-connector mongo-sink-authors-connector mongo-sink-books-connector; do
  STATUS=$(curl -s "$CONNECT_URL/$c/status" 2>/dev/null)
  C_STATE=$(echo "$STATUS" | grep -o '"state":"[^"]*"' | head -1 | cut -d'"' -f4)
  T_STATE=$(echo "$STATUS" | grep -o '"state":"[^"]*"' | tail -1 | cut -d'"' -f4)
  echo "  * $c -> Connector: [$C_STATE], Task: [$T_STATE]"
  if [ "$T_STATE" = "FAILED" ]; then
    echo "    [ERROR TRACE]: $(echo "$STATUS" | grep -o '"trace":"[^"]*"' | head -1)"
  fi
done

# 4. Check MongoDB databases & collections
echo -e "\n[5] Checking MongoDB Databases & Collections:"
docker exec -i cdc-mongodb mongosh -u mongod -p mongod --quiet --eval "
  print('--- All Databases in MongoDB ---');
  db.adminCommand('listDatabases').databases.forEach(d => print('  * ' + d.name + ' (' + d.sizeOnDisk + ' bytes)'));
  print('--- Authors in cdc_library ---');
  printjson(db.getSiblingDB('cdc_library').authors.find().toArray());
  print('--- Books in cdc_library ---');
  printjson(db.getSiblingDB('cdc_library').books.find().toArray());
"

echo -e "\n=========================================================="
echo "  DONE! Refresh IntelliJ Database Tool to see cdc_library"
echo "=========================================================="
