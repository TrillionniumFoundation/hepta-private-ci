# Fleet durable-store and retained launch-reader activation

## Candidate and purpose

This increment is based on `271b77edd71d7690b4b597a2bffeb387728aadd4`.
The preceding commits repaired the actual authority/SQLite commit boundary,
restored the exact original SQL, bound completed mutation readback to the full
request, registered the six-axis authority port, and composed the two unique
SQLite owner-pool helpers with the current state implementation. This increment
connects their retained Fleet implementation to explicit Cargo and Bazel entries.

It is an activation candidate awaiting native compilation, tests, and lockfile
generation. Rustfmt syntax acceptance and the static module inventory are not a
Rust typecheck or production acceptance result. CALLERS allowlists are unchanged.

## Explicit surfaces

`durable-store` enables the optional `codex-state`, `sqlx`, and `tokio`
dependencies. All retained durable owner modules are registered behind that
feature. Tokio's runtime feature is required by the retained blocking commit
owner; the actual test harness also enables macros, multithreaded runtime, sync,
and time support. The portable resource/execution DTOs retain their original
types and do not open a database or confer launch authority.

The default `authority_port`, `lease_ledger`, `FleetAuthorityPort`, and
`FleetAuthorityError` remain the original three-axis API. The default
`hepta-fleet-leased` binary is unchanged. The versioned six-axis API and the
explicit durable library provide their own existing names; this change does
not silently route the legacy daemon into the durable store.

Bazel's default library remains default-featured. Its existing unit-test library
mechanism receives `durable-store`, and `hepta-fleet-durable-lib` provides an
explicit production library target. Both original SQL files are compile data.

The original retained program hashing implementation requires
`aws-lc-rs =1.18.1`, with only `alloc` and `non-fips`, plus the workspace `libc`
dependency for native file-open flags. The workspace already contains that
AWS-LC version. There is no algorithm, preimage, digest-domain, or wire-format
change.

## Composition with current registry gates

The historical registry/release implementation was used as a reference for
module and API composition, not selected wholesale. In particular, the
following stronger current behavior remains intact:

- New owner roots are created privately with the current Unix creation mode.
- `load_agent_for_spawn` and the complete lifecycle/Starting-generation checks
  remain unchanged.
- The current `preserve_root_reader_mode` implementation runs at the original
  point before file writes. The old `preserve_control_read_access` helper is not
  substituted.
- `release_entry_exists` still uses non-following metadata. A retained directory,
  dangling symlink, or looping symlink cannot be treated as absent revocation.
- `resolve_release_binding` retains both admissions surrounding the observed
  policy frontier.
- Current release tests remain byte-for-byte intact. The retained launch-reader
  tests retain their complete bodies and assertions, with only a new child test
  registration appended.

`resolve_release_with_catalog` contains the current per-Agent validation body,
including non-following revocation presence, allowance schema/identity,
manifest-digest equality, and the same error handling. The original public
`resolve_release` delegates to it with the original complete-byte catalog
resolver. The retained prepared and pinned readers use that same admission body.

`publish_release_allowance` extracts the current exact-idempotence publisher,
including non-following presence and immutable append-only JSON publication.
Both ordinary allowance publication and the retained prevalidated API call it.
The latter cannot replace an existing dangling allowance name.

`resolve_release_contents_with_context` factors the existing closed directory
sets, manifest versions, release identity, argument validation, and immutable
program checks. The ordinary resolver supplies the original bounded manifest
read and full program hashing. The held-reader resolver supplies its original
manifest/FD facts without omitting the shared structural checks.

## Held readers and authority

The retained cache, prefix, and preparation modules keep their original source
bodies. The cache stores complete-byte facts only for an unchanged file and
manifest under protected root custody. Ordinary installations continue to read
the complete program bytes. The snapshot includes file identity, ownership,
mode, links, size, timestamps, and the protected namespace. Actual file
descriptors survive preparation and complete-byte promotion.

The restored public `PreparedReleaseRead`, `ReleaseReadPin`,
`VerifiedLaunchDigest`, and `VerifiedLaunchProgram` have the original opaque
constructors. A descriptor/preparation is not a launch permission. Current
per-Agent admission is rechecked on resolution; native execution still requires
the existing durable lease, context, owner, containment, and launch lifecycle
checks. Native containment proof remains Linux-specific and fails closed on
other platforms; registering portable SQL/DTO code does not create macOS or
Windows native process-proof support.

## Tests retained and added

The syntax-level module inventory now reaches all 69 library Rust files across
all cfg states, including every retained durable, capacity, release digest,
prefix, preparation, and launch-reader test file. It reports no unresolved
external module. The remaining Rust source is the unchanged Cargo-discovered
legacy binary, which is intentionally outside the library closure. This count
includes ignored/root-only and platform-specific tests and is not an executed
test count.

The actual registered commit regressions exercise all four mutation cases
(issue, renew, revoke, local renewal), caller cancellation, a concurrent
revocation, fresh commit-time expiry, a real SQLite writer wait, and a real
deferred-FK COMMIT failure. The original retry, owner clock, restart, revocation,
capacity, local acknowledgement, process-proof, and native containment tests
remain registered. Completed mutation replay tests still retain the original
receipt/witness and reject full-request substitutions.

Two new native filesystem tests compose the held readers with current gates:

1. Prepared and pinned readers reject directory, dangling, and looping
   revocation entries, both through the current registry and after reopening
   it. Descriptor reads, complete verification, binding reads, and allowed-list
   reads all reject, and the actual retained marker remains unchanged.
2. A prevalidated allowance rejects a dangling existing allowance entry without
   replacing the link or creating its target.

## Evidence and remaining validation

`fleet-durable-activation-static-validation.json` records the native rustfmt
job, input/output hashes, and the exact static module/test inventory. Native
rustfmt read the six changed Rust files through stdin against the immutable
`0a5496dfed0ce22b8c77bbb53c614002dfc4e9db` configuration, returned zero, and
wrote no native source. Its only warning was the installed stable formatter's
existing `imports_granularity` limitation. A read-only workspace manifest graph
with this Fleet manifest found no dependency cycle back to Fleet.

The original SQL blobs are still exactly:

- `durable_schema.sql`: `920ab7793fc5d433e6ecd7593a969620f4decc15`.
- `durable_execution_schema.sql`: `0e6674bd67d2472b0831a071b5f3ef2fb9a855b7`.

The schema version, lineage, migration body, SQL checksums, receipt encoding,
and old database behavior are unchanged. Original SQL execution and rollback
evidence are in `fleet-original-schema-validation.json`.

The coordinated native change still must generate Cargo and Bazel lock updates
and run `just bazel-lock-update`, as required by `AGENTS.md`. Required Rust runs
are default `just test -p codex-hepta-fleet`, explicit
`just test -p codex-hepta-fleet --features durable-store`, and the state
`sqlite::owner_pool::tests` tests from the preceding commit. Keep the original
ignored/root-only tests explicit rather than treating default skips as passes.
The native formatter/linter and Bazel lock check remain required. No full
CALLERS success, compiler success, runtime test success, or product-daemon
durable adoption is claimed by this candidate.
