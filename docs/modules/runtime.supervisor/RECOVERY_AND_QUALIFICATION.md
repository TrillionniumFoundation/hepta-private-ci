# runtime.supervisor recovery and qualification runbook

Status: source recovery protocol and qualification plan. This document does not constitute a deployment receipt, independent acceptance, activation, promotion, or release evidence.

## 1. Automatic restart policy

The main process and the optional Matrix companion have separate restart-budget owners. The local default main configuration and the Matrix policy both allow three restart attempts in a 300-second window, with initial delays of 250 ms, 500 ms and 1 s. These matching defaults do not make their persistence or recovery protocols interchangeable.

### Main-process claims

The main owner uses the validated `SupervisorConfig` budget, window and base delay. Its checked exponential delay is distinct from the Matrix helper's 30-second cap.

- An explicit main-process restart consumes the same durable budget as an automatic restart. Starting a process or changing releases does not erase the persisted main attempt count.
- An unfinished claim is reused before considering window expiry. Only a completed window can be replenished by a later claim; repeated recovery must not create a new attempt for an existing pending operation.
- A new automatic claim is eligible after an unexpected exit from an unfenced `Running` runtime with no release transition or restart already pending. Startup and health-deadline failures do not independently create a new claim through this Running-exit path.
- A successful automatic claim records both `RestartQueued` and `AutomaticRestartQueued`. Budget exhaustion records `AutomaticRestartBudgetExhausted` and returns the typed `RestartBudgetExhausted` fault; these automatic-event variants are active current behavior.
- Explicit stop/kill does not schedule an automatic restart. Main-process recovery preserves consumed attempts and resumes an already durable pending claim. Merely finding a missing or rejected child does not authorize a fresh claim.

### Matrix companion

Matrix uses the fixed policy in `restart_policy.rs`, including its 30-second backoff cap. Readiness recovery does not clear the consumed attempt count. Exhaustion records `MatrixRestartBudgetExhausted` and leaves the companion degraded. Its release-bound companion projection may be reset independently; that reset must not overwrite the durable main budget.

### Durable restart record

The agent run root stores `supervisor-restart-budget.json` through the canonical schema-2 owner codec. Its `main` and `companion` fields are separate domains:

- The main record stores `window_started_unix_ms`, `attempts`, `pending` and `next_eligible_unix_ms`. Healthy completion clears pending state without resetting the consumed attempt count.
- The companion projection is bound to the exact agent and active release. Updates to either domain preserve the other domain; a companion release change is not a main-budget reset.
- The bounded record is digest-checked and published through the existing durable file/parent synchronization path. An unchanged-byte retry still performs the required synchronization.
- Recovery validates the main record and reconstructs the remaining delay from its persisted wall-clock deadline. A pending claim without a live runtime is queued using that same attempt. An adopted replacement is reconciled against the existing pending claim rather than authorizing another spawn.
- A main claim or recovery rejects a clock earlier than its recorded window origin. Companion window restoration conservatively treats rollback as exhaustion. Neither outcome supplies a new budget.
- Persistence errors are returned or disable the affected retry path. An error is not a successful durable receipt, and no claim here implies atomicity between journal publication and process effects.

The main pending deadline is durable data, but recovery derives a new monotonic deadline from wall time. It does not promise identical elapsed delay across clock changes. Controlled process-driver tests and source review do not prove target-host behavior under daemon SIGKILL, filesystem faults or OS process adoption; those execution claims still require their own receipts.

Historical source commits [`de9a048d87d2`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/de9a048d87d2252ae2230784c75a79549d9e1653) and [`f73a1e308dbd`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f73a1e308dbd00a410d5be6edc30db3a5769f194) introduced the durable main restart behavior tests and tightened crash-boundary ordering. The shared main/companion record and preservation rules were consolidated in [`ba97f175566c`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/ba97f175566cdb0d31b0b5fe034ca0e98d8ba969). These pins identify source provenance, not a new execution receipt.

