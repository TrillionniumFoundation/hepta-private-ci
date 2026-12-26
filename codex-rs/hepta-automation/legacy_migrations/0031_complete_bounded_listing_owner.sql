-- The historical and current APIs differ only in this table name.
-- Copy every original delivery identity and state verbatim. INSERT deliberately
-- rejects an occupied destination; no row is overwritten or acknowledged here.
INSERT INTO circuit_learning_outbox_v1
    (owner_agent_id, run_id, intent_json, request_digest, acknowledged_head, retired)
SELECT owner_agent_id, run_id, intent_json, request_digest, acknowledged_head, retired
FROM bounded_circuit_learning_outbox_v1;
DROP TABLE bounded_circuit_learning_outbox_v1;

-- Original listing SQL can emit metadata 20; its retained finalizer emits 25.
-- A previously applied listing skips those steps while the native finalizer emits 28.
DROP TRIGGER automation_meta_no_update;
UPDATE automation_meta SET schema_version = 31
WHERE singleton = 1 AND schema_version IN (25, 28);
CREATE TRIGGER automation_meta_no_update
BEFORE UPDATE ON automation_meta
BEGIN
    SELECT RAISE(ABORT, 'automation owner metadata is immutable');
END;
