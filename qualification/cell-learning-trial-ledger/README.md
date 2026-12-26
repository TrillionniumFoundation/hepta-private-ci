# Bounded learning-trial accounting in the original owner

This trusted-host research adapter extends the existing `PolicyCellOwner` and
uses its original SQLite connection, writer transaction and population. It adds
no independent model owner, scheduler, credentials or deployment authority.
All existing Cell step budgets, population rules, model qualification and policy
qualification remain in force. A successful trial produces evidence, not an
accepted model or an accepted policy.

## Three resource boundaries

The original admitted `SemanticComponent` supplies the exact `SemanticBudget`.
The initial trial envelope persists those cap values by logical Cell identity.
Every request presents the actual unchanged component budget and declares its
batch size, feature exposure, parameter updates, input bytes and local-array
estimate. These declarations are checked against that actual budget before
dispatch. `max_train_steps` is not replaced by a LEARN ToolCell's work units.
Upstream component identity omits `SemanticBudget`: initial installation takes
the caps from the actual component supplied by the trusted host. Historical
model hashes alone cannot reconstruct those caps. Subsequent requests reject
component-cap drift, and reopening cannot replace the recorded allowance.

Every immutable meter also carries an explicit `train_steps_by_cell` cost map.
Reservation recomputes `sum(maximum[m] * cost[m, cell])` and requires it not to
exceed declared training steps or the original cap. Settlement independently
recomputes the cost of the complete issued sequence. For example, a host call
performing 64 original SGD iterations has cost 64; reserving two such calls
requires 128 admitted steps. A pure eligibility-state primitive has explicit
zero parameter-training cost. The host admission authority must bind the
correct contribution to the actual fixed implementation. Splitting a learner's
internal loop or changing trial IDs cannot change that immutable cost map.

The separate immutable allowance is a vector of up to eight resource meters.
Each binds an artifact or host-operation identity, explicit dimensions and a
total invocation count. Width-5 and width-7 native calls use different meters
even when they execute the same machine artifact. Policy migration cannot
install a new allowance or erase old spending. Limits include 128 retained
trials, eight readbacks per trial and 65,536 instrumented calls in one trial.
Lower initial limits remain binding on every reopen.

Measured callback wall time and process CPU time are retained separately.
Neither call counts nor host-operation counts measure FLOPs, energy, provider
cost, full-process memory or child CPU. The semantic working-memory figure is
an admitted array estimate. This adapter checks trusted declarations and fixed
meter contributions; it does not sandbox arbitrary Python or infer hidden work.

## Reservation, execution and settlement

For each meter let `A` be its immutable total allowance, `H` the sum of pending
reservations, and `C` the sum of terminal issued counts. The invariant is
`0 <= H + C <= A`. Before dispatch, one `BEGIN IMMEDIATE` transaction verifies
the exact policy/cohort predecessor, profile, admission, active source models,
training cost and remaining vector capacity. It records the trial and reserves
the full declared maximum `R`. Any coordinate failure rolls the reservation back.

`TrialMeter.invoke` verifies the artifact, dimensions and remaining count before
calling the synchronous primitive. It records a continuous issued event followed
by either a successful return or a raised-exception event. The compact bounded
sequence uses fixed sorted meter order; byte position supplies the event ordinal.
Terminal receipts retain its base64 bytes and SHA256. Settlement replays every
pair and derives both issued and successfully-returned counts. Missing returns,
incorrect meter pairings and inconsistent counts cannot establish completion.

A known complete outcome with issued vector `I <= R` atomically changes `H` to
`H - R` and `C` to `C + I` with the receipt. Only `R - I` is proven unissued and
released. Calls that raise still count as issued. An oversized result becomes a
known failure when its complete invocation sequence is available. Terminal
failures retain their trial/work identities and consume history row capacity.

If the process exits before dispatch, during a call, after its return, or before
settlement commits, the full reservation stays held. Absent successful counters
do not establish unused work. The owner never automatically invokes a pending
trial again. Explicit trusted readback must establish this exact request's
complete terminal sequence before settlement. Unknown, incomplete or interrupted
readbacks leave the full maximum held. Readback starts are persisted before the
reader runs; each new explicit evidence read consumes its bounded attempt slot.

## Identity, replay and policy evolution

Requests bind the predecessor snapshot, work record, maximum vector, profile,
component/partition identities, learning declaration, derived training cost and
allowance digest. `TrialAdmission` binds the request to the fixed admission
authority and existing evaluator. Trial admission grants work only and never
approves model adoption or replaces the evaluator.

The semantic work key excludes cosmetic trial IDs, run IDs and policy epochs.
It includes input, implementation, configuration and output-contract digests
together with actual parent artifact identities. Reusing this canonical work
under another ID is refused, including after a known failure or policy migration.
Pending trials additionally block new trials involving the same logical Cell,
even if a different configuration or run changes the work key. This does not
decide semantic equivalence of arbitrary rewritten programs: claimed source
identities and instrumentation remain trusted host obligations.

Pending trials block policy migration. The subclass extends the frozen policy
owner's protected-row fingerprint to cover allowance, spending, trials and
history. A mistaken auxiliary callback that changes those rows rolls back the
whole policy transaction. Terminal receipts replay after policy migration with
no admission, native calls or spending. Historical source identities remain in
the append-only trial requests.

All writers must use this adapter once its ledger is installed. Direct SQL or an
earlier base class lies outside the trusted single-writer contract. Callbacks and
readback evidence are not independent credentials, adversarial isolation, native
attestation or OS resource limits. Unrelated model changes do not erase pending
costs; adoption still needs the model evaluator's exact predecessor check.

## API and finite qualification

Initialize `TrialCellOwner` with `trial_envelope`, `admitted_components` and the
ordinary policy-owner arguments. Later processes reopen the same database
without replacing the allowance. `run_trial` accepts a source snapshot, work
record, maximum vector, profile, original component bindings, learning
declaration and synchronous metered callback. `allowance` exposes spending;
`trial_receipt` reads a terminal result. `reconcile_trial` performs bounded
evidence readback and provides no candidate-execution API.

The finite suite reuses the original seven-role owner and actual MEM candidate
producer. It exercises native width-5/width-7 calls, full-vector rollback,
admission and real-cap refusal, declared/metered step contradictions, known
failures, row capacity, renamed work, policy migration, an incorrect state hook
and two-process reservation. Workers call `os._exit` at four boundaries:
before-dispatch, after-native-return, after-durable-proof and after-owner-commit.
Databases, receipts, invocation sequences, process logs and failures are retained.
These accounting/lifecycle tests establish no learning superiority, RSI,
production installation or external action capability.

Put the verified b983 scripts and this directory on `PYTHONPATH`.
`run_qualification.py --development --output <new-directory>` is explicitly
developmental. Formal qualification instead requires
`--source-commit <reviewed-exact-commit>`; package and direct adapter sources
must match that commit before and after the suite. The inherited source-pin
verifier separately checks the untouched original owner.
