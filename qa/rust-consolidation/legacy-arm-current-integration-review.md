# Original ARM Current integration candidate

## What is connected

This increment follows the exact source/DDL evidence in
`61eed3508177aecf7ad0931b52fef621f953cb8b`. It registers the retained
`cognitive_legacy_lineage` and `cognitive_legacy_transition` implementation under
the existing CognitiveStore recovery owner. It also registers all twenty
original SQLx/protocol tests and five additional composition tests. Registration
and syntax parsing are not native compilation or successful test execution.

The original 147-object schema registry and the old version-23 oracle are now
fixed Rust data. The historical terminal SQL remains blob
`a3e513160453c8d1f50c0e415f7a7460181cfb2b`; canonical migrations 1..27 are
unchanged. The original lineage preserves every existing version, description,
checksum, success bit, install timestamp and execution-time record. Its approved
completion appends the four missing migrations at versions 24..27, as proved by
the preceding real SQLite probe. Historical 23 is an input requiring its exact
retained image; the completed target is 27.

The bounded historical recognizer checks complete prefixes, description bytes,
checksum bytes and lengths, successful status, and checksum storage type. It
distinguishes later canonical prefixes and the complete replay 26/27 histories
before interpreting the shared migration-18 marker. It never chooses individual
checksum aliases. Unknown original suffixes 24..26 and mixed complete ledgers
remain refused. A matching schema oracle does not make original reconciled 22
and historical Replay 22 interchangeable.

## Reviewed ordinary-open compatibility change

Original ARM 18..21 and canonical 18..21 are byte-identical histories. Their
source cannot be inferred from a checksum. The parent explicitly selected the
strict original policy: all four incomplete shared prefixes now require an
independently authenticated Current transition before ordinary open. The
original refusal assertions remain intact. This is an intentional ordinary-open
behavior change, not a claim that those histories can be distinguished.

The upgrade route is the explicit `CognitiveStore::open_with_legacy_transition`
API with the original live verifier, exact writer binding and authenticated
checkpoint transport. The existing `CognitiveSchemaUpgradeHostV1` route and its
approved predecessors also remain unchanged. There is no automatic fallback
from ordinary open to either ceremony. Fresh bootstrap, exact later canonical
prefixes, complete canonical 27, complete replay 26/27, and completed original
27 retain their respective whole-ledger checks. Read-only recovery does not
migrate an incomplete history.

## Original authority and ACK sequence

The transition first verifies owner/profile and the exact registered process,
grant, lease generation, epochs, fencing digest and expiry. It reads the actual
fixed checkpoint peer and requires Current. Under the exclusive owner lock it
copies only retained source descriptors into a private candidate, checks the
complete source ledger and exact captured Current, and validates the original
lease chain before any private migration.

The original `ProductionDurableWriter::open_with_live_verifier` validates the
private candidate's actual lease under the retained verifier. Its handle is
dropped before publication. The completed cut and original lease fence are
read back, checkpointed and flushed. A separate content-addressed image is
retained before any external Current publication. The final image is copied,
verified, checkpointed and reopened; its cut and fence are checked again.

The actual final SQLite `BEGIN IMMEDIATE` remains held across the existing
Dirty -> Publishing -> Current protocol. The original coordinator and sequence
are retained, and the peer's completed Current and live authority are checked
again before pointer publication. SQLite rollback completion precedes its
attempt acknowledgement. Dirty, Publishing, lost ACK, cancellation, missing
retained image, changed source, and revoked authority never enable an old-pointer
fallback or a reset of a fenced pool.

The current recovery reconciliation interface now receives the actual retained
`UnpublishedRecoveryCandidate` identity or an explicit publication-attempted
state. The exclusive owner lock remains held while failed private pools close
and candidates are reconciled. Ambiguous publication leaves the possible active
generation and independent retained image intact. After successful publication,
the sole lock reference passes to the original consuming checkpoint handoff.

This restores the original explicit API's verifier-read semantics. A fresh
verifier read is not, by itself, a mutex that orders external revocation through
pointer rename. The existing guarded recovery publication API is unchanged;
this increment does not install the legacy transition as a new default Root
startup route or claim stronger cross-host publication ordering.

