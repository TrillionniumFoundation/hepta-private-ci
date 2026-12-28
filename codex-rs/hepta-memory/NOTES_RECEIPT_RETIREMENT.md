# Managed Notes receipt retirement

**Historical exclusion counterexample, 2026-10-23.** A later actual
competitor returned `Ok(ProductionQueuedReceipt)` and committed SQLite changes
while the metadata-retirement callback was still held. The read-only pool's
`BEGIN IMMEDIATE` did not provide the intended writer exclusion. The earlier
59/59 and 33/33 results remain historical test results; their short pending
observation does not prove mutual exclusion. Notes retirement and the HOS2 and
pre-effect paths sharing that old barrier were reopened. The subsequent
physical writer-lock repair has historical component results recorded below.
Those results do not qualify the current combined source. No physical
Current/recovery safety is claimed from the old read-only barrier.

The [actual competing-writer counterexample](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2f35755fb403f9e39cd966cfbbbf0713bf2a7126/codex-rs/hepta-memory/acceptance/2026-10-23-retirement-counterexample/README.md)
retains both failing phases, original source deltas and exact binary hashes.

The managed durable writer must retain an application receipt until the exact
terminal operation and its whole-owner recovery cut have been acknowledged as
Current. Losing that receipt earlier could make a recoverable local operation
lose its only application outcome evidence.

`cognitive_checkpoint_bind.rs` installs one private `BoundOwnerPublication`
capability during consuming bind. `cognitive_checkpoint_publication.rs` erases
only the original coordinator's transport type; it owns no store handle, key,
Objective sender, operation ticket or additional journal. All cleanup uses
that same coordinator and the original whole-pool commit gate.

The withdrawn implementation used the read-only transaction described in the
counterexample. The current `production_notes_owner.rs` instead calls
`CognitiveStore::begin_checkpoint_barrier` in `cognitive_store_gate.rs`.
Its private `SqliteReadBarrier` acquires the actual SQLite writer lock on the
original database, then enables `query_only`, with an always-false commit hook.
The same held transaction covers exact terminal receipt validation, complete
recovery-anchor capture, `acknowledge_bound_owner_transaction`, and the
synchronous target metadata callback. The original authority and live verifier
are checked after the final await and immediately before that callback.
Polling and read-only lease queries retain the observation path; they do not
dirty Current merely to observe it.

The managed path never falls back when the bound capability is missing.
Protected protocol acknowledgement and SQLite transaction-settlement
acknowledgement are separate boundaries: `CheckpointAttempt` covers the former,
while `TransactionAttempt` spans barrier acquisition and the explicit awaited
rollback. An unacknowledged guard permanently fences the pool generation.
After a matching typed target ACK and successful rollback,
`finish_application_retirement` retains the ACK in the original event chain and
acknowledges the resulting whole-owner cut; an exact already-recorded ACK does
not dirty Current again.

A refusal before target entry leaves the application receipt in place. If the
metadata callback has already run, a later cancellation, rollback failure or
lost ACK does not prove that the callback was undone. Recovery must use the
retained original operation, terminal receipt and exact ACK evidence; it must
not redispatch the application effect. Retained terminal readback is not
permission to reopen a fenced writer. The protected ACK reader also rejects
Dirty, foreign, unknown or fenced observations. Unmanaged legacy fixtures keep
their separate contract. HOS2 retirement and pre-effect publication require
their own current-path qualification.

[The retained acceptance records](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2f35755fb403f9e39cd966cfbbbf0713bf2a7126/codex-rs/hepta-memory/acceptance/2026-10-23-notes-retirement/README.md)
include the original premature-retirement failure, the invalid stale-binary
run, the fresh 59-case owner run, 33 shared regressions and finish checks. These
component fixtures do not qualify the physical Root store or crash recovery.

## Subsequent physical exclusion repair

The original read-only exclusion claim above remains withdrawn. The historical
2026-10-23 record for frozen `2ff0a02710` reports 74/74 in the repaired physical
writer-barrier and pre-effect Current scope, including all original 67 cases
in one run and 9 real SIGKILL cases. This does not retroactively validate the
old barrier or establish a pass for later protocol and transaction-settlement
changes. Current formatting, compilation and native qualification remain
separate gates.
See [the actual replacement design](OWNER_PUBLICATION_BARRIER.md) and
[its original success/failure records](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2f35755fb403f9e39cd966cfbbbf0713bf2a7126/codex-rs/hepta-memory/acceptance/2026-10-23-owner-barrier-effect-entry/README.md).
