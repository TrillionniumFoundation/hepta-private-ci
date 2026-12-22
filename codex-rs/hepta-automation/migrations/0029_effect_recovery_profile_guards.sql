-- Both original catalogs keep their immutable row history. Only the explicit
-- exact-recovery profile can retain request bytes and typed provider ACKs.
-- The original PQ catalog also keeps its unconditional v20 material guard.
-- Fence already-open implementations predating these two catalog rules.
ALTER TABLE taskflow_effect_dispatch_attempts
    ADD COLUMN writer_profile_version INTEGER NOT NULL DEFAULT 0 CHECK (writer_profile_version IN (0, 1));
ALTER TABLE taskflow_effect_provider_bindings
    ADD COLUMN writer_profile_version INTEGER NOT NULL DEFAULT 0 CHECK (writer_profile_version IN (0, 1));
ALTER TABLE taskflow_effect_dispatch_observations
    ADD COLUMN writer_profile_version INTEGER NOT NULL DEFAULT 0 CHECK (writer_profile_version IN (0, 1));
ALTER TABLE taskflow_effect_dispatch_reconciliations
    ADD COLUMN writer_profile_version INTEGER NOT NULL DEFAULT 0 CHECK (writer_profile_version IN (0, 1));

CREATE TRIGGER taskflow_effect_dispatch_attempts_require_recovery_profile
BEFORE INSERT ON taskflow_effect_dispatch_attempts
WHEN (NEW.recovery_material_profile = 0 AND NEW.wire_payload IS NOT NULL)
  OR (NEW.recovery_material_profile = 1
      AND (NEW.provider_effect_key IS NULL OR NEW.wire_payload IS NULL))
BEGIN
    SELECT RAISE(ABORT, 'TaskFlow effect recovery profile differs from its material');
END;

DROP TRIGGER taskflow_effect_dispatch_attempts_require_append_profile;
CREATE TRIGGER taskflow_effect_dispatch_attempts_require_append_profile
BEFORE INSERT ON taskflow_effect_dispatch_attempts
WHEN NEW.append_profile_version != 1 OR NEW.writer_profile_version != 1
BEGIN
    SELECT RAISE(ABORT, 'TaskFlow effect append requires the current writer profile');
END;

DROP TRIGGER taskflow_effect_provider_bindings_require_append_profile;
CREATE TRIGGER taskflow_effect_provider_bindings_require_append_profile
BEFORE INSERT ON taskflow_effect_provider_bindings
WHEN NEW.append_profile_version != 1 OR NEW.writer_profile_version != 1 OR NOT EXISTS (
    SELECT 1 FROM taskflow_effect_dispatch_attempts a
    WHERE a.owner_agent_id=NEW.owner_agent_id AND a.run_id=NEW.run_id
      AND a.step_id=NEW.step_id AND a.attempt=NEW.attempt
      AND a.append_profile_version=1 AND a.recovery_material_profile=1
)
BEGIN
    SELECT RAISE(ABORT, 'TaskFlow legacy effect cannot acquire a replacement binding');
END;

DROP TRIGGER taskflow_effect_dispatch_observations_require_append_profile;
CREATE TRIGGER taskflow_effect_dispatch_observations_require_append_profile
BEFORE INSERT ON taskflow_effect_dispatch_observations
WHEN NEW.append_profile_version != 1 OR NEW.writer_profile_version != 1 OR EXISTS (
    SELECT 1 FROM taskflow_effect_dispatch_attempts a
    WHERE a.owner_agent_id=NEW.owner_agent_id AND a.run_id=NEW.run_id
      AND a.step_id=NEW.step_id AND a.attempt=NEW.attempt
      AND (
        (a.recovery_material_profile=0 AND NEW.provider_receipt_json IS NOT NULL)
        OR (
          a.recovery_material_profile=1 AND a.append_profile_version=0
          AND (NEW.observation != 'indeterminate' OR NEW.provider_receipt_json IS NOT NULL)
          AND NOT EXISTS (
              SELECT 1 FROM taskflow_effect_provider_bindings b
              WHERE b.owner_agent_id=a.owner_agent_id AND b.run_id=a.run_id
                AND b.step_id=a.step_id AND b.attempt<=a.attempt
          )
        )
      )
)
BEGIN
    SELECT RAISE(ABORT, 'TaskFlow legacy effect remains recovery-only');
END;

DROP TRIGGER taskflow_effect_dispatch_reconciliations_require_append_profile;
CREATE TRIGGER taskflow_effect_dispatch_reconciliations_require_append_profile
BEFORE INSERT ON taskflow_effect_dispatch_reconciliations
WHEN NEW.append_profile_version != 1 OR NEW.writer_profile_version != 1 OR EXISTS (
    SELECT 1 FROM taskflow_effect_dispatch_attempts a
    WHERE a.owner_agent_id=NEW.owner_agent_id AND a.run_id=NEW.run_id
      AND a.step_id=NEW.step_id AND a.attempt=NEW.attempt
      AND (
        (a.recovery_material_profile=0 AND NEW.provider_receipt_json IS NOT NULL)
        OR (
          a.recovery_material_profile=1 AND a.append_profile_version=0
          AND NOT EXISTS (
              SELECT 1 FROM taskflow_effect_provider_bindings b
              WHERE b.owner_agent_id=a.owner_agent_id AND b.run_id=a.run_id
                AND b.step_id=a.step_id AND b.attempt<=a.attempt
          )
        )
      )
)
BEGIN
    SELECT RAISE(ABORT, 'TaskFlow legacy effect remains recovery-only');
END;
