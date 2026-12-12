# Linux diagnostic native qualification, epoch 3

## Exact source and historical failure

Freeze product `d124eb77381dca419a0ceba49167fe251171da82`,
tree `295b013620e37ea27e572bd52fcf12bc57fa121e`.
Its source stage is `56d7842ccacc2bd5a65ff26d33565f804acc051e`;
both stages descend from original qualifier
`674d37b241e814ec241f95dc234a355da1db7fe8`, the exact formatter baseline.

Original run 46722255971 compiled and ran complete packages on Linux and
Intel. Linux passed 1227 ordinary tests and Intel passed 1225; each retained
18 ignored identities and all 31 required ordinary passes. The first
cross-UID owner parent passed on both. The synthetic Memory owner parent
then failed with a generic write-confirmation error. The wrong-cut and live
Worker parents, fix and final format were not reached. The original
artifacts do not establish whether Memory had committed: that outcome
remains UNKNOWN. ARM had no runner or steps and was cancelled for an
UNKNOWN cause. None of these results is reclassified by this new source.

The diagnostic product changes ten Rust files, including two new modules.
Cargo manifests, Cargo.lock, MODULE.bazel.lock and BUILD declarations are
unchanged. The original real lock qualification at
`eae8ee4a27bdfeafd2bec3c7417c35c46e44e033` remains historical evidence
for its exact product; no new lock generation is claimed here.
SOURCE_PINS retains every old critical path, updates changed actual bytes,
adds both new modules and pins the existing read-only SQLite implementation.

## Failure observations and their limits

The new production and client diagnostics expose bounded static stage
identities while preserving the original failure outcome. The synthetic
fixture first retains both original results and synthetic inputs. It reads
the owner's current signed reply through the existing checked client,
records the verified head, then stops Agentd. Only after confirmed stop
does it make a bounded disposable copy of its own Memory files and query
that copy through the existing read-only SqliteConfig API.

Stdout records source-file hashes/sizes, per-copy database counts and at
most the first three Memory revision rows, checked owner heads, and
stop/cleanup results. Each database query result and close is emitted as
it occurs. The copied database directory is private and temporary and is
deleted; its bytes do not enter the qualification archive. Raw signed owner
replies are not retained. No full canonical cut is computed. These partial
observations are not an independent proof of commit or noncommit.

The fixture never replays either uncertain original write, resets Unknown,
repairs or migrates the original database, or repeats a provider request to
obtain a better outcome. Every new job uses a fresh fixture. The composed
positive fixture now opens its already-closed Memory readback with the
same existing read-only pool; its original SQL and assertions remain.

## Original gates preserved

The runner, binding helper, reporter and 39 pure controls are byte-identical
to epoch 2. All seven complete packages, 31 required ordinary identities,
18 frozen ignored identities and four distinct explicit same-binary
parents remain. Every actual active inventory case must pass exactly once
in original JUnit. Ignored identities are not treated as executed.

The first three parent commands are unchanged. The fourth still selects
one case with explicit libtest `--test-threads 2` for separate fixture JSON
and result lines. Its zero-filtered denominator and all existing fixture
JSON bindings are unchanged. Full tests and all four parents precede
`just fix` and `just fmt`; no native test runs afterward.

Retain complete-suite threads 2, retries 0, original per-test deadlines,
2700-second command bounds and the 90-minute job bound. Freeze six
production and every actual test executable after full inventory, before
native tests. Keep all source, binary, result, ignored-identity and cleanup
gates. Preserve all logs and selected pinned source bytes on failure.
The failure-only diagnostic JSON remains in the original parent log;
the runner does not import it as authority or turn it into a passing result.

## Linux-only interpretation

This is one new automatic Linux job on ubuntu-24.04, not a retry or
replacement for either original Darwin job. It cannot close their platform
gates or establish three-platform success. Native qualification is NOT_RUN
at this source freeze. No old run is dispatched, retried or cancelled.

Controlled-provider and synthetic records are not natural external-user
trajectories. Memory remains private and Provisional. No VerifiedReplay,
teacher correctness, training, useful-work payment, full physical cost
meter or foundation-model capability is granted. Operator configuration
does not establish external-user training consent.
