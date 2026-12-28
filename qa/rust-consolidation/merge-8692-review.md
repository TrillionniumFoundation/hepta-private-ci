# PR 8692: terminal federation revision on the current migration chain

## Provenance and scope

This is a normal two-parent merge of donor
`2cb1c649daca80cd039375803b9ba4c066eb5b90` into
`db09e69ed82b8705ed588c56573ff5b3fbb2b920`, prepared in the independent
`review/federation-terminal-revision-9d500` worktree branch. The ordinary Git
merge base is `9b849ab60cb26677831b3fcac409317093e9585e`.

The donor declares five paths. The real merge produced three conflicts:
`cognitive_federation_migration_tests.rs`, `cognitive_schema_tests.rs`, and
`cognitive_store.rs`. No synthetic merge base or whole-file ours resolution
was used. Root integration and remote/HIA refs were not changed.

The missing donor SQL blob was fetched through the GitHub connector and its
Git blob identity was checked before insertion into the local object store:
`6dd942d008953ecf4735b2f48278c72322aa7912`, 4,267 bytes.

## Actual production integration

The existing canonical chain already occupies versions 1 through 26; version
17 belongs to `0017_kernel_operation_destination_terminal.sql`. Therefore the
incoming `migrations/0017_federation_terminal_revision.sql` is integrated as
`migrations/0027_federation_terminal_revision.sql`. Every existing migration
1..26 is byte-identical to the first parent, and migrations 1..16 are also
byte-identical to the donor. The original donor file is retained unchanged at
`historical_migrations/federation/0017_federation_terminal_revision.sql` and is
compiled into a real historical SQLx regression fixture, not the canonical
migration chain.

The production Rust delta reserves revision 1025 only for revoking the final
ordinary grant. Grant issuance remains bounded at 1024. Decoding accepts 1025
only with action `revoke`, and rejects every higher revision. Existing owner,
scope, stable identity, current grant equality, checked arithmetic, generation,
transaction, and compare-and-swap checks remain in place.

The new SQL retains all donor constraints, immutable-event triggers and index
definitions. Before rebuilding, it also rejects incoming foreign keys to either
owner table, except the compiled heads-to-events relationship. The guard is
case-insensitive and runs before any copying or DROP, so an external CASCADE
cannot delete unowned extension rows. Foreign-key enforcement stays enabled.
The original extension-index/trigger guard is retained.

## Conflict and dependency decisions

| Path/group | Resolution |
| --- | --- |
| `cognitive_federation_migration_tests.rs` | Preserve all five existing tests, including the donor's three cases and current FK/CASCADE tests. Use the actual 0027 SQL, legacy-16 and current-26 fixtures, and expected migration 27. Remove only the obsolete `federation_peer_pools` initializer, absent from the current `CognitiveStore` type. Register the tests for real. |
| `cognitive_schema_tests.rs` | Keep the full 159-object current inventory, retain its selection/weak-trigger assertions, and add the donor's terminal test module registration exactly once. |
| `cognitive_store.rs` | Recompute the exact persisted-DDL oracle from the complete 27-chain. Do not accept the donor's migration-17 oracle or preserve the obsolete migration-26 oracle. |
| `cognitive_migration_lineage.rs`, `cognitive_store_open.rs` | Advance the reviewed complete target to 27. Ordinary open recognizes either the complete exact replay-26 predecessor or complete exact replay-27 ledger. It never aliases individual checksums or accepts a mixed/short historical ledger. The read bound includes one extra row. |
| `cognitive_schema_profile.rs` | Advance the explicit approved target and replay target to 27; retain every historical relocation, checksum comparison, owner witness check, and plan digest. Read one row beyond the new target. |
| Existing migration/store/schema-upgrade tests | Extend complete target expectations from 1..26 to 1..27. Extra-row attacks now insert 28 after 27, preserving the one-beyond-approved rejection. Historical relocation 23 to 26 remains unchanged. |
| `production_hos2_proof_tests.rs` | Preserve the original owner-witness assertions and genuine version-23 input. Verify the fixture has no federation history, restore the original migration-2 federation DDL, and remove only later fixture versions 24..27 in one transaction. A ledger-only downgrade would leave new table definitions and is not used. |

The entire preexisting federation test block was compared with index stage 2
after only the documented fixture/type/version adaptations; it matches exactly.
All three donor test names remain present. Three additional Rust regressions
exercise original donor-17 rejection, complete replay-26 forward migration with
all original ledger columns retained, and rejection of mixed/extra replay-26
history. The module now registers eight actual tests.

## Reproducible SQLite evidence

Run from the repository root:

```sh
python3 qa/rust-consolidation/validate_8692_sqlite.py
```

The recorded run used SQLite 3.55.0. It executes the actual SQL with foreign keys
and recursive triggers enabled, retaining transaction ownership rather than
using an implicit-commit script runner inside a transaction. Results and all
26 prior SQL SHA-256/SHA-384 values are in
`merge-8692-sqlite-validation.json`.

The canonical JSON manifest of old paths and hashes has SHA-256
`69919aff09aa32bec5ce1bb8b3a6e2e3f12f678554d6cce6844af04d255bb597`.

The script independently reproduces the old oracle
`f3aaa82dee3eb17265c35058d1057d5eb42f7f29b8404191b46cd12488291adb`
before applying the new migration. Canonical and replay histories then both
produce
`c3ab97529ad553eccd70604d6f8a56ceddb7325517bcbaffd03e9fe6eb6af246`.
The oracle algorithm matches `framing::frame_part` and `verify_store`: each
part has an unsigned 64-bit big-endian length prefix; frame the domain, framed
object count, and each name/type/exact persisted SQL tuple sorted by name.

Eight behavior groups passed: both canonical and replay 26-to-27 migrations;
complete 1024-row history and terminal bounds; explicit rollback; attached
index/trigger rejection; incoming event-table CASCADE rejection; incoming
head-table CASCADE rejection; exact HOS2 version-23 fixture restoration; and
reproduction of the original donor-17 schema/checksum conflict. The two normal
chain cases also verify immutable UPDATE/DELETE triggers and foreign-key checks.

## Historical compatibility and verification limits

A database that really applied the donor's original migration 17 has a different
immutable version-17 checksum from the current canonical branch. This is not
silently relabelled. The new Rust fixture runs those original bytes with SQLx,
requires `VersionMismatch(17)`, then requires production open to reject without
changing schema, federation records or the full ledger. No deployed database
state is inferred from this fixture. An explicitly retained conversion for this
old donor lineage remains a separate unqualified compatibility boundary.

Ordinary canonical/replay-26 opening is covered by the new forward path. This
change does not add the former current-26 oracle as a newly authorized source
profile for the independent schema-upgrade ceremony, nor authorize an old
retained transition targeting 26 to perform migration 27. Those exact-cut
upgrade cases remain fail-closed and require a separately reviewed predecessor
plan. Existing approved historical predecessor profiles and their full owner
retention/relocation tests are preserved with the new target.

`just`, `rustc`, and `cargo` are absent in this cloud executor. The SQLite run is
not a Rust/SQLx test run and does not establish compilation or cross-platform
qualification. Root must run `just test -p codex-hepta-memory`, scoped lint and
the real formatter on the merged candidate. No timeout, authority gate, original
assertion, migration checksum, or qualification threshold was relaxed.

The existing Bazel `compile_data` globs already include both `migrations/**`
and `historical_migrations/**`, including the two newly located SQL files.
No dependency or lockfile changes are needed. Worktree `git diff --check`
passed before staging.
