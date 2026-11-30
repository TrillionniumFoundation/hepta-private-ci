# Real owner publication of a single administrative revocation

This qualification was executed on exact Hepta source
`d28e19fb275915ec6336ca8c0e2a4d87ad871975`. It covers the original artifacts
package with this change. A later stacked branch, Agentd integration or deployed
service requires its own integration evidence.

## Contract and authority

`LearningArtifactOwnerHost::publish_revocation` takes one `StateChange`, a
genuine `SignedCurrentArtifactHeadV1` and the trusted host's current time. The
operation identity is the event ID already committed by the registry/head
signature. The method holds `&mut self` and the existing exclusive writer fence.

The owner reads its real CURRENT registry, derives exactly one additional
`Revoke`, and checks the signed successor against that result. The predecessor,
generation increment, registry, withdrawal scope and storage binding must match;
authority epoch cannot regress. No caller replacement snapshot is accepted.

Every call, including an acknowledged exact retry, verifies the current writer
lease, current head-signing trust and current signature validity. The event's
`evaluator_id` must equal the verified CURRENT signer ID. The original
`ProducerSelfEvaluates` refusal remains. This is registry-scope administrative
authority; it makes no independent-evaluator or controller-independence claim.
No key, issuer, role, signing domain or ordinary registration protocol is added
or relaxed. The returned receipt retains `AuthorityPosture::DENY_ALL`.

The existing registry ancestry rule makes descendants of a revoked artifact
ineligible without rewriting their registrations. Payload files are untouched.
No dataset withdrawal, source-notice acknowledgement, erasure, selection,
activation, re-enablement, quarantine or bulk-operation capability is added.

## Durable transitions and mutual exclusion

Revoke checkpoints have their own magic and `.revoke-checkpoint` extension.
The original Register checkpoint format is preserved. Each phase retains the
complete same request, predecessor, canonical receipts and original lease
digest. That lease digest records provenance and cannot authorize recovery.
Readers require every phase in sequence and the same complete identity.

| Durable state                             | Read and recovery behavior                                                                                                                                                                      |
| ----------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Prepared                                  | The valid intent fences other publications; only its exact request may continue.                                                                                                                |
| RegistryDurable                           | The complete successor snapshot is durable; CURRENT advances only when the real signed head exists.                                                                                             |
| Head effect before HeadDurable checkpoint | The reader can verify the actual signed head and complete snapshot; exact recovery reconciles existing witness/head files.                                                                      |
| HeadDurable                               | The new CURRENT has been synchronized; recovery can record acknowledgement.                                                                                                                     |
| Acknowledged                              | Exact retry verifies current authorization and actual history, synchronizes the exact acknowledgement file and directory, and returns the original receipt. It never rewrites an older CURRENT. |

All old Host write stages reject a pending revoke through the common writer
guard. The old Service startup and publish entry also reject it, including the
acknowledged publication fast path. Conversely, a revoke cannot start or resume
over an unfinished Register operation. Only the same complete revoke request
may reconcile its own pending state.

CURRENT receipt lookup explicitly recognizes the new checkpoint type. It
verifies the genuine predecessor/head/witness, reloads the canonical predecessor
snapshot, derives exactly one Revoke, and compares the complete successor
receipt. The normal snapshot reader still verifies the actual successor bytes.
Cross-type receipt conflicts are refused even when both name the same head.
Historical registry lookup recognizes the same proof, so an ordinary Register
can legitimately follow a completed revoke.

## Actual native validation

The original workspace, lockfile, default Cargo profiles and features were
retained. Rust was `1.96.0 (ac68faa20 2026-05-25)`, with one compilation job and
no nextest retries. The real toolchain/sysroot had been moved to physical
storage before this run; its actual path is recorded in every command receipt.
No unchanged-sysroot-path claim is made.

```bash
just test --locked --offline -p codex-hepta-learning-artifacts --retries 0
just fix --locked --offline -p codex-hepta-learning-artifacts
just fmt
just fmt --check
```

The package ran **130 tests successfully**, including eight new methods and
122 retained methods. The one original ignored method remained ignored:
`owner_host::tests::owner_host_process_fault_worker`, whose original reason is
that the process-kill/reopen parent invokes it. That original parent test also
passed. This is not a zero-skip or all-feature-matrix claim.

The new controls exercise real signed registration publication before real
revocation; parent/child invalidation; unrelated eligibility and unchanged
payloads; subsequent ordinary registration; late and reopened exact retries;
six actual durable phase/effect interruptions followed by owner reopen; both
pending fences; current lease/trust/key/expiry refusal; and physical corruption
of real phase chains, snapshots, witnesses and head files. The actor negative
control signs the correct successor containing the false actor, isolating the
actor/signature binding. A cross-type negative control corrupts a genuine
ordinary checkpoint to reference a real revoke receipt and requires both
CURRENT lookup and historical lookup to reject it.

The added recovery matrix closes the real owner at explicit durable boundaries;
it is not a claimed mid-write process kill or physical fsync-failure injection.
The existing process-kill suite was retained and executed. Acknowledgement
resynchronization was identified during static review and is exercised by real
exact retries; no dedicated physical fsync-failure injection is claimed.

The first lint command passed and automatically collapsed two new nested
conditions. Its remaining boolean-expression warning was resolved by the pure
identity `(A && B) || (C && B) == B && (C || A)`; a second scoped lint passed
without a warning from this package. Original dependency warnings remain in the
logs. Repository format and format-check passed. Per `AGENTS.md`, tests were not
rerun after lint/format. Exact native inputs, both lint diffs, the boolean
identity and final formatting comparison are archived separately; the final
source is not described as differing by formatting alone.

## Limits and review slices

The existing snapshot limits are 4,096 records and 8 MiB of canonical encoded
input. They do not bound total RSS or the complete CURRENT-acquisition/replay
cost. New phase files retain the 16 KiB small-record limit and at most four
phases per operation, with at most 4,096 recorded revoke operations.

An authorization that expires after Prepared can leave the operation pending
and block the writer. Re-signing a different request is not an exact retry.
This patch deliberately provides no abort, renewal or checkpoint-clearing
protocol; expired, revoked, damaged or otherwise unlawful recovery refuses.
Complete valid existing files can be reconciled; arbitrary partial writes are
not silently repaired. Consumer rollback protection still requires an
independently retained current-head floor and its current-use checks.

The three new production modules are 196, 227 and 272 lines. Protocol, reader
proof and both publication fences must be present together. The review slices
contain 714 production lines, 409 fixture/positive-recovery lines, and 445
remaining refusal-control lines, with no original lines removed. Intermediate
slices contain their referenced files but are not independently qualified
executions. The combined final source is the qualified changeset.

`observations.tar.xz` preserves all five raw command logs and receipts, exact
source blobs for every recorded input/output, the named test manifest, test ELF
identity, lint/format comparisons and the precise review-slice file versions.
`MANIFEST.json` pins the archive, README and nine final Rust files.
