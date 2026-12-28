-- Reserve revision 1025 only for terminating a revision-1024 federation grant.
-- Applied migration 0002 and every existing event remain unchanged.
-- The migrator owns the transaction; keep foreign-key enforcement enabled.
--
-- Rebuilding either table would discard extension indexes/triggers attached to
-- it. Refuse that upgrade before changing owner data rather than silently drop
-- extensions. The compiled migration-22 schema needs no such reconciliation.
-- Incoming foreign keys from other tables could execute ON DELETE actions
-- during DROP TABLE. Only the existing heads-to-events dependency is managed
-- by this rebuild; reject every other incoming dependency before owner changes.
CREATE TEMP TABLE federation_0023_schema_guard (
    compatible INTEGER NOT NULL CHECK (compatible = 1)
);
INSERT INTO federation_0023_schema_guard (compatible)
SELECT NOT EXISTS (
    SELECT 1 FROM main.sqlite_schema
    WHERE tbl_name IN ('memory_federation_events', 'memory_federation_heads')
      AND type IN ('index', 'trigger') AND sql IS NOT NULL
      AND NOT (
          (type = 'trigger' AND name IN (
              'memory_federation_events_no_update',
              'memory_federation_events_no_delete'
          )) OR
          (type = 'index' AND name = 'memory_federation_consumer_heads')
      )
)
AND NOT EXISTS (
    SELECT 1
    FROM main.sqlite_schema AS dependency
    CROSS JOIN pragma_foreign_key_list(dependency.name, 'main') AS foreign_key
    WHERE dependency.type = 'table'
      AND foreign_key."table" COLLATE NOCASE IN (
          'memory_federation_events', 'memory_federation_heads'
      )
      AND NOT (
          dependency.name COLLATE NOCASE = 'memory_federation_heads'
          AND foreign_key."table" COLLATE NOCASE = 'memory_federation_events'
      )
);
DROP TABLE temp.federation_0023_schema_guard;

CREATE TABLE memory_federation_events_v23 (
    capability_id TEXT NOT NULL,
    revision INTEGER NOT NULL CHECK (revision > 0 AND revision <= 1025),
    generation INTEGER NOT NULL CHECK (generation > 0),
    owner_agent_id TEXT NOT NULL CHECK (length(owner_agent_id) = 36),
    consumer_agent_id TEXT NOT NULL CHECK (length(consumer_agent_id) = 36),
    scope_kind TEXT NOT NULL CHECK (scope_kind IN ('agent_private', 'workspace_private')),
    owner_workspace_sha256 TEXT,
    consumer_workspace_sha256 TEXT NOT NULL CHECK (
        length(consumer_workspace_sha256) = 64 AND
        consumer_workspace_sha256 NOT GLOB '*[^0-9a-f]*'
    ),
    action TEXT NOT NULL CHECK (action IN ('grant', 'revoke')),
    effective_at_unix_seconds INTEGER NOT NULL,
    expires_at_unix_seconds INTEGER NOT NULL,
    recorded_at_unix_seconds INTEGER NOT NULL,
    PRIMARY KEY (capability_id, revision),
    CHECK (owner_agent_id != consumer_agent_id),
    CHECK (
        (scope_kind = 'agent_private' AND owner_workspace_sha256 IS NULL) OR
        (scope_kind = 'workspace_private' AND length(owner_workspace_sha256) = 64 AND
         owner_workspace_sha256 NOT GLOB '*[^0-9a-f]*')
    ),
    CHECK (revision <= 1024 OR action = 'revoke'),
    CHECK (action = 'revoke' OR expires_at_unix_seconds > effective_at_unix_seconds)
) STRICT;

CREATE TABLE memory_federation_heads_v23 (
    capability_id TEXT PRIMARY KEY,
    revision INTEGER NOT NULL CHECK (revision > 0 AND revision <= 1025),
    FOREIGN KEY (capability_id, revision)
        REFERENCES memory_federation_events_v23(capability_id, revision) ON DELETE RESTRICT
) STRICT;

INSERT INTO memory_federation_events_v23 (
    capability_id, revision, generation, owner_agent_id, consumer_agent_id,
    scope_kind, owner_workspace_sha256, consumer_workspace_sha256, action,
    effective_at_unix_seconds, expires_at_unix_seconds, recorded_at_unix_seconds
)
SELECT
    capability_id, revision, generation, owner_agent_id, consumer_agent_id,
    scope_kind, owner_workspace_sha256, consumer_workspace_sha256, action,
    effective_at_unix_seconds, expires_at_unix_seconds, recorded_at_unix_seconds
FROM memory_federation_events;

INSERT INTO memory_federation_heads_v23 (capability_id, revision)
SELECT capability_id, revision FROM memory_federation_heads;

-- The old head table is the only compiled foreign-key child of old events.
-- Drop the child first; new heads already reference the copied event table.
DROP TABLE memory_federation_heads;
DROP TABLE memory_federation_events;
ALTER TABLE memory_federation_events_v23 RENAME TO memory_federation_events;
ALTER TABLE memory_federation_heads_v23 RENAME TO memory_federation_heads;

CREATE TRIGGER memory_federation_events_no_update
BEFORE UPDATE ON memory_federation_events BEGIN
    SELECT RAISE(ABORT, 'memory federation events are immutable');
END;

CREATE TRIGGER memory_federation_events_no_delete
BEFORE DELETE ON memory_federation_events BEGIN
    SELECT RAISE(ABORT, 'memory federation events are immutable');
END;

CREATE INDEX memory_federation_consumer_heads
ON memory_federation_events(consumer_agent_id, capability_id, revision);
