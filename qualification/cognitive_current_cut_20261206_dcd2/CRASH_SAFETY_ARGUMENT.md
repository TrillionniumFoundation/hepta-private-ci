# Current-cut Memory: conditional crash-safety argument

This document describes the candidate source sealed by manifest Git blob
`39e37ca365a7bb34d5d39d62441431e51c2cddf9`. Native qualification is tracked
separately; this argument is not evidence that a particular run passed.

## State and trust assumptions

Let `D` be the original Cognitive logical state and let `A(D)` be the exact
current-cut anchor computed by the existing coherent SQLite recovery code.
The independently retained external value is one of Uninitialized,
Provisioning, Current(A), or Pending(A_old, operation_digest), with a fixed
root/agent/authority scope commitment and a monotonically increasing sequence.

The host must retain the Memory frontier, the actual authority registry frontier,
and the protected clock floor outside the Cognitive rollback domain. The file
frontier's exclusive owner, acknowledged CAS durability, complete history
validation and fail-closed behavior are assumed. Simultaneous rollback of all
host-controlled domains is outside this model. A custody digest records that
deployment assertion; it cannot prove independent custody.

The original exact-cut recovery must reject a valid but logically different
database, bind the source owner and schema, and refuse ambiguous publication.
SHA-256 collision resistance and the original framing are assumed. Physical
SQLite layouts with the same complete logical state are intentionally equivalent.
The wrapper exposes no raw writable CognitiveStore and serializes every supported
mutation. Other direct writers must remain excluded by the original recovery
fence. This narrow API does not cover arbitrary future Memory mutations.

## Required order

For one already-selected private source/Memory/grant mutation, admission consumes
the actual kernel-registry token at `with_dispatch_boundary`, whose bounded local
callback durably publishes Current(A0) -> Pending(A0, op). Only then does the
original mutation execute. Its successful return is followed by coherent anchor
capture and Pending -> Current(A1) CAS. Only the acknowledged last CAS permits a
successful result to escape. This chooses the durable intent publication as the
authorization linearization point. Revocation before it denies admission;
revocation afterward denies future admissions and uses, while the single already
admitted bounded operation may record its completion. This semantic choice is
included in the issued operation/payload binding.

## Crash and uncertainty cases

| Last durable external state | Possible local state | Cold behavior |
| --- | --- | --- |
| Current(A0), before intent | D0 | Exact-cut recovery may accept D0; the new mutation has not entered. |
| Pending(A0, op), before local commit | D0 | Refuse. A0 is diagnostic previous state, never a recovery authority. |
| Pending(A0, op), after or during local commit | D0, D1, or uncertain | Refuse, including an apparently clean local transaction failure. |
| Pending(A0, op), after anchor capture | D1 | Refuse; a calculated anchor alone is not an acknowledged current cut. |
| Current(A1), after successful final CAS | Any restored candidate D | The original recovery accepts only A(D)=A1; an older different cut is denied. |
| Final CAS outcome unknown | Pending or Current(A1) | The live owner fences. A later cold owner follows the actually retained value; Pending refuses and Current(A1) still requires exact recovery. |

Thus a crash after a local commit cannot leave an externally acceptable stale
Current(A0): the acknowledged Pending preceded that commit. This is the missing
ordering in the unsafe pattern "local commit, then try to update a Current anchor."

An ordinary mutation error, cancellation or anchor-capture error does not establish
that no SQLite commit occurred, so the wrapper leaves durable Pending. A CAS
error also fences the in-memory owner. The protocol intentionally sacrifices
availability where status is uncertain instead of inventing rollback success.

Fresh bootstrap uses the analogous Uninitialized -> Provisioning -> Current order.
The Cognitive directory is created exclusively and its parent entry is synced;
an existing directory is never opened through the bootstrap path. Even after a
successful initial capture, the exposed owner is obtained only by the original
exact-cut recovery. Provisioning after interruption is not reinterpreted as
permission to bootstrap again.

## What this closes, and what it leaves open

Under the stated custody and original-kernel assumptions, restoring only a stale
Cognitive snapshot cannot make the wrapper accept a logically older state as its
current acknowledged cut. Actual registry grants, live revocation checks and
the private ProductionAuthorityLease material are used rather than a test issuer
or descriptive JSON token.

Pending reconciliation is deliberately not implemented. Neither the previous
anchor, a fresh scan of the suspect DB, a new directory nor a reset external floor
is an acceptable substitute. A separate authenticated reconciliation protocol is
needed for availability after such an interruption.

The original Replay consumer acquires SQLite transactions to stabilize reads and
rolls them back after consumption; it does not commit a new logical Memory state.
The wrapper preserves its callback result and source postcheck independently.
A callback that trains a head still needs the separate genuine ModelUpdate lease
and strict journal, including the journal's UNKNOWN handling after cancellation.

The tested FileAuthorityFrontierStore has a finite 16 MiB history cap and revalidates
the complete retained history. Clock verification itself advances a durable floor.
No throughput, compaction, continuous 20-hour high-frequency service, remote
attestation, independent teacher utility, FinalUse or PoUW reward is established
by this protocol.