The controlled-driver qualification observes the durable attempt count, pending state, process count and complete error outcome together with the exact typed notification count. At the default budget and delays it checks four total spawns, one `AutomaticRestartQueued` per admitted automatic attempt, and one `AutomaticRestartBudgetExhausted` at exhaustion. The exhaustion outcome includes an `AgentFault` and a `DriverFault` carrying the same `RestartBudgetExhausted` message. An event alone does not establish a durable claim or healthy recovery.

## 2. Signed production mutation effect boundary

`apply_production_grant()` has a strict semantic boundary:

1. validate external authority, release binding, lifecycle generation, control revision and transition preconditions;
2. build a `Prepared` signed intent;
3. publish the `Prepared` intent durably;
4. advance the in-memory control revision and queue the existing release transition state machine;
5. publish `Queued` and later `Committed` after the release transition commits.

The `Prepared` publication is the effect boundary. Before that boundary, validation failures are safe rejections. At or after that boundary, an error is reported as `SignedIntentRecoveryRequired`; it must not be reported as an ordinary safe rejection and clients must not blindly replay the grant.

The signed path runs inside `with_slot()`, which temporarily removes the agent slot from `Supervisor::slots`. Signed preflight and revision arithmetic therefore operate directly on the borrowed slot. They must not call helpers that re-query `self.slots` for the same agent.

## 3. Explicit signed-intent recovery ceremony

The supervisor deliberately does not infer success from `Running + target release`. An unresolved signed intent remains fail-closed because those observations do not independently prove that the exact grant caused the current state.

The current source has two distinct explicit recovery mechanisms: a local, exact-digest directive can conservatively abort an ambiguous grant; the daemon can also accept an independently signed `ProductionRecoveryDecision` through `ResolveProductionRecovery`. The latter requires an externally pinned verifier and the observed release and transaction bindings described in section 3.4. Neither mechanism permits an operator to mark a target successful merely because it is running.

Startup recovery also reconciles an already terminal durable release transaction before considering a local abort directive. When its grant, transition and source/target bindings and the required current/previous release state match the intent, it writes the corresponding terminal intent. This closes the existing transaction-to-intent crash cut; it does not create a new signed decision or infer an outcome from a healthy process.

### 3.1 Inspect

Run while supervisord is stopped or has failed closed:

```text
hepta-supervisor-intent-recovery inspect <agent-run-root>
```

Record at minimum:

- `agent_id`;
- `grant_sha256`;
- `source_release` / `target_release`;
- `expected_control_revision`;
- `expected_lifecycle_generation`;
- `authority_epoch`;
- `status`;
- `intent_sha256`.

Do not proceed if the run root or agent binding is uncertain.

### 3.2 Request conservative abort

Use the exact `intent_sha256` returned by the immediately preceding inspection:

```text
hepta-supervisor-intent-recovery abort <agent-run-root> <intent-sha256>
```

The tool publishes `supervisor-signed-intent-recovery.json`. The directive is digest-bound to the exact unresolved intent; if the intent changes, the stale directive does not apply.

### 3.3 Restart supervisord and reconcile

On recovery, supervisord:

- refuses to infer target success and keeps an unresolved signed intent quarantined;
- requires both the main and Matrix lease files to have been absent before process adoption or lease removal, and requires process recovery to have completed without an error, before considering the local abort directive;
- also requires no main or Matrix runtime, no release change in progress, and either no release transaction or a transaction matching the intent's agent, grant, source, target and transition in `RecoveryRequired` or `Aborted`;
- durably clears the pending main restart claim, marks a matching recovery-required transaction `Aborted` if present, and then publishes the intent as terminal `Aborted` before clearing the in-memory pending restart state.

Fencing or requesting termination is not proof of process exit. The clean startup cut is stricter than observing no process later in the same recovery pass. These durable writes are separate operations; a write failure requires fresh intent, transaction and restart-journal readback rather than an assumption that none of them changed.

If startup still reports `signed_intent_recovery_required`, verify that the fenced child actually exited and start supervisord again. Do not delete the intent or lease by hand merely to make startup pass.

`Aborted` means “this grant is terminal and must not be resumed or inferred successful.” It does **not** assert that the source release remained active. A subsequent desired release state must go through a fresh independently authorized transition.

