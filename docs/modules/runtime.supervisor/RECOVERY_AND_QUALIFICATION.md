# runtime.supervisor recovery and qualification runbook

Status: source recovery protocol and qualification plan. This document does not constitute a deployment receipt, independent acceptance, activation, promotion, or release evidence.

## 1. Automatic restart policy

The native supervisor bounds restarts for the main agent process and the optional Matrix companion. The default main-agent configuration and the Matrix policy use:

- recovery window: 300 seconds;
- automatic restart attempt budget: 3;
- exponential delay: 250 ms, 500 ms, 1 s for attempts 1-3;
- a fourth restart request inside the active window is not executed. The main-agent path emits one `AutomaticRestartBudgetExhausted { attempts }` and returns `SupervisorError::RestartBudgetExhausted(agent_id)`, which `tick()` reports as an `AgentFault` and records as `DriverFault` with the same error message. Matrix records `MatrixRestartBudgetExhausted` and remains degraded;
- an automatic main-agent restart claim emits one `AutomaticRestartQueued { attempt }` and retains the legacy `RestartQueued` notification. The attempt count and pending intent are owned by the durable main budget; notifications do not create or reset that budget;
- explicit main-agent restart consumes the same durable budget. Starting a process or changing release does not erase consumed main-agent attempts. An unfinished claim is reused before considering window expiry; only a completed claim's expired window may be replenished by a later claim;
- explicit stop/kill never schedules an automatic restart;
- an unexpected main-process exit schedules a fresh automatic claim when the runtime is Running, is not fenced, and has no release transition or restart already pending. Startup and health-deadline failures do not independently enter this Running-exit path;
- daemon recovery restores an already published pending main claim. A missing runtime is queued against that same attempt; an adopted replacement satisfies the existing claim without another spawn;
- Matrix readiness recovery does not immediately zero the flap counter, preventing short healthy intervals from bypassing the fixed budget.

The main owner's validated `SupervisorConfig` controls its budget, window and
checked exponential delay. Matrix uses the separate fixed policy, including
its 30-second backoff cap. Matching local defaults do not make these owners
or recovery protocols interchangeable.

The durable main-agent budget and fault semantics originated with behavior tests in commit [`de9a048d87d2`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/de9a048d87d2252ae2230784c75a79549d9e1653). The crash-boundary ordering was tightened in [`f73a1e308dbd`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f73a1e308dbd00a410d5be6edc30db3a5769f194). Qualification observes the durable counter, pending state, process count and complete error outcome, together with the exact typed notification count. An event alone does not establish a durable claim or healthy recovery.

### Durable restart counter

The restart counter is persisted in the agent run root as `supervisor-restart-budget.json`. The canonical schema-2 record has separate `main` and `companion` fields, written through one owner codec. The record:

- stores the main-agent budget for that run root independently of the companion journal, which is bound to the exact `agent_id` and active `release_id`;
- preserves each restart domain when the other domain is updated;
- stores `main.attempts`, `main.pending` and the wall-clock `main.next_eligible_unix_ms` deadline. A successful claim is published before lifecycle/lease exit finalization, and healthy completion clears pending state without resetting the attempt count;
- is bounded in size and digest-protected;
- is written to a same-directory staging file, file-synchronized, and atomically published with a durable same-directory replacement;
- performs the required file and parent synchronization even on an unchanged-byte retry; visibility alone is not a durable acknowledgement;
- restores a pending main claim with its remaining delay. Replaying that claim consumes no additional attempt, and recovery of a healthy replacement preserves the completed attempt count for its next failure;
- does not let a companion release change overwrite the main budget;
- treats wall-clock rollback conservatively: a new main claim fails if the clock precedes its recorded window origin; companion recovery restores the affected window as exhausted;
- returns persistence errors or disables the affected retry path rather than proceeding without a durable counter witness. No error is a successful durable receipt or proof that process effects and journal publication were atomic.

