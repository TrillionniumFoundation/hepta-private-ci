# Compose the original owner pool helpers with current SQLite policy

The retained durable Fleet store calls
`SqliteConfig::open_owner_durable_evidence_pool`, and its original execution
verifier needs `open_owner_read_only_pool`. Both existed only in the unregistered
`state/src/sqlite_owner_pool.rs`, so enabling the Fleet storage feature could
not resolve them.

This increment registers that child module from the existing `sqlite.rs` and
retains its two unique methods and complete original test file. The durable
constructor reuses the current `durable_evidence_path_options`: WAL, FULL
synchronous durability, foreign keys, recursive triggers and the original
busy timeout. The caller's positive connection limit is preserved. The reader
constructor rejects invalid limits and opens only an existing read-only path.
Neither helper establishes a Memory owner, schema, recovery fence or authority.

Four methods duplicated by the retained file already have their canonical
implementations in active `sqlite.rs`. They are consolidated there:

| Retained duplicate | Preserved active implementation |
| --- | --- |
| `open_durable_evidence_pool_guarded` | Current durable profile and mandatory commit hook on every connection. |
| `open_coordinated_durable_evidence_pool` | Current durable profile, asynchronous owner coordination and original final synchronous commit hook. |
| `open_durable_observation_pool` | Existing read-only connection policy, recursive triggers and permanently rejecting commit hook. |
| `open_compaction_pool` | Existing URL-profile delegation with the original four-connection budget. |

Only the duplicate child definitions and their unused imports are removed.
Every existing active function body in `sqlite.rs` remains byte-identical; its
only change is the child-module registration. No predicate, recovery policy,
resource custody, SQLite timeout, test assertion or test registration is weakened.
This is actual registration with canonical implementations retained, rather
than hiding an orphan implementation from a caller scan.

The three original owner-pool tests are now reachable. They exercise the real
connection budget and recursive-delete policy on multiple connections, existing
read-only values with denied writes, and invalid/missing-path rejection without
database creation. Their file bytes remain unchanged. Native `codex-state`
execution is still required; the accompanying validation JSON records only
source identity and composition checks.
