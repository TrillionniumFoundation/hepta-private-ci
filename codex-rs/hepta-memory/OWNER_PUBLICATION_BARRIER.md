# Original owner publication and synchronous effect entry

## Problem and implementation

The earlier read-only publication connection did not provide the intended
writer exclusion through `BEGIN IMMEDIATE`. Competing Notes writes committed
while the old retirement callback was held. The former exclusion qualification
is withdrawn; its original failures remain published.

The original State configuration now supplies a private lock-only transaction
in [sqlite_read_barrier.rs](../state/src/sqlite_read_barrier.rs). It opens the
same original owner database with write-capable locking, installs an always
false commit hook, acquires the real writer transaction, then enables
`query_only`. Cancellation closes the connection rather than returning an
intermediate write-capable connection to a pool. The opaque transaction is not
a new grant, state ledger or writable owner factory.

`CognitiveStore::begin_checkpoint_barrier` in
[cognitive_store_gate.rs](src/cognitive_store_gate.rs) binds this physical
transaction to the original store and commit gate. It bypasses the
normal mutation checkout hook only to acquire publication exclusion: an
observation must not itself dirty Current. Its database/owner identity still
comes from the original retained configuration. No public wire chooses a
database or supplies SQL. All normal writer/fence rules remain in force.

## Publication, retirement and effect flow

Notes/HOS2 metadata retirement holds this exact owner transaction while
capturing the complete terminal prefix, obtaining its independently bound
whole-owner Current acknowledgement, rechecking the original live authority
and entering the original synchronous metadata callback. Failure before that
callback retains the application receipt. If the callback has already run,
a later lost ACK, cancellation or SQL settlement failure is not proof that
metadata retirement was undone; retained operation and exact ACK evidence
must guide recovery without another application dispatch.

Protected protocol ACK and SQLite settlement ACK are distinct. The current
`CheckpointAttempt` requires the exact protocol ACK and final live checks.
A separate `TransactionAttempt` is created before barrier acquisition and is
acknowledged only after an explicit awaited rollback, including known error
paths. Dropping either unacknowledged guard permanently fences the pool.
Managed Notes then records a matching target-validated ACK through
[production_retirement_ack.rs](src/production_retirement_ack.rs) in the original
owner journal and publishes the resulting Current cut. An already-recorded
exact ACK avoids a new Dirty transition.

Managed Notes/HOS2 dispatch uses the same transaction for its pre-effect
boundary. It retains the original Entered facts and acknowledges their exact
Current before original FinalUse claim/enter and synchronous channel entry.
[production_effect_entry.rs](src/production_effect_entry.rs),
[operation_claim_entry.rs](src/operation_claim_entry.rs) and
[local_effect_entry.rs](src/local_effect_entry.rs) preserve the original claim,
nonce, request, reconciliation and settlement owners. A missing publication
capability, cancellation or unknown protected acknowledgement cannot call the
effect channel or itself supply a rejection/reauthorization proof. Only an
actual synchronous FinalUse claim/entry rejection before target entry can
create the private, exact-event `NotesPreDispatchRejection`; that proof does
not replace an application receipt or permit receipt retirement.

Known FinalUse rejection releases the physical lock through the explicit
rollback/settlement acknowledgement before original durable settlement. A
previously checked-out competing transaction can still be rejected by the
original permanent commit gate; a fresh valid admission is a separate
operation. The synchronous entry contract in
[production_writer.rs](src/production_writer.rs) does not cover arbitrary
adapters that postpone the effect until a returned Future is polled.

## Historical verification and current qualification

The frozen `2ff0a02710` record reports 74/74 without retry, including every
original 67 case in that same run. Its 9 real SIGKILL cases finished in 23.521s
under the original 60s watchdog. Those tests directly observe SQLite BUSY
during retirement and effect entry, refuse COMMIT even with query_only
disabled, preserve Current/token on ordinary polling and fence a managed owner lacking the serialization capability.

The historical pre-effect negative entered the channel once when zero
entries were required. The original66/67 missing-fence failure,73/74 stale-checkout fixture
failure and final74/74 are preserved, together with source/test ELF identities.
Scoped fix made no source change; committed-range formatting/check passed.
Those original-owner and explicit issuer/checkpoint/channel fixture results
qualify only the historical component identified by that record. They do not establish installed Root, physical
image durability, real-device effects, a cold writer or persistent CPU G2.

These records do not establish that the current combined source, its separate
SQL-settlement guards or typed retirement-ACK path passed those runs. Current
qualification must bind the actual candidate and use these same owner paths
with the Root material publisher, exact-cut recovery factory and Host/Session
process handoff, retaining the original native time limits and real
two-generation crash cases. No default CLI setting activates authority based
on these historical component receipts.

See [the original success/failure records](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2f35755fb403f9e39cd966cfbbbf0713bf2a7126/codex-rs/hepta-memory/acceptance/2026-10-23-owner-barrier-effect-entry/README.md)
and [the old exclusion counterexample](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2f35755fb403f9e39cd966cfbbbf0713bf2a7126/codex-rs/hepta-memory/acceptance/2026-10-23-retirement-counterexample/README.md).