The restart-attempt count and pending eligibility deadline therefore survive supervisord process restart. Recovery reconstructs a monotonic deadline from the persisted wall-clock deadline; it does not promise an identical elapsed delay if the wall clock changes. The shared record and preservation rules were consolidated in commit [`ba97f175566c`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/ba97f175566cdb0d31b0b5fe034ca0e98d8ba969). Target-host SIGKILL/fault-injection evidence is still required before claiming this behavior is deployment-qualified.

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

The supervisor deliberately does not infer success from `Running + target release`. An unresolved signed intent remains fail-closed because those observations do not independently prove that the exact grant caused the current state. On recovery, a matching terminal release transaction can reconcile its signed intent only when the transition, grant, source/target releases and durable release state agree.

Otherwise the Agent remains in `RecoveryRequired`. Supervisord stays reachable for status and the signed recovery ceremony, while readiness and ordinary mutation of that Agent remain blocked. An adopted ambiguous process is fenced and termination is requested; the absence of a process alone does not clear the signed intent. The existing control-fenced emergency `Kill` request remains available; requesting termination does not establish process exit.

### 3.1 Inspect

Read the current Agent status and production mutation state through supervisord. The inspection utility can also read the durable intent:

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

For a recovery decision, also retain the exact release transaction digest, registered immutable manifest and program digests, Fleet admission frontier, current lifecycle generation, control fence and daemon authority epoch. Refresh these values before final use. Do not proceed if the run root or Agent binding is uncertain.

### 3.2 Obtain an independently signed recovery decision

Production recovery uses a `ProductionRecoveryDecision` from the independently controlled signer accepted by the daemon's externally pinned verifier. The decision binds the Agent, grant, intent, observed release bytes, lifecycle generation, current daemon authority epoch and validity window. The existing external `hepta-authority-signer` requires an explicit `--sign`, an external key source and the complete typed request; the recovery CLI has no signing-key input and does not issue decisions.

There are two distinct signed contracts:

- The schema-1 terminal-recovery decision binds an existing `RecoveryRequired` release transaction. `Committed` or `RolledBack` records the outcome already established by the exact durable release state and immutable admitted release binding.
- Schema 2 in `hepta:production:recovery:abandon-unknown:v2` uses `AbandonUnknown`, the explicit absent-transaction digest and a source observation. It requires no release transaction, no main or Matrix runtime or lease, and completed/startable independent process journals. The lifecycle must be `Failed` or `Stopped`. The current source release, release-state generation and complete Fleet admission frontier must match the signed observation. It records the unknown effects and terminalizes the grant without certifying successful execution or rollback.

`hepta-supervisor-intent-recovery abort <agent-run-root> <intent-sha256>` is a legacy command and rejects an unresolved intent even when its digest matches. It does not publish a directive or change the intent. A digest-bound `supervisor-signed-intent-recovery.json` file left by older software or published through the legacy library API is not a production recovery authorization and does not clear `RecoveryRequired`, including after daemon restart. The digest identifies intent bytes; it does not supply the independent signer or current release/control bindings.

### 3.3 Submit through the existing recovery boundary

Submit the decision with the current `SupervisordControlFence` through `SupervisordClient::resolve_production_recovery`, which invokes `ResolveProductionRecovery`. The explicit CLI adapter is:

```text
hepta-supervisor-intent-recovery resolve-signed --socket ABSOLUTE_SOCKET --request ABSOLUTE_JSON
```

The request is a bounded regular non-symlink JSON file with exactly two required
members, `fence` and `decision`, containing those complete existing typed
objects. Copy the independent signer's decision without modifying its fields;
obtain the fence from the current daemon snapshot. Both paths must be absolute.
The adapter preserves the existing RPC timeouts and sends the values once. It
prints the returned `ProductionMutationState` only on success. It does not
refresh a stale fence, retry a request, publish a local directive, select a
release or sign an alternative decision. This daemon path still requires a
build with production authority enabled and an externally pinned production
grant verifier; forwarding a request does not enable that authority.

