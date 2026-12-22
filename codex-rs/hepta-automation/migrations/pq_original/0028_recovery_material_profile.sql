-- This catalog retains the original PQ v20-v22 SQL and checksums.
-- Every original row belongs to that exact-recovery profile, including an
-- older unbound row whose missing operation must remain unresolved.
ALTER TABLE taskflow_effect_dispatch_attempts
    ADD COLUMN recovery_material_profile INTEGER NOT NULL DEFAULT 1
    CHECK (recovery_material_profile IN (0, 1));

DROP TRIGGER automation_meta_no_update;
UPDATE automation_meta SET schema_version = 28 WHERE singleton = 1;
CREATE TRIGGER automation_meta_no_update
BEFORE UPDATE ON automation_meta
BEGIN
    SELECT RAISE(ABORT, 'automation owner metadata is immutable');
END;
