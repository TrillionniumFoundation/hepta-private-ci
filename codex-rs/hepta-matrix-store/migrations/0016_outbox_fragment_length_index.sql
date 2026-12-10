-- Index the byte-length expression used by durable outbox coalescing.
-- The existing fragment rows remain the source of truth for every transaction.
CREATE INDEX outbox_txns_fragment_bytes_by_message
ON outbox_txns(outbox_id, length(fragment));
