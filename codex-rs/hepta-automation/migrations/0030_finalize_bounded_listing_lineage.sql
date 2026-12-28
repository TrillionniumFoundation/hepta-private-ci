-- The original listing migration keeps its exact SQL and checksum at version 24.
-- A canonical upgrade runs it after version 23 and emits metadata 20.
-- A remapped listing-v20 owner skips it after completing versions 20 through 23.
-- Both histories converge here without rewriting any earlier migration checksum.
DROP TRIGGER automation_meta_no_update;
UPDATE automation_meta SET schema_version = 25
WHERE singleton = 1 AND schema_version IN (20, 23);
CREATE TRIGGER automation_meta_no_update
BEFORE UPDATE ON automation_meta
BEGIN
    SELECT RAISE(ABORT, 'automation owner metadata is immutable');
END;
