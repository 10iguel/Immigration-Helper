-- 2026-11-29: My details also fills in the state or province of birth, the country of citizenship, a mobile phone
-- number and an email address on Form I-765.
-- New databases get this from db/schema.sql; run this once on a database created before this date:
--   docker compose exec -T db psql -U clearpath -d clearpath < db/migrations/004_more_profile_details.sql
BEGIN;
ALTER TABLE user_profile
    ADD COLUMN state_of_birth         TEXT,
    ADD COLUMN country_of_citizenship TEXT,
    ADD COLUMN mobile_phone           TEXT CHECK (mobile_phone ~ '^[0-9]{10}$'),
    ADD COLUMN email                  TEXT;
COMMIT;
