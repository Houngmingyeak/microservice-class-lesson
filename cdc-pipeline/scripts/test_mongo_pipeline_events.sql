-- ============================================================
-- Test CDC events on PostgreSQL → MongoDB (Pipeline 3)
-- Run against cdc-pg-mongo-source (port 5435)
-- ============================================================

-- Connect: psql -h localhost -p 5435 -U postgres -d relational_db

-- 1. Test INSERT — Add new author with books (one-to-many)
INSERT INTO authors (id, name, email, bio)
VALUES (4, 'Chantrea Nguon', 'chantrea.nguon@istad.co', 'Mobile developer and Flutter expert.');

INSERT INTO books (id, title, isbn, author_id, genre, published_year, price)
VALUES (8, 'Flutter for Beginners', '978-0-16-1', 4, 'Mobile', 2026, 35.99);

INSERT INTO books (id, title, isbn, author_id, genre, published_year, price)
VALUES (9, 'Advanced Dart Programming', '978-0-16-2', 4, 'Mobile', 2026, 41.00);

-- 2. Test UPDATE — Modify an existing author (syncs to MongoDB document)
UPDATE authors SET bio = 'Senior Java developer, author, and speaker.', updated_at = CURRENT_TIMESTAMP
WHERE id = 1;

-- 3. Test UPDATE — Modify book price (syncs to MongoDB books collection)
UPDATE books SET price = 59.99, updated_at = CURRENT_TIMESTAMP WHERE id = 1;

-- 4. Test DELETE — Delete a book (should remove from MongoDB)
DELETE FROM books WHERE id = 7;

-- 5. Test DELETE — Delete an author (cascades to books, both sync to MongoDB)
DELETE FROM authors WHERE id = 3;

-- Verify current state
SELECT a.id AS author_id, a.name, b.id AS book_id, b.title
FROM authors a LEFT JOIN books b ON a.id = b.author_id
ORDER BY a.id, b.id;
