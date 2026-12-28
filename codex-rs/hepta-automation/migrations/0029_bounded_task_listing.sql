-- Add bounded task listing to the current v28 lineage. Existing migration
-- SQL and checksums remain unchanged; this is a new schema version.
CREATE INDEX automation_tasks_listing_idx
    ON automation_tasks(created_at_ms, task_id);

DROP TRIGGER automation_meta_no_update;
UPDATE automation_meta SET schema_version = 29 WHERE singleton = 1 AND schema_version = 28;
CREATE TRIGGER automation_meta_no_update BEFORE UPDATE ON automation_meta
BEGIN SELECT RAISE(ABORT, 'automation owner metadata is immutable'); END;