### 3.4 Independently signed terminal recovery

The Unix daemon method `ResolveProductionRecovery { fence, decision }` is a separate path from the local abort tool. It is available only when production authority is enabled in the build and the daemon has an externally pinned `H7H89ProductionGrantVerifier`. The daemon checks the current control fence under the supervisor lock before calling `Supervisor::resolve_production_recovery`.

This path requires a `RecoveryRequired` signed intent and a `RecoveryRequired` release transaction bound to the same grant. The ambiguous main runtime must be fenced or absent. The durable current release must already be the release permitted by the requested outcome:

| Admitted transition | Signed recovery outcome | Required durable current release |
| --- | --- | --- |
| Upgrade | `Committed` | Intent target |
| Upgrade | `RolledBack` | Intent source |
| Rollback | `RolledBack` | Intent target |

A rollback cannot be resolved as a committed upgrade. Recovery does not select or install a release. The registered release binding must still match the transaction's recorded release, manifest, Agentd executable, optional Matrix executable and admission-frontier digests.

`H7H89ProductionGrantVerifier::verify_recovery` validates the decision shape and exact agent, grant, intent, transaction, observed release, manifest and executable bindings, the current lifecycle generation and daemon authority epoch, the pinned signer identity and epoch, and the validity window. It then verifies the canonical 64-byte Ed25519 signature against the decision's signing bytes. A matching digest or an unsigned local directive cannot replace that verification.

After verification, the supervisor records the decision digest in the terminal release transaction, publishes the terminal signed intent, and advances the control revision. Read the current production mutation and release-selection status after a response or transport failure; these writes and the response are not one atomic operation. Their stored outcome does not itself establish signer custody, target-host crash durability, independent operational acceptance or the qualification receipts required below.

## 4. Crash-consistency qualification matrix

The following are required target-host tests. Source/unit tests are not substitutes for receipts from this matrix.

| Fault point | Required invariant after restart/recovery |
| --- | --- |
| after `Prepared` intent publication | daemon fails closed; request outcome is not reported as a safe rejection |
| after control revision advance | unresolved intent fences replay; revision/state digest cannot imply a clean rejection |
| before child spawn | lifecycle/release state is reconcilable and no stale live lease is accepted |
| after spawn, before process-lease publication | orphan cannot be silently treated as the authorized current child |
| after lease publication | exact identity/generation adoption or rejection is deterministic |
| before/after release-state CAS | current/previous release pair never becomes an unverified mixed state |
| before/after restart-budget journal publication | automatic recovery never gains an attempt because the daemon crashed between counter mutation and durable publication |
| during drain deadline | stop escalation is bounded and lifecycle remains generation-fenced |
| during stop deadline | kill escalation is bounded; later PID reuse cannot satisfy the old lease identity |
| after kill request | restart does not occur for explicit stop/kill; automatic paths still obey budget |
| lease corruption/truncation | fail closed; no blind adoption or deletion of an unverifiable live process |
| restart-journal corruption/truncation | fail closed or disable automatic restart; do not reset silently to a fresh budget |
| intent corruption/truncation | fail closed; no signed transition resumes from guessed state |
| disk full / write failure | no successful receipt unless the required durable state is published |
| fsync failure | ambiguous signed mutation is recovery-required; automatic restart proceeds only with a durable counter witness |
| atomic rename/replace failure | prior valid journal remains authoritative or startup/retry fails closed |
| supervisord SIGKILL | process/lease/release/intent/restart-budget reconciliation satisfies the same invariants after daemon restart |
| repeated child flapping | no more than three automatic restarts per recovery window, including across supervisord SIGKILL/restart |
| wall-clock rollback | rollback never yields a fresh restart budget; main claim/recovery rejects a clock before its window origin, while companion restoration conservatively exhausts its window |

Each receipt must include commit SHA, binary digest, target host identity, OS/kernel/runtime versions, exact fault injection point, before/after durable files, lifecycle/release generations, process identity, restart-journal contents, elapsed timings and final operator-visible outcome.

