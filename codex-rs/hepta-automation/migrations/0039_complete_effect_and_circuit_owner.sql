-- Every selected owner has executed its missing original migrations.
-- Published migration bytes, provider ACKs and delivery identities stay intact.
DROP TRIGGER automation_meta_no_update;
UPDATE automation_meta SET schema_version = 39
WHERE singleton = 1 AND schema_version IN (22, 31);
CREATE TRIGGER automation_meta_no_update
BEFORE UPDATE ON automation_meta
BEGIN
    SELECT RAISE(ABORT, 'automation owner metadata is immutable');
END;
