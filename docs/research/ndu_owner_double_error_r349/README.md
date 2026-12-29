# Owner publication double-error retention — R349 actual verification

Publication previously discarded the original rejection if the follow-up recovery probe also failed. The owner now returns `RecoveryProbeFailed { primary, recovery }`, preserves the existing recovery fence, and exposes the original error through `std::error::Error::source`.

## Verified behavior

Three new bounded filesystem regressions cover distinct validation/recovery failures, two failed recovery reads, and an unchanged single validation failure. They also check the current-view fence, unrelated-operation rejection, unchanged durable files, restoration of the exact checkpoint, and successful same-operation reconciliation and terminal retry.

The exact staged code passed `just fmt`, followed by `just test -p codex-hepta-learning-artifacts --offline --locked`: **193 tests ran and passed; 2 subprocess worker fixtures were skipped as standalone tests.** The full original stderr, command, H terminal states and byte identities are retained in `COMPLETE_ORIGINAL.json`. The compiler completed in 9.26 s; nextest reported 5.662 s. These are one finite verification, not performance benchmarks.

The source and Cargo.lock were identical before and after the test. This change does not alter Cargo manifests, lockfiles, admission, selection or model adoption. The test covers this crate in an isolated copy of the complete fixed codex-rs workspace; it is not a full-workspace CI claim.

## Minimal change and compatibility

The existing owner module is already 812 lines. This three-hunk correction keeps primary error capture, recovery fencing and error chaining in their existing causal location; splitting the owner state machine here would broaden both scope and risk. It becomes 828 lines.

The public error enum gains a variant. Reviewed repository callers remain compatible. External exhaustive matches may need to handle the new variant.

## Original failed attempt

The first source staging attempt rejected the repository's normal `vendor/bubblewrap/LICENSE -> COPYING` link before extracting files or starting compilation. V2 first inventoried the fixed tree, permitted only that exact in-tree link, and preserved it. The original failure remains in the execution record; it was not a failed scientific run.

The full source-only proposal remains immutable at blob `530dae1d2844d7ba5dc8b59171ffb99302b820e0`. Formatting changed only the newly added test layout. Actual byte identities and verification scope are in `ACTUAL.json`.
