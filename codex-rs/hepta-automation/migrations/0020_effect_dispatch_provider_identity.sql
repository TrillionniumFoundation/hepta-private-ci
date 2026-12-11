-- Store only the secret-free provider identity, never the wire request.
-- Pre-v20 attempts keep their original digest-only reconciliation behavior.
ALTER TABLE taskflow_effect_dispatch_attempts
    ADD COLUMN provider_effect_key TEXT CHECK (
        provider_effect_key IS NULL OR (
            length(provider_effect_key) = 83
            AND substr(provider_effect_key, 1, 19) = 'provider-effect:v1:'
            AND substr(provider_effect_key, 20) NOT GLOB '*[^0-9a-f]*'
        )
    );

DROP TRIGGER automation_meta_no_update;
UPDATE automation_meta SET schema_version = 20 WHERE singleton = 1;
CREATE TRIGGER automation_meta_no_update
BEFORE UPDATE ON automation_meta
BEGIN
    SELECT RAISE(ABORT, 'automation owner metadata is immutable');
END;
