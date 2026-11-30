-- 2026-11-26: users can save their details ("My details") to fill in blank forms.
-- New databases get this from db/schema.sql; run this once on a database created before this date:
--   docker compose exec -T db psql -U clearpath -d clearpath < db/migrations/003_user_profile.sql
BEGIN;
-- A user's saved details ("My details"), used to fill in blank forms. One row per user; every detail is optional.
-- PLAIN VALUES FOR NOW: this course project uses fake data only, and encrypting these columns is planned
-- (README, "My details"). Only the API's storage code reads or writes this table.
CREATE TABLE user_profile (
    user_id              BIGINT PRIMARY KEY REFERENCES app_user (user_id) ON DELETE CASCADE,
    family_name          TEXT,
    given_name           TEXT,
    middle_name          TEXT,
    a_number             TEXT CHECK (a_number ~ '^[0-9]{9}$'),
    uscis_account_number TEXT CHECK (uscis_account_number ~ '^[0-9]{12}$'),
    ssn                  TEXT CHECK (ssn ~ '^[0-9]{9}$'),
    date_of_birth        DATE,
    city_of_birth        TEXT,
    country_of_birth     TEXT,
    daytime_phone        TEXT CHECK (daytime_phone ~ '^[0-9]{10}$'),
    street               TEXT,
    city                 TEXT,
    state                TEXT CHECK (state ~ '^[A-Z]{2}$'),
    zip_code             TEXT CHECK (zip_code ~ '^[0-9]{5}$'),
    updated_at           TIMESTAMPTZ NOT NULL DEFAULT now()
);
COMMIT;
