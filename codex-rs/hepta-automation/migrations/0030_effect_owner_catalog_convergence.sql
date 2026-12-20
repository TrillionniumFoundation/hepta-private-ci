-- Each catalog has actually executed its own missing migrations. No historic
-- SQL, checksum, timestamp, receipt or request is rewritten to converge here.
DROP TRIGGER automation_meta_no_update;
UPDATE automation_meta SET schema_version = 30
WHERE singleton = 1 AND schema_version IN (22, 28);
CREATE TRIGGER automation_meta_no_update
BEFORE UPDATE ON automation_meta
BEGIN
    SELECT RAISE(ABORT, 'automation owner metadata is immutable');
END;