For schema-1 terminal recovery, supervisord:

- validates the current control fence and requires the matching intent and release transaction to be recovery-required;
- requires any ambiguous runtime to be fenced or absent;
- re-resolves the expected release through Fleet and checks immutable program/manifest bytes and the complete admission frontier against the durable transaction;
- verifies the independent signature, signer identity and epoch, decision validity window, exact transaction/intent/grant bindings, lifecycle generation and current daemon authority epoch;
- persists the terminal release transaction with the recovery decision digest and the matching signed-intent outcome.

| Admitted transition | Signed recovery outcome | Required durable current release |
| --- | --- | --- |
| Upgrade | `Committed` | Intent target |
| Upgrade | `RolledBack` | Intent source |
| Rollback | `RolledBack` | Intent target |

A rollback cannot be resolved as a committed upgrade. Recovery does not install
or select a release. The registered manifest, Agentd executable, optional
Matrix executable and admission-frontier digests must still match the recorded
transaction. The existing verifier also checks decision shape, exact bindings,
signer identity/epoch, current lifecycle and authority epochs, validity window
and the canonical signature. Matching a digest is not a substitute.

For schema-2 `AbandonUnknown`, the same control-fenced owner and externally
pinned verifier check the absent-transaction/source contract above. Immediately
before publication the owner repeats the current lifecycle/release, admission,
intent, lease and independent-journal checks. A single intent publication
records the signed unknown-effect disposition; existing unknown history is
retained, with the existing bound of 32 dispositions. It does not create a
transaction, promote a release or clear the durable restart budget, including
an already pending claim. Normal future lifecycle admission remains required.

These contracts are an explicit change from the historical exact-digest abort:
that older path could abort a matching unresolved transaction and clear a
pending main restart before terminalizing the intent. The current schema-2
path requires transaction absence and retains the budget. It is not an
equivalent transaction-abort or budget-clear operation. No signed counterpart
for that old transaction-abort behavior is asserted here.

A stale control fence is refused before entering recovery. Once the owner is
entered, an error is returned as `operation_indeterminate`, even when a specific
fixture can independently show that nothing was written. Transaction/intent
publication and the response are not one atomic operation. After any response
or transport failure, refresh the production mutation and release-selection
status and durable evidence before deciding what to do next. Do not reinterpret
an error as safe rejection or automatically replay the ambiguous grant.

If any binding or authority prerequisite is unavailable, the Agent remains quarantined. Do not delete intent, transaction or lease files to bypass the recovery fence, and do not blindly replay the ambiguous grant. A later release change requires a fresh independently authorized transition.

## 4. Crash-consistency qualification matrix

The following are required target-host tests. Source/unit tests are not substitutes for receipts from this matrix.

| Fault point | Required invariant after restart/recovery |
| --- | --- |
| after `Prepared` intent publication | Agent remains quarantined with supervisord reachable for status/recovery; request outcome is not reported as a safe rejection |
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
- `tests/restart_budget.rs` for supervisor crash/restart scheduling with a controlled process driver inside one daemon lifetime: exact durable attempts and pending state, 250/500/1000 ms backoff, four total spawns and the complete budget-exhaustion fault;
- `tests/restart_budget_recovery.rs` for the same budget and timing invariants across three daemon recoveries around an admitted release and adopted live children;
- `tests/signed_intent_recovery.rs` for reachable recovery status, inactive Agent quarantine, current CLI rejection without durable writes, and rejection of a legacy unsigned digest-only directive as production recovery authority;
- the explicit `production-authority` integration target `unknown_recovery_signer`, including `recovery_cli`, for the real external signer, CLI, Unix daemon and current owner. Its success case checks retained unknown history, absent transaction, unchanged source and pending budget, and cold readback. Wrong-signature, expired-decision and stale-fence cases observe exact refusal classes and unchanged durable bytes before the same valid owner accepts an independent current decision. These new cases require native execution; source review is not a passing receipt;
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
