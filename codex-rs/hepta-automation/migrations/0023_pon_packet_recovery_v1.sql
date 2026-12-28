-- Only an explicitly registered PoN driver opts in to retaining its immutable
-- public packet. HTTP and historical attempts remain digest-only (NULL).
-- The existing no-update/no-delete triggers cover the new column as well.
ALTER TABLE taskflow_effect_dispatch_attempts
    ADD COLUMN pon_packet_recovery_v1 BLOB CHECK (
        pon_packet_recovery_v1 IS NULL OR (
            typeof(pon_packet_recovery_v1) = 'blob'
            AND length(pon_packet_recovery_v1) BETWEEN 1 AND 1048576
            AND provider_effect_key IS NOT NULL
        )
    );

DROP TRIGGER automation_meta_no_update;
UPDATE automation_meta SET schema_version = 23 WHERE singleton = 1 AND schema_version = 22;
CREATE TRIGGER automation_meta_no_update
BEFORE UPDATE ON automation_meta
BEGIN
    SELECT RAISE(ABORT, 'automation owner metadata is immutable');
END;
