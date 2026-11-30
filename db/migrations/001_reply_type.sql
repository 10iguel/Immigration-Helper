-- 2026-11-19: the search agent can reply in three ways (answer, not_covered, conversation), which a yes/no
-- "answerable" column can't tell apart. Replaces message.answerable with message.reply_type and keeps old messages.
-- New databases get this from db/schema.sql; run this once on a database created before this date:
--   docker compose exec -T db psql -U clearpath -d clearpath < db/migrations/001_reply_type.sql
BEGIN;
ALTER TABLE message ADD COLUMN reply_type TEXT CHECK (reply_type IN ('answer', 'not_covered', 'conversation'));
UPDATE message SET reply_type = CASE WHEN answerable THEN 'answer' ELSE 'not_covered' END WHERE role = 'assistant';
ALTER TABLE message DROP COLUMN answerable;  -- also drops the old CHECK that mentioned it
ALTER TABLE message ADD CHECK (role = 'assistant' OR (reply_type IS NULL AND search_query IS NULL AND cost_usd IS NULL));
ALTER TABLE message ADD CHECK (role = 'user' OR reply_type IS NOT NULL);
COMMIT;
