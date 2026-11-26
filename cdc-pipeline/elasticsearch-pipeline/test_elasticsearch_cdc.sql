-- ============================================================
-- TEST SCRIPT: PostgreSQL to Elasticsearch CDC Events (Demo Set)
-- Execute against postgres-mongo-source (relational_db, port 5435)
-- ============================================================

-- 1. INSERT a new author and books (Nested 1:N Document in Elasticsearch)
INSERT INTO authors (id, name, email, bio)
VALUES (7, 'Rathana Chea', 'rathana.chea@istad.co', 'AI Engineer and Elasticsearch Data Architect from Phnom Penh.');

INSERT INTO books (id, title, isbn, author_id, genre, published_year, price)
VALUES 
  (15, 'Designing Elasticsearch for Big Data', '978-0-19-1', 7, 'Data Science', 2026, 64.50),
  (16, 'Deep Learning with Python and PyTorch', '978-0-19-2', 7, 'Artificial Intelligence', 2026, 49.00);

-- 2. UPDATE existing author and book (Real-time ES Sync)
UPDATE authors
SET bio = 'Lead AI Researcher & Speaker at Tech Summit 2026',
    updated_at = CURRENT_TIMESTAMP
WHERE id = 7;

UPDATE books
SET price = 39.99,
    updated_at = CURRENT_TIMESTAMP
WHERE id = 15;

-- 3. DELETE (Removes document from Elasticsearch with cascade)
DELETE FROM authors WHERE id = 7;
