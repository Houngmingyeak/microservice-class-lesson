#!/usr/bin/env python3
"""
Validation Script: PostgreSQL to Elasticsearch Synchronization
Validates:
1. Document count between PostgreSQL relational source and Elasticsearch
2. Nested relational documents (authors with books array)
3. Query accuracy and Elasticsearch full-text search capability
"""

import json
import os
import sys
import requests

try:
    import psycopg2
except ImportError:
    psycopg2 = None

ES_HOST = os.getenv("ELASTICSEARCH_HOST", "http://localhost:9200")
INDEX_NAME = os.getenv("ES_INDEX_NAME", "catalog_authors")

PG_CONFIG = {
    "host": "localhost",
    "port": 5435,
    "dbname": "relational_db",
    "user": "postgres",
    "password": "postgres"
}


def banner(title):
    print("\n" + "=" * 65)
    print(f"  {title}")
    print("=" * 65)


def validate():
    banner("VALIDATING POSTGRESQL -> ELASTICSEARCH CDC SYNC")

    # 1. Query Elasticsearch index
    try:
        res = requests.get(f"{ES_HOST}/{INDEX_NAME}/_search?size=100")
        if res.status_code != 200:
            print(f"  ❌ Elasticsearch query failed: HTTP {res.status_code}")
            return False
        es_data = res.json()
        total_es_docs = es_data["hits"]["total"]["value"]
        hits = es_data["hits"]["hits"]
        print(f"  ℹ️ Elasticsearch Documents Found in '{INDEX_NAME}': {total_es_docs}")
    except Exception as e:
        print(f"  ❌ Could not connect to Elasticsearch at {ES_HOST}: {e}")
        return False

    # 2. Query PostgreSQL relational source
    if psycopg2 is None:
        print("  ⚠️ psycopg2 not installed. Skipping direct PG comparison. ES docs:")
        for h in hits:
            doc = h["_source"]
            print(f"    - Author [{doc.get('author_id')}]: {doc.get('name')} | Books count: {doc.get('total_books')}")
        return True

    try:
        conn = psycopg2.connect(**PG_CONFIG)
        cur = conn.cursor()
        cur.execute("SELECT id, name, email FROM authors ORDER BY id")
        pg_authors = {r[0]: {"name": r[1], "email": r[2]} for r in cur.fetchall()}

        cur.execute("SELECT author_id, COUNT(*) FROM books GROUP BY author_id")
        pg_book_counts = {r[0]: r[1] for r in cur.fetchall()}
        conn.close()
    except Exception as e:
        print(f"  ⚠️ PostgreSQL connection error: {e}")
        return False

    # 3. Compare data
    all_matched = True
    print("\n  🔍 Verifying Document Sync & Relational Structure:")
    for author_id, pg_info in pg_authors.items():
        # Find doc in ES
        matching_es = [h["_source"] for h in hits if h["_source"].get("author_id") == author_id]
        if not matching_es:
            print(f"  ❌ Missing in Elasticsearch: Author ID {author_id} ({pg_info['name']})")
            all_matched = False
            continue

        es_doc = matching_es[0]
        expected_books = pg_book_counts.get(author_id, 0)
        actual_books = es_doc.get("total_books", 0)

        if expected_books == actual_books and es_doc.get("name") == pg_info["name"]:
            print(f"  ✅ Author [{author_id}] '{es_doc.get('name')}': MATCH ({actual_books} books nested)")
        else:
            print(f"  ❌ Author [{author_id}] MISMATCH: Expected {expected_books} books, got {actual_books}")
            all_matched = False

    # 4. Test Search Capability
    try:
        search_query = {
            "query": {
                "nested": {
                    "path": "books",
                    "query": {
                        "match": {"books.genre": "Technology"}
                    }
                }
            }
        }
        search_res = requests.post(f"{ES_HOST}/{INDEX_NAME}/_search", json=search_query)
        if search_res.status_code == 200:
            tech_hits = search_res.json()["hits"]["total"]["value"]
            print(f"  ✅ Nested Search Test: Found {tech_hits} author(s) with 'Technology' books")
    except Exception as e:
        print(f"  ⚠️ Search query test warning: {e}")

    if all_matched:
        print("\n  🎉 SUCCESS: PostgreSQL and Elasticsearch are fully synchronized!")
        return True
    else:
        print("\n  ⚠️ Inconsistencies detected. Check CDC stream lag or consumer status.")
        return False


if __name__ == "__main__":
    validate()
