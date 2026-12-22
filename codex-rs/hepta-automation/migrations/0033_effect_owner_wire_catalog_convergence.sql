-- Every selected catalog has executed its missing original SQL migrations.
-- Preserve historical checksums, timestamps, receipts, payloads and owner rows.
DROP TRIGGER automation_meta_no_update;
UPDATE automation_meta SET schema_version = 33
WHERE singleton = 1 AND schema_version = 30;
CREATE TRIGGER automation_meta_no_update
BEFORE UPDATE ON automation_meta
BEGIN
    SELECT RAISE(ABORT, 'automation owner metadata is immutable');
END;
