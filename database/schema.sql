-- Northbridge University - PostgreSQL schema.
-- Idempotent: safe to run several times (pgAdmin Query Tool, `flask init-db`, ...).

CREATE TABLE IF NOT EXISTS departments (
    id          SERIAL PRIMARY KEY,
    name        VARCHAR(120) NOT NULL UNIQUE,
    description TEXT         NOT NULL,
    head        VARCHAR(120),
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT now(),
    CONSTRAINT departments_name_not_blank CHECK (length(btrim(name)) > 0)
);

CREATE TABLE IF NOT EXISTS admin_users (
    id            SERIAL PRIMARY KEY,
    username      VARCHAR(50)  NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT now(),
    last_login_at TIMESTAMPTZ,
    CONSTRAINT admin_users_username_min_len CHECK (length(btrim(username)) >= 3)
);

CREATE TABLE IF NOT EXISTS announcements (
    id            SERIAL PRIMARY KEY,
    title         VARCHAR(200) NOT NULL,
    content       TEXT         NOT NULL,
    category      VARCHAR(40)  NOT NULL DEFAULT 'Academic',
    is_pinned     BOOLEAN      NOT NULL DEFAULT FALSE,
    department_id INTEGER REFERENCES departments (id) ON DELETE SET NULL,
    author_id     INTEGER REFERENCES admin_users (id) ON DELETE SET NULL,
    published_at  TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ  NOT NULL DEFAULT now(),
    CONSTRAINT announcements_title_not_blank CHECK (length(btrim(title)) > 0),
    CONSTRAINT announcements_category_valid CHECK (
        category IN ('Academic', 'Exams', 'Events', 'Administration', 'Student Life', 'Research')
    )
);

CREATE INDEX IF NOT EXISTS idx_announcements_published ON announcements (published_at DESC);
CREATE INDEX IF NOT EXISTS idx_announcements_department ON announcements (department_id);
