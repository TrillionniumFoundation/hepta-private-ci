-- A private destination write witness, not another operation/nonce scheduler.
-- The original operation/outbox and policy histories remain authoritative.
CREATE TABLE replay_grant_effect_v1 (
    operation_id TEXT PRIMARY KEY NOT NULL,
    payload_sha256 TEXT NOT NULL CHECK(length(payload_sha256)=64 AND payload_sha256 NOT GLOB '*[^0-9a-f]*'),
    policy_id TEXT NOT NULL,
    policy_revision INTEGER NOT NULL CHECK(policy_revision BETWEEN 1 AND 1024),
    receipt_json TEXT NOT NULL CHECK(length(CAST(receipt_json AS BLOB)) BETWEEN 1 AND 16384),
    receipt_sha256 TEXT NOT NULL CHECK(length(receipt_sha256)=64 AND receipt_sha256 NOT GLOB '*[^0-9a-f]*'),
    UNIQUE(policy_id, policy_revision),
    FOREIGN KEY(operation_id) REFERENCES cognitive_operation_ledger(operation_id),
    FOREIGN KEY(policy_id,policy_revision) REFERENCES shared_experience_use_events(policy_id,revision)
) STRICT;
-- REPLACE's implicit DELETE need not fire DELETE triggers when
-- recursive_triggers is OFF. Reject both unique-key aliases before conflict
-- resolution, independently of that connection-local setting.
CREATE TRIGGER replay_grant_effect_v1_no_replace BEFORE INSERT ON replay_grant_effect_v1
WHEN EXISTS(SELECT 1 FROM replay_grant_effect_v1 WHERE operation_id=NEW.operation_id OR (policy_id=NEW.policy_id AND policy_revision=NEW.policy_revision)) BEGIN
    SELECT RAISE(ABORT,'replay grant effect receipt cannot be replaced');
END;
CREATE TRIGGER replay_grant_effect_v1_no_update BEFORE UPDATE ON replay_grant_effect_v1 BEGIN
    SELECT RAISE(ABORT,'replay grant effect receipt is immutable');
END;
CREATE TRIGGER replay_grant_effect_v1_no_delete BEFORE DELETE ON replay_grant_effect_v1 BEGIN
    SELECT RAISE(ABORT,'replay grant effect receipt is immutable');
END;
