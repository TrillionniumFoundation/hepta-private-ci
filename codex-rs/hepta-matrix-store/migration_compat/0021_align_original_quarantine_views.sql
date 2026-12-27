-- Upgrade only the identified original 0017/0018 profile. The original
-- migration rows remain unchanged; immutable quarantine evidence is retained.
DROP VIEW matrix_unquarantined_inbox_events_v2;
DROP VIEW matrix_unquarantined_inbox_dispatches_v2;
DROP VIEW matrix_unquarantined_outbox_v2;

DROP VIEW matrix_visible_inbox_events_v2;
CREATE VIEW matrix_visible_inbox_events_v2 AS
SELECT inbox_events.* FROM inbox_events
WHERE NOT EXISTS (
    SELECT 1 FROM matrix_sync_mutations_v2 AS tombstone
    WHERE (tombstone.tombstone_scope_kind = 'event'
           AND tombstone.tombstone_scope_id = inbox_events.event_id
           AND tombstone.room_id = inbox_events.room_id)
       OR (tombstone.tombstone_scope_kind = 'room'
           AND tombstone.tombstone_scope_id = inbox_events.room_id
           AND (tombstone.tombstone_reason_kind = 'room_replacement'
                OR (tombstone.tombstone_reason_kind = 'room_leave'
                    AND tombstone.binding_revision = inbox_events.binding_revision
                    AND tombstone.generation = inbox_events.generation)))
) AND NOT EXISTS (
    SELECT 1 FROM matrix_redaction_quarantines AS quarantine
    WHERE quarantine.room_id = inbox_events.room_id
      AND quarantine.binding_revision = inbox_events.binding_revision
      AND quarantine.generation = inbox_events.generation
);

DROP VIEW matrix_actionable_inbox_dispatches_v2;
CREATE VIEW matrix_actionable_inbox_dispatches_v2 AS
SELECT dispatch.* FROM inbox_dispatches AS dispatch
WHERE NOT EXISTS (
    SELECT 1 FROM matrix_sync_mutations_v2 AS tombstone
    WHERE (tombstone.tombstone_scope_kind = 'event'
           AND tombstone.tombstone_scope_id = dispatch.event_id
           AND tombstone.room_id = dispatch.room_id)
       OR (tombstone.tombstone_scope_kind = 'room'
           AND tombstone.tombstone_scope_id = dispatch.room_id
           AND (tombstone.tombstone_reason_kind = 'room_replacement'
                OR (tombstone.tombstone_reason_kind = 'room_leave'
                    AND tombstone.binding_revision = dispatch.binding_revision
                    AND tombstone.generation = dispatch.generation)))
) AND NOT EXISTS (
    SELECT 1 FROM matrix_redaction_quarantines AS quarantine
    WHERE quarantine.room_id = dispatch.room_id
      AND quarantine.binding_revision = dispatch.binding_revision
      AND quarantine.generation = dispatch.generation
);

DROP VIEW matrix_sendable_outbox_v2;
CREATE VIEW matrix_sendable_outbox_v2 AS
SELECT outbox_messages.* FROM outbox_messages
WHERE NOT EXISTS (
    SELECT 1 FROM matrix_sync_mutations_v2 AS tombstone
    WHERE tombstone.tombstone_scope_kind = 'room'
      AND tombstone.tombstone_scope_id = outbox_messages.room_id
      AND (tombstone.tombstone_reason_kind = 'room_replacement'
           OR (tombstone.tombstone_reason_kind = 'room_leave'
               AND tombstone.binding_revision = outbox_messages.binding_revision
               AND tombstone.generation = outbox_messages.generation))
) AND NOT EXISTS (
    SELECT 1 FROM matrix_redaction_quarantines AS quarantine
    WHERE quarantine.room_id = outbox_messages.room_id
      AND quarantine.binding_revision = outbox_messages.binding_revision
      AND quarantine.generation = outbox_messages.generation
);
