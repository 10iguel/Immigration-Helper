-- 2026-12-04: My details also keeps the Form I-765 reason for applying (Part 1), who read the form (the applicant or
-- an interpreter, and in which language), who filled it in (the applicant or a preparer), and the interpreter's and
-- preparer's own details, which every form asks for.
-- New databases get this from db/schema.sql; run this once on a database created before this date:
--   docker compose exec -T db psql -U clearpath -d clearpath < db/migrations/006_interpreter_and_preparer.sql
BEGIN;
ALTER TABLE user_profile
    ADD COLUMN reason_for_applying    TEXT CHECK (reason_for_applying IN ('initial', 'replacement', 'renewal')),
    ADD COLUMN form_reader            TEXT CHECK (form_reader IN ('myself', 'interpreter')),
    ADD COLUMN interpreter_language   TEXT,
    ADD COLUMN prepared_by            TEXT CHECK (prepared_by IN ('myself', 'preparer')),
    ADD COLUMN interpreter_family_name TEXT,
    ADD COLUMN interpreter_given_name TEXT,
    ADD COLUMN interpreter_business   TEXT,
    ADD COLUMN interpreter_street     TEXT,
    ADD COLUMN interpreter_city       TEXT,
    ADD COLUMN interpreter_state      TEXT CHECK (interpreter_state ~ '^[A-Z]{2}$'),
    ADD COLUMN interpreter_zip_code   TEXT CHECK (interpreter_zip_code ~ '^[0-9]{5}$'),
    ADD COLUMN interpreter_phone      TEXT CHECK (interpreter_phone ~ '^[0-9]{10}$'),
    ADD COLUMN interpreter_email      TEXT,
    ADD COLUMN preparer_family_name   TEXT,
    ADD COLUMN preparer_given_name    TEXT,
    ADD COLUMN preparer_business      TEXT,
    ADD COLUMN preparer_street        TEXT,
    ADD COLUMN preparer_city          TEXT,
    ADD COLUMN preparer_state         TEXT CHECK (preparer_state ~ '^[A-Z]{2}$'),
    ADD COLUMN preparer_zip_code      TEXT CHECK (preparer_zip_code ~ '^[0-9]{5}$'),
    ADD COLUMN preparer_phone         TEXT CHECK (preparer_phone ~ '^[0-9]{10}$'),
    ADD COLUMN preparer_email         TEXT;
COMMIT;
