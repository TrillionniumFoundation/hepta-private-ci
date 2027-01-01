-- The provider identity and circuit migrations originally both used v20.
-- Their independent SQL and migration checksums are preserved unchanged.
DROP TRIGGER automation_meta_no_update;
UPDATE automation_meta SET schema_version = 22 WHERE singleton = 1 AND schema_version = 20;
CREATE TRIGGER automation_meta_no_update
BEFORE UPDATE ON automation_meta
BEGIN
    SELECT RAISE(ABORT, 'automation owner metadata is immutable');
END;