## 5. 256-instance HOL/load qualification

The daemon currently serializes supervisor mutation/tick work through one async supervisor mutex. This is a correctness-preserving design but has a possible head-of-line latency cost because registry, filesystem and process-driver work occurs while the lock is held.

Qualification must exercise 256 managed instances and include at least:

- all healthy idle agents;
- simultaneous health polling;
- 10%, 50% and 100% crash/restart waves;
- one intentionally slow process driver operation;
- one intentionally slow filesystem/registry operation;
- concurrent status reads and lifecycle mutations while periodic tick is running;
- Matrix-enabled and Matrix-disabled fleets;
- drain/stop escalation at the same time as unrelated-agent control requests.

Record tick duration, mutex hold duration if instrumented, control RPC p50/p95/p99/max latency, starvation count, missed health/drain deadlines and per-agent recovery completion time. A slow or wedged agent must not silently cause unrelated agents to miss correctness deadlines.

If the evidence shows unacceptable HOL blocking, the next architecture change should split collection/effect/application phases or introduce per-agent serialization while retaining FleetRegistry generation/CAS fences. Do not partition locking before the measurement demonstrates the need and the new ordering rules are specified.

## 6. Release-selection authority boundary

The supervisor implements release transition, rollback and reconciliation. It is not a candidate generator or evaluator and must not self-authorize a production release selection.

Production completion still requires an independently composed caller/writer/authority path that produces the signed grant consumed by the supervisor. Until that composition has its own execution receipts and independent acceptance, describe this module as having a **native release transition engine**, not a completed production release-selection path.

## 7. Source verification identities

Repository-controlled verification for this change includes at least:

- `restart_policy` unit tests for exponential delay, fixed budget and window reset;
- `restart_journal` unit tests for durable round-trip and conservative clock rollback handling;
- `tests/restart_budget.rs` for exact durable attempts and pending state, automatic event counts, 250/500/1000 ms backoff, four total spawns and the complete exhaustion fault with a controlled process driver inside one daemon lifetime;
- `tests/restart_budget_recovery.rs` for the same budget and timing invariants across three daemon recoveries with an admitted release and adopted controlled children, plus the current durable exhausted-state assertions;
- `tests/signed_intent_recovery.rs` for fail-closed unresolved intent and exact-digest abort terminalization;
- the existing release-transition, Matrix companion, lease/adoption, daemon protocol and production-authority tests.

These are test identities, not target-host deployment receipts. CI must pass on the final source commit, and the target-host matrix in section 4 remains required.

## 8. Current claim boundary

This source change can close repository-controlled implementation gaps only after CI passes. It does not by itself close:

- deployed executable qualification;
- target-host crash/fault-injection receipts, including proof of restart-journal durability under real SIGKILL/filesystem faults;
- 256-instance latency/HOL qualification;
- independent operational acceptance;
- production caller/writer composition;
- activation, promotion or release.

## 9. Current repository adapters and lock observations

The explicit `production-authority` build adds
`hepta-supervisor-production-caller --socket ABSOLUTE_SOCKET --request ABSOLUTE_JSON`.
Its bounded request file contains the current control fence, an independently
issued grant, and the signed H7 artifact envelope. The adapter checks request
shape and forwards the original typed values through `SupervisordClient`.
The daemon still owns signature, signer, epoch, lifecycle, release-admission,
and final-use checks. A rejected or recovery-required response stays an error;
the adapter does not mint authority or reinterpret an ambiguous mutation.

A Unix build with `qualification` additionally accepts
`hepta-supervisord --fleet-root ABSOLUTE_ROOT --qualification-lock-metrics ABSOLUTE_JSON`.
It instruments the same single daemon mutex by tick, read, and mutation class.
Wait and hold histograms are advisory concurrent counters. They do not measure
full RPC latency, prove an atomic observation, or establish a deployed-host
latency bound. Snapshot publication uses the current durable atomic publisher,
runs outside the control mutex, and propagates write failures. The reporter
belongs to the daemon task set; cancelling its owner cannot leave that task
retaining the Fleet owner lock. An in-progress blocking publication owns only
the captured snapshot and output path. No snapshot
file is written unless the caller explicitly selects this qualification option.

