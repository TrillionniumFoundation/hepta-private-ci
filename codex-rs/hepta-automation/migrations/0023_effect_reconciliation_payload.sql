-- Explicit provider opt-in for exact-payload recovery in the private owner.
-- Existing HTTP and pre-v23 key-only rows remain NULL and are not rewritten.
ALTER TABLE taskflow_effect_dispatch_attempts
    ADD COLUMN wire_payload BLOB CHECK (
        wire_payload IS NULL OR (
            provider_effect_key IS NOT NULL
            AND typeof(wire_payload) = 'blob'
            AND length(wire_payload) BETWEEN 1 AND 1048576
        )
    );

-- The existing attempts no-update/no-delete triggers also protect this column.
DROP TRIGGER automation_meta_no_update;
UPDATE automation_meta SET schema_version = 23 WHERE singleton = 1 AND schema_version = 22;
CREATE TRIGGER automation_meta_no_update
BEFORE UPDATE ON automation_meta
BEGIN
    SELECT RAISE(ABORT, 'automation owner metadata is immutable');
END;
