-- 2026-12-04: My details fills in Forms I-130, I-131 and I-485 too, not only Form I-765, so it keeps the details
-- those forms ask for: sex, marital status, passport and last arrival, I-94 number, immigration status, the I-765
-- eligibility category, and two Form I-130 questions.
-- New databases get this from db/schema.sql; run this once on a database created before this date:
--   docker compose exec -T db psql -U clearpath -d clearpath < db/migrations/005_details_for_every_form.sql
BEGIN;
ALTER TABLE user_profile
    ADD COLUMN sex                    TEXT CHECK (sex IN ('female', 'male')),
    ADD COLUMN marital_status         TEXT CHECK (marital_status IN ('single', 'married', 'divorced', 'widowed',
                                                                     'separated', 'annulled')),
    ADD COLUMN i94_number             TEXT CHECK (i94_number ~ '^[0-9]{9}[A-Z0-9][0-9]$'),
    ADD COLUMN passport_number        TEXT,
    ADD COLUMN passport_country       TEXT,
    ADD COLUMN passport_expiration    DATE,
    ADD COLUMN last_arrival_date      DATE,
    ADD COLUMN last_arrival_city      TEXT,
    ADD COLUMN last_arrival_state     TEXT CHECK (last_arrival_state ~ '^[A-Z]{2}$'),
    ADD COLUMN status_at_last_arrival TEXT,
    ADD COLUMN current_status         TEXT,
    ADD COLUMN eligibility_category   TEXT,  -- Form I-765, e.g. '(c)(9)'
    -- Form I-130: who the petition is for, and the petitioner's status
    ADD COLUMN filing_for             TEXT CHECK (filing_for IN ('spouse', 'parent', 'sibling', 'child')),
    ADD COLUMN petitioner_status      TEXT CHECK (petitioner_status IN ('us_citizen', 'permanent_resident'));
COMMIT;