The ordinary `qualification_256` fixture registers 256 agents, exercises their
read paths and rejected lifecycle requests, and checks that all three lock
classes were observed. It does not launch 256 child processes or satisfy the
target-host load matrix in section 5. The `production_caller` fixtures cover
JSON shape, exact typed forwarding, CLI request loading, and daemon outcome
propagation; their observing socket is not a production execution receipt.
The current authority-distribution and durability tests retain their own
separate scope.

The dated source-generating workflow, apply/fix scripts, and target-host
runner are retained only in [the immutable original Git commit](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f8b593fe6bd8102183840950dbccce48d461e2d7).
No copies are installed in the active workflow, source, or build graph. The old environment
marker fault/delay mechanism is not installed into the daemon. Existing
thread-local writer fault tests and the explicit crash-probe API remain the
current controlled mechanisms; full target-host qualification remains pending.


## 10. Bounded roster transport

The legacy small `Roster` request and response keep their schema-2 wire
representation. A roster that cannot fit the existing 65,536-byte response
frame returns `roster_requires_pagination`; the client then requests typed
`RosterPage` continuations. Each page rereads and validates the full current
fleet under the same daemon read lock. A domain-separated digest binds the
daemon epoch, requested limit and complete ordered selected statuses. Real
status changes reject the continuation without retry; cursors never retain
authorization or bypass a current filesystem check.

One public roster read shares the original two-second deadline across its
legacy request, all page requests, parsing and final identity verification.
The limits are 256 selected agents, sixteen page requests (seventeen total
requests), 1 MiB of cumulative received bytes, and 1 MiB of canonical snapshot
representation. The exact response envelope, request ID and trailing newline
must fit the existing 64 KiB frame. A complete item that cannot fit is reported
explicitly. Paged assembly returns no partial roster on timeout, drift, invalid ordering,
duplicate identity, incomplete assembly or budget exhaustion. This bounds the
transport/encoding representations; it does not claim a bound on process RSS.
The Robrix projection's existing allowlist is unchanged.

## 11. Empty-owner admission without recovery side effects

A freshly registered, never-started owner can avoid no-op recovery callees only
after a fresh complete record match, initial stopped/lifecycle/release
generations, absent current/previous releases, and fresh absence checks for
both process leases, the complete restart record, release transaction, signed
intent and recovery directive. No absence or authority observation is cached.
Lease/directive errors make the owner ineligible so the original recovery
fault classification runs; original fatal journal/transaction/intent failures
remain fatal. Every nonempty owner receives complete current fleet admission
before the original recovery sequence. A final complete fleet check occurs
before the daemon is exposed; it is not a rollback of earlier recovery work.

The ordinary `Restart` request retains its mutation lock, exact fence and
intent/authority guards. Only a freshly proven never-started owner with the
entire initial in-memory slot can receive the existing `NoPreviousCommand`
rejection through a read-only shortcut. Two complete fleet admissions bracket
the fresh absence checks, and the record and fence must still agree. Any
nonempty state, drift or read error returns to the original preflight; paths
that can write, adopt, terminate or start a process retain their original order.

The 256-owner fixture preserves its original four-second readiness bound,
two-second request timeout, groups of sixteen concurrent restart attempts,
sixty-four actual requests, and lock-counter assertions. It additionally
requires all sixty-four outcomes to be actual `daemon:no_previous_command`
replies; transport timeouts cannot count as accepted business rejections.

## 12. Fresh read-only recovery diagnostics

For an unresolved signed intent, recovery diagnostics additionally reread the
bounded durable process lease. A lease can add process ambiguity; it does not
prove the process is alive or authorize adoption, termination, or a terminal
transition. A lease-read error adds a generic durability blocker without
exposing file contents or suppressing other intent, frontier, epoch, or release
checks. A terminal record or unsigned-only transaction keeps its existing
classification. These observations do not write the lease, intent, transaction,
or recovery directive; normal repair still uses the current authority checks.