## Same-coordinator handoff

The original handoff source was recovered from blob
`fd70f8313b898b6c7ba3bd56f956932a30c1d54d`. The existing public checkpoint bind
delegates to this shared private handoff after its original exclusive-owner,
unmanaged-gate, owner and receipt checks. The handoff additionally requires the
coordinator to share the exact installed commit-gate generation. No replacement
coordinator, new sequence, permissive verifier or reset method is introduced.

A token comparison confirms that the previous public binding's entire
transaction/Current verification, rollback, coordinated reopen, full store
verification, cut comparison, observation pool and read barrier statements
remain unchanged apart from whitespace and relocation. Known failures close
their private pool before releasing ownership.

Private image naming and file/directory synchronization are in a small sibling
module. The Unix path performs real file and directory sync. The Windows path
retains the existing frozen source-copy policy, accepts only exact generated or
content-addressed image names, and opens existing private children with the
existing path/ACL checks and required write access before real file/directory
flush. It never creates a substitute during flush. Unsupported directory flush
remains an error; no no-op or Windows execution success is claimed here.

## Tests preserved and requested native validation

`legacy-arm-current-integration-validation.json` lists all original and new test
names. The two original files contain **20 tests and 105 assertions**. All test
names, test registrations, failure modes, two-second protocol deadline, and
five-second cancellation timeout remain. Of the assertions, 102 are unchanged.
The three precise adaptations are:

1. The original reconciled-22 identity assertion also covers newly exercised
   historical 23, retaining its old expected value for 22.
2. Complete target length changes from 23 to the approved 27.
3. The append from historical 22 grows from one original terminal migration to
   that migration plus the four missing capabilities: five appended rows.

The original late-ledger rollback test still covers failures at 22 and 23 and
also covers the new final version 27. The original actual-writer-lock probe,
source bytes, nonempty business rows, old ledger columns, Current ACK loss,
pointer interruption, revoked-after-Current refusal and cancellation/resume
assertions are preserved.

The five added tests exercise real SQLx databases or the original actual
Current protocol fixture:

- Canonical 22..27 and complete replay 26/27 still reopen with all original
  ledger rows and business data preserved.
- Interrupted original 24..26 and mixed complete SQL/checksum identities refuse
  both recognition and ordinary open without rewriting source records.
- The equal original-22/replay-22 DDL oracle does not alias their exact ledgers.
- Historical Current23 appends to 27 and survives a lost Current ACK through the
  exact retained image, preserving all 23 original rows and the original image.
- Historical Current23 with a missing image cannot select the old active file.

Run from `codex-rs` using the repository runner:

```sh
just test -p codex-hepta-memory -E 'test(cognitive_store::legacy_migration_probe_tests::)'
```

Expected selected inventory: the original 7 migration probes, the original 13
Current tests, 3 lineage-composition tests, and 2 historical-Current23 tests:
**25 tests**. Do not accept a zero-test or partially filtered run as coverage.
The complete scoped crate run is also required because ordinary open and the
public checkpoint binding are shared by existing callers:

```sh
just test -p codex-hepta-memory
just fix -p codex-hepta-memory
just fmt
```

The historical SQL and new source includes are already covered by both Memory
Bazel targets' existing `migrations/**` and `historical_migrations/**` compile
data. No dependency or Cargo/Bazel lock change is introduced.

## Validation status

The exact original SQL/registry identities and unchanged binding statement
sequence were checked locally. The preceding SQLite execution evidence remains
unchanged. Native stdin rustfmt successfully parsed the candidate sources;
native Cargo type checking, the 25 selected tests, the full Memory crate tests,
strict Clippy and cross-platform runtime behavior remain pending.

CALLERS is deliberately unchanged in this candidate. After actual native
validation, the reviewed `memory_production_writer_open` boundary needs precisely
`codex-rs/hepta-memory/src/cognitive_legacy_transition.rs` registered. A path
allowlist update must not substitute for compilation, executed tests or an
independent production host's Current/publication qualification.
