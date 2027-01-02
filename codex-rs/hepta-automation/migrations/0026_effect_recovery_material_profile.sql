-- The current digest-only owner keeps its existing rows and internal drivers.
-- Exact provider recovery is selected explicitly by the new provider entry.
-- No existing request bytes or provider operation identity are reconstructed.
ALTER TABLE taskflow_effect_dispatch_attempts
    ADD COLUMN wire_payload BLOB CHECK (
        wire_payload IS NULL OR (
            typeof(wire_payload) = 'blob'
            AND length(wire_payload) BETWEEN 1 AND 65536
        )
    );
ALTER TABLE taskflow_effect_dispatch_attempts
    ADD COLUMN recovery_material_profile INTEGER NOT NULL DEFAULT 0
    CHECK (recovery_material_profile IN (0, 1));

DROP TRIGGER automation_meta_no_update;
UPDATE automation_meta SET schema_version = 26 WHERE singleton = 1;
CREATE TRIGGER automation_meta_no_update
BEFORE UPDATE ON automation_meta
BEGIN
    SELECT RAISE(ABORT, 'automation owner metadata is immutable');
END;
