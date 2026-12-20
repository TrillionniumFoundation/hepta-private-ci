-- Atomic history written only by the private production semantic mutation path.
-- Existing semantic events are intentionally not backfilled: their adjacency
-- cannot prove that the domain rows and terminal event committed together.
CREATE TABLE cognitive_atomic_semantic_commits (
    operation_digest TEXT PRIMARY KEY CHECK (
        length(operation_digest) = 64 AND operation_digest NOT GLOB '*[^0-9a-f]*'
    ),
    owner_agent_id TEXT NOT NULL CHECK (length(owner_agent_id) = 36),
    lease_id TEXT NOT NULL,
    generation INTEGER NOT NULL CHECK (generation > 0),
    provenance_event_id TEXT NOT NULL,
    provenance_outbox_id TEXT NOT NULL,
    provenance_commit_event_id TEXT NOT NULL,
    memory_id TEXT NOT NULL,
    memory_revision INTEGER NOT NULL CHECK (memory_revision > 0),
    source_id TEXT NOT NULL,
    source_revision INTEGER NOT NULL CHECK (source_revision > 0),
    projection_scope TEXT NOT NULL,
    projection_generation INTEGER NOT NULL CHECK (projection_generation > 0),
    write_digest TEXT NOT NULL CHECK (
        length(write_digest) = 64 AND write_digest NOT GLOB '*[^0-9a-f]*'
    ),
    receipt_sha256 TEXT NOT NULL CHECK (
        length(receipt_sha256) = 64 AND receipt_sha256 NOT GLOB '*[^0-9a-f]*'
    ),
    UNIQUE (lease_id, provenance_event_id),
    UNIQUE (lease_id, provenance_outbox_id),
    UNIQUE (lease_id, provenance_commit_event_id),
    FOREIGN KEY (lease_id, provenance_event_id)
        REFERENCES cognitive_local_events(lease_id, event_id) ON DELETE RESTRICT,
    FOREIGN KEY (lease_id, provenance_outbox_id)
        REFERENCES cognitive_local_outbox(lease_id, outbox_id) ON DELETE RESTRICT,
    FOREIGN KEY (lease_id, provenance_commit_event_id)
        REFERENCES cognitive_local_events(lease_id, event_id) ON DELETE RESTRICT,
    FOREIGN KEY (memory_id, memory_revision, source_id, source_revision)
        REFERENCES memory_citations(memory_id, memory_revision, source_id, source_revision)
        ON DELETE RESTRICT,
    FOREIGN KEY (projection_scope, projection_generation)
        REFERENCES kg_projection_generation_receipts(projection_scope, generation)
        ON DELETE RESTRICT
) STRICT;

CREATE TRIGGER cognitive_atomic_semantic_commits_no_update
BEFORE UPDATE ON cognitive_atomic_semantic_commits BEGIN
    SELECT RAISE(ABORT, 'atomic semantic commit history is immutable');
END;

CREATE TRIGGER cognitive_atomic_semantic_commits_no_delete
BEFORE DELETE ON cognitive_atomic_semantic_commits BEGIN
    SELECT RAISE(ABORT, 'atomic semantic commit history is immutable');
END;
