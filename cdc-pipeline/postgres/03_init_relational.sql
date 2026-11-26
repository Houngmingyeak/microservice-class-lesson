-- ============================================================
-- PIPELINE 3: PostgreSQL → MongoDB CDC Source
-- Relational data with one-to-many relationships
-- Debezium captures changes → Kafka → MongoDB Sink
-- ============================================================

-- Authors table (parent)
CREATE TABLE IF NOT EXISTS authors (
    id SERIAL PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    bio TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Books table (child — many books per author)
CREATE TABLE IF NOT EXISTS books (
    id SERIAL PRIMARY KEY,
    title VARCHAR(300) NOT NULL,
    isbn VARCHAR(20) UNIQUE,
    author_id INT NOT NULL REFERENCES authors(id) ON DELETE CASCADE,
    genre VARCHAR(100),
    published_year INT,
    price NUMERIC(10, 2) DEFAULT 0.00,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create index for faster joins
CREATE INDEX idx_books_author_id ON books(author_id);

-- Insert sample data with one-to-many relationships
INSERT INTO authors (id, name, email, bio) VALUES
  (1, 'Dara Sok', 'dara.sok@istad.co', 'Senior Java developer and author from Phnom Penh.'),
  (2, 'Bopha Chan', 'bopha.chan@istad.co', 'Full-stack developer specializing in Spring Boot.'),
  (3, 'Vireak Keo', 'vireak.keo@istad.co', 'DevOps engineer and technical writer.');

INSERT INTO books (id, title, isbn, author_id, genre, published_year, price) VALUES
  (1, 'Microservices with Spring Boot', '978-0-13-1', 1, 'Technology', 2024, 45.99),
  (2, 'Clean Architecture in Java', '978-0-13-2', 1, 'Technology', 2025, 52.50),
  (3, 'Domain-Driven Design Patterns', '978-0-13-3', 1, 'Technology', 2026, 39.99),
  (4, 'React & Next.js Masterclass', '978-0-14-1', 2, 'Technology', 2025, 42.00),
  (5, 'Full-Stack Development Guide', '978-0-14-2', 2, 'Technology', 2026, 48.75),
  (6, 'Docker & Kubernetes Handbook', '978-0-15-1', 3, 'DevOps', 2024, 55.00),
  (7, 'CI/CD Pipeline Design', '978-0-15-2', 3, 'DevOps', 2025, 38.50);

-- Create publication for Debezium logical replication
CREATE PUBLICATION dbz_publication FOR ALL TABLES;
