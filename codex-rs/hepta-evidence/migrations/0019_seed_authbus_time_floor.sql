-- Recover the last retained owner observation when upgrading an existing
-- AuthBus store. Delivery deadlines and signed expirations are not clock
-- observations and must not advance the floor.
WITH retained_observations (observed_at_ms) AS (
    SELECT MAX(updated_at_ms) FROM authbus_outbox
    UNION ALL
    SELECT MAX(updated_at_ms) FROM authbus_restore_checkpoint
    UNION ALL
    SELECT MAX(created_at_ms) FROM authbus_restore_checkpoint_pending
    UNION ALL
    SELECT MAX(retired_at_ms) FROM authbus_retired_epochs
), previous_floor (observed_at_ms) AS (
    SELECT MAX(observed_at_ms) FROM retained_observations
)
UPDATE authbus_time_floor
SET observed_at_ms = (SELECT observed_at_ms FROM previous_floor),
    revision = revision + 1
WHERE singleton = 1 AND observed_at_ms = 0 AND revision = 1
  AND (SELECT observed_at_ms FROM previous_floor) > 0;
