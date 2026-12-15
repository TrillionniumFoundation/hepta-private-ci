# Separate dev Memory owner: full Agentd qualification

This runner freezes product `f641cc8c7e154c2298b2229da0c6a55d79d2e752`,
including the exact three CLI subprocess controls. The completed original lock
run `46647328591` generated the unchanged lock blob
`14aa1e84d3f064cbfbec69b528b725740fe21b8c`. This runner does not repeat lock
generation or alter the product. Source formatting and native execution are
pending until the real workflow finishes.

## Original execution and complete denominator

The only package selector is `-p codex-hepta-agentd`. The runner builds the
source Codex executable and the three Agentd binaries, then asks the pinned
nextest version for the complete Agentd test inventory. This invokes test
harnesses only to enumerate their names; it is not a test pass. Every suite must
be listed, every ordinary test must match, and only original ignored tests may
be excluded. The three new owner CLI controls must be present and active.

The real native command is
`just test --locked -p codex-hepta-agentd --test-threads 2 --retries 0`.
All nonignored inventory identities must appear exactly once and pass in the
fresh original JUnit. The complete original nextest summary must match the active
and ignored inventory counts. There are no test-name filters, platform swaps,
new retries, or increased per-test deadlines. The original recovery-frontier
case is part of this complete package and remains subject to the same gate.

The inventory's actual Cargo package ID and non-test binary entries must bind
the three Agentd executable paths. All four production binary identities are
recorded before and after preparation, frozen after that exact package build,
and checked again after native tests, scoped fix, and final format. Executable
bytes are not uploaded; their paths, byte lengths, and SHA256 digests are.
The source Codex path is the explicit existing cognitive-fixture environment
input. Enumeration does not grant any Memory or learning capability.

Only after the complete native command and its full inventory gate succeed does
the runner execute `just fix -p codex-hepta-agentd`, followed by
`just fmt --base a468dec1a7b91e39c82b82f989c292853ce87294`. There are no tests
after fix or format. Any source drift or binary change fails the qualification
and preserves the actual difference.

## Reporting, temporary paths, and evidence

The sole change under `codex-rs` is explicit local-profile JUnit output.
The profile's other settings and all original test budgets remain unchanged.
Nextest writes this report under its workspace-root store:
`codex-rs/target/nextest/local/junit.xml`. The path is not inferred from
`CARGO_TARGET_DIR`. A preexisting report fails the run.

The canonical private short temporary-root helper is the exact already
qualified source at `ab037520e7eec04f6fbb6e457dcd866f832194a4`. Its eight
unchanged controls must pass first. The wrapper records cleanup on success or
failure and requires real cleanup for success. This is an explicit fixture
configuration; default long-path production behavior is outside this result.

Every attempted command gets a create-only intent before launch. Original
complete logs, inventory, JUnit, selected raw source files, metadata, executable
identity phases, source changes, and a full manifest are retained on every
observable exit. Runner hard termination may prevent final preservation; such
an incomplete run remains unknown or failed. No successful cleanup or evidence
is inferred from a cancelled job.

The reader uses the actual metadata schema from nextest 0.9.152, commit
`26ebeda79b9ae1d008cf64ddb01984bcaa6e1239`, file
`nextest-metadata/src/test_list.rs`. Wall time and waited child CPU cover these
engineering commands; checkout, tool installation, unobserved process work, and
external energy are excluded. These are not useful-work billing measurements.

## Authority scope

The source implements explicit operator initialization and informational status
only. Distinct configured UIDs are validated, but this stage does not execute a
cross-UID socket session. It opens no Memory store and grants no production
mutation capability. There is no RPC, cold capture rehydration, teacher truth,
semantic adapter, training, adoption, or reward. Later concrete RPC and Memory
integration must receive a separate source epoch and native qualification.
