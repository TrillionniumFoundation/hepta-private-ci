-- Preserve both original version-23 migration bodies and every prior checksum.
-- Canonical owners reach 25 before running the original wire SQL at 26.
-- An original wire-v23 owner relocates that exact journal row to 26, then runs
-- the missing bounded-circuit/listing migrations 23..25 in the owner transaction.
DROP TRIGGER automation_meta_no_update;
UPDATE automation_meta SET schema_version = 27
WHERE singleton = 1 AND schema_version IN (23, 25);
CREATE TRIGGER automation_meta_no_update
BEFORE UPDATE ON automation_meta
BEGIN
    SELECT RAISE(ABORT, 'automation owner metadata is immutable');
END;
