-- 2026-12-04: My details also keeps whether the mailing address is the physical address (and the physical address
-- if not), whether the applicant used other names (and one of them), and whether they filed Form I-765 before.
-- New databases get this from db/schema.sql; run this once on a database created before this date:
--   docker compose exec -T db psql -U clearpath -d clearpath < db/migrations/007_address_names_and_prior_i765.sql
BEGIN;
ALTER TABLE user_profile
    ADD COLUMN mailing_is_physical TEXT CHECK (mailing_is_physical IN ('yes', 'no')),
    ADD COLUMN physical_street     TEXT,
    ADD COLUMN physical_city       TEXT,
    ADD COLUMN physical_state      TEXT CHECK (physical_state ~ '^[A-Z]{2}$'),
    ADD COLUMN physical_zip_code   TEXT CHECK (physical_zip_code ~ '^[0-9]{5}$'),
    ADD COLUMN used_other_names    TEXT CHECK (used_other_names IN ('yes', 'no')),
    ADD COLUMN other_family_name   TEXT,
    ADD COLUMN other_given_name    TEXT,
    ADD COLUMN other_middle_name   TEXT,
    ADD COLUMN filed_i765_before   TEXT CHECK (filed_i765_before IN ('yes', 'no'));
COMMIT;
