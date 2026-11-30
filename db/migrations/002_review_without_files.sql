-- 2026-11-19: form review reads each uploaded PDF in memory and keeps only the issues it found, never the file,
-- so the columns for a stored file and a background check are no longer needed.
-- New databases get this from db/schema.sql; run this once on a database created before this date:
--   docker compose exec -T db psql -U clearpath -d clearpath < db/migrations/002_review_without_files.sql
BEGIN;
ALTER TABLE uploaded_form DROP COLUMN storage_path;
ALTER TABLE uploaded_form DROP COLUMN status;
ALTER TABLE uploaded_form DROP COLUMN checked_at;
COMMIT;
