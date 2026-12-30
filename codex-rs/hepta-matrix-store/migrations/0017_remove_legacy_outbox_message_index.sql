-- Fragment-byte lookup is covered by migration 0016. No current query needs
-- the legacy non-unique (outbox_id, txn_id) ordering; keep both identity constraints.
DROP INDEX IF EXISTS outbox_txns_by_message;
