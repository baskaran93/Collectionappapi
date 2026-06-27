-- =============================================================
-- Seed: Default Admin User
-- Run after 001_create_tables.sql.
-- Change the password before any real deployment.
-- =============================================================

INSERT INTO "Login" ("Username", "PasswordHash", "Role")
VALUES ('admin', 'admin123', 'Admin')
ON CONFLICT ("Username") DO NOTHING;
