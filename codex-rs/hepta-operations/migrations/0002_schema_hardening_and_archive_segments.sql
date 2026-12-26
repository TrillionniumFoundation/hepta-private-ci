-- Preserve the predecessor component required to recompute the complete
-- standalone semantic identity after a terminal ledger row is compacted.
CREATE TABLE operation_tombstone_semantics (
    scope_id TEXT NOT NULL,
    operation_id TEXT NOT NULL,
    predecessor_operation_id TEXT,
    predecessor_known INTEGER NOT NULL CHECK (predecessor_known IN (0, 1)),
    CHECK (predecessor_known = 1 OR predecessor_operation_id IS NULL),
    PRIMARY KEY (scope_id, operation_id),
    FOREIGN KEY (scope_id, operation_id)
        REFERENCES operation_tombstones(scope_id, operation_id)
) WITHOUT ROWID;

-- Version-1 compacted rows omitted the predecessor. Preserve their complete
-- original digest and evidence, recording that the predecessor is unknown.
-- Unknown is not equivalent to no predecessor and is never certified by a
-- reconstructible archive segment. New compaction must provide known fields.
INSERT INTO operation_tombstone_semantics (
    scope_id, operation_id, predecessor_operation_id, predecessor_known
)
SELECT scope_id, operation_id, NULL, 0 FROM operation_tombstones;

CREATE TRIGGER operation_tombstone_semantics_known_on_insert
BEFORE INSERT ON operation_tombstone_semantics
WHEN NEW.predecessor_known != 1
BEGIN
    SELECT RAISE(ABORT, 'new tombstone semantics must be known');
END;

CREATE TRIGGER operation_tombstone_semantics_immutable
BEFORE UPDATE ON operation_tombstone_semantics
BEGIN
    SELECT RAISE(ABORT, 'operation tombstone semantics are immutable');
END;

CREATE TRIGGER operation_tombstone_semantics_no_delete
BEFORE DELETE ON operation_tombstone_semantics
BEGIN
    SELECT RAISE(ABORT, 'operation tombstone semantics cannot be deleted');
END;

CREATE TRIGGER operation_tombstones_immutable
BEFORE UPDATE ON operation_tombstones
BEGIN
    SELECT RAISE(ABORT, 'operation tombstones are immutable');
END;

CREATE TRIGGER operation_tombstones_no_delete
BEFORE DELETE ON operation_tombstones
BEGIN
    SELECT RAISE(ABORT, 'operation tombstones cannot be deleted');
END;

-- Keep the existing API's predecessor-exists policy. Requiring every
-- predecessor to be terminal would reject previously legal prepared histories.
-- Compaction writes a tombstone before deleting a predecessor. This guard
-- prevents every other deletion from breaking an extant dependency edge.
CREATE TRIGGER operation_ledger_predecessor_retention
BEFORE DELETE ON operation_ledger
WHEN EXISTS (
    SELECT 1 FROM operation_ledger child
    WHERE child.scope_id = OLD.scope_id
      AND child.predecessor_operation_id = OLD.operation_id
)
AND NOT EXISTS (
    SELECT 1 FROM operation_tombstones retained
    WHERE retained.scope_id = OLD.scope_id
      AND retained.operation_id = OLD.operation_id
)
BEGIN
    SELECT RAISE(ABORT, 'operation predecessor requires a tombstone before deletion');
END;

CREATE INDEX operation_tombstones_retired_lookup
ON operation_tombstones(retired_at_ms, scope_id, operation_id);

-- Immutable compact archive receipts group permanent tombstones into bounded
-- segments. Individual tombstones remain because anti-resurrection lookup must
-- stay exact; the segment digest is an auditable archival/checkpoint receipt.
CREATE TABLE operation_tombstone_segments (
    segment_digest BLOB NOT NULL CHECK (length(segment_digest) = 32),
    format_version INTEGER NOT NULL CHECK (format_version = 1),
    entry_count INTEGER NOT NULL CHECK (entry_count BETWEEN 1 AND 256),
    retired_from_ms INTEGER NOT NULL CHECK (retired_from_ms >= 0),
    retired_through_ms INTEGER NOT NULL CHECK (retired_through_ms >= retired_from_ms),
    created_at_ms INTEGER NOT NULL CHECK (created_at_ms >= retired_through_ms),
    PRIMARY KEY (segment_digest)
) WITHOUT ROWID;

CREATE TABLE operation_tombstone_segment_membership (
    scope_id TEXT NOT NULL,
    operation_id TEXT NOT NULL,
    segment_digest BLOB NOT NULL CHECK (length(segment_digest) = 32),
    ordinal INTEGER NOT NULL CHECK (ordinal BETWEEN 0 AND 255),
    PRIMARY KEY (scope_id, operation_id),
    UNIQUE (segment_digest, ordinal),
    FOREIGN KEY (scope_id, operation_id)
        REFERENCES operation_tombstones(scope_id, operation_id),
    FOREIGN KEY (segment_digest)
        REFERENCES operation_tombstone_segments(segment_digest)
) WITHOUT ROWID;

CREATE INDEX operation_tombstone_segment_membership_segment_lookup
ON operation_tombstone_segment_membership(segment_digest, ordinal);

CREATE TRIGGER operation_tombstone_segments_immutable
BEFORE UPDATE ON operation_tombstone_segments
BEGIN
    SELECT RAISE(ABORT, 'operation tombstone archive segments are immutable');
END;

CREATE TRIGGER operation_tombstone_segments_no_delete
BEFORE DELETE ON operation_tombstone_segments
BEGIN
    SELECT RAISE(ABORT, 'operation tombstone archive segments cannot be deleted');
END;

CREATE TRIGGER operation_tombstone_segment_membership_immutable
BEFORE UPDATE ON operation_tombstone_segment_membership
BEGIN
    SELECT RAISE(ABORT, 'operation tombstone archive membership is immutable');
END;

CREATE TRIGGER operation_tombstone_segment_membership_no_delete
BEFORE DELETE ON operation_tombstone_segment_membership
BEGIN
    SELECT RAISE(ABORT, 'operation tombstone archive membership cannot be deleted');
END;
