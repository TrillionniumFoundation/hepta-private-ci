# Direct paired utility, local successor — source revision V3

Status: implementation and finite source-bound control package. A checked build
or a control result is not a production useful-work certificate. Read the
actual frozen inventory, command receipts, and control result before inferring
that any command has run.

This path addresses an external-agent observation boundary. A visible external
trace often lacks the complete action set and the actual behavior propensity.
It therefore cannot be inserted as a certified ProductionDecisionV2, or be
turned into an IPS/DR example by supplying invented probabilities. The new
DirectPair types describe two actual executions on frozen common inputs and an
independent-role observation of those executions. Existing OPE, CrossFold,
ProductQualification, and LedgerWriter decision interfaces remain separate.

## Composition and actual owners

The reusable Rust kernel is in codex-rs/hepta-intelligence-eval:

- direct_pair_types.rs contains the closed typed plan, original outcomes,
  measured whole-batch costs, and non-authorizing readback.
- direct_pair_codec.rs freezes actual borrowed parent/candidate artifact bytes,
  bounded task and source manifests, and original signed payloads.
- direct_pair_verify.rs calls the existing activated signed-evidence verifier
  and actor/controller separation checks; it performs no signing-algorithm work.
- direct_pair_memory_host.rs is enabled by direct-pair-memory-host. It consumes
  opaque SharedExperienceUseV1 receipts from actual CognitiveStore reads. It
  calls revalidate_shared_experience, requires the existing Replay purpose and
  exact original consumer/workspace/parameter/artifact-consumer bindings, and
  rereads actual source owners after comparison.

The host's Arc<RwLock<ActivatedLearningTrustV1>> must be the caller's actual
authoritative trust owner. A newly constructed consumer ID or a JSON current
flag does not authenticate an external caller. The source and trust reads are
separate point reads. They are not an atomic cross-owner snapshot, a lease, or
a promise that later revocation cannot happen.

The Python composition is tools/cell_learning/direct_pair_prefix.py with the
closed records, pinned host, actual command collector, and replay module beside
it. It uses the actual existing RiskLedger and original PrefixLedger file. The
new local owner is not a replacement alpha allocator and does not convert
rational alpha into Rust ppm.

The first concrete executable bridge is explicitly named
examples/test_direct_pair_bridge_v1.rs. Its fixed test-domain root/roles and
arithmetic oracle are fixtures. It exercises real Memory SQL source ingestion,
grant, read, revocation, signed admission, OS processes, and exact statistical
replay. It is not a deployed independent Observer service. The configured
Python host accepts only source-bound-test-domain-v1; a production profile
requires a separately reviewed host/Observer authentication integration.

The bridge and owned wait4/process-group collector are explicitly Unix-only.
The reusable Rust direct-pair kernel and Memory source API retain their existing
platform-independent types. A non-Unix bridge invocation refuses instead of
reporting unexecuted controls as successful.

## One namespace and no reset

DirectPairPrefix.transfer_empty performs an atomic, empty-only transfer of the
same original PrefixLedger database. The transfer checks the real old reader
and original schema under BEGIN IMMEDIATE. Existing trials, attempts, claims,
or an already allocated risk ledger refuse transfer.

The successor keeps prefix_trials_v1, prefix_attempts_v1, prefix_claims_v1 and
prefix_owner_v1, and adds direct_execution_v1 and direct_owner_v1. Source, call,
outcome and cost claims remain in the original prefix_claims_v1 namespace.
The original owner's exact schema check rejects new writes after transfer,
including from an old handle opened before transfer. There is no supported
nonempty migration, new empty database fallback, or history-reset option.

The successor binding includes the actual device/inode of this file. Opening a
copied database as the original owner refuses. This is a trusted local
authoritative-file contract; it does not establish consensus across separately
created databases, hosts, restored backups, or hostile filesystem owners.

The exact RiskLedger reservation is frozen in the registration and native plan.
The risk ledger and prefix are two different databases, not one atomic
transaction. A committed reservation whose prefix registration was lost remains
reserved. Retrying the same trial recovers the same allocation. It does not
authorize a different stream, new holdout reveal, new alpha, or a restarted
e-process.

Each prepared request permanently preclaims the actual original source tokens,
controller call, both batch calls, and every task call. Sealing atomically adds
the original observation and whole-owner cost receipt tokens. Any conflict
rolls back the entire seal, including newly proposed outcome tokens; existing
prepare claims are retained. Terminal states never return these identities
or their risk allocation to a free pool.

## Execution and original result recovery

The local progression is READY -> PREPARED -> EXECUTION_CLAIMED ->
ORIGINAL_STORED -> SEALED -> READY/COMPLETE. A terminal failure or stop remains
explicit. A pending tail cannot be hidden by stopping or by returning an older
successful diagnostic. CLOSED_STOPPED with every attempt committed has no
unresolved_attempt_id, while its current_complete flag remains false. A
pending/FAILED tail still retains the actual unresolved attempt identity.

Only the process that commits a fresh execution claim can call the real host's
fresh execution method. The host checks the actual pending claim before either
arm and before the Observer. Other contenders cannot call an arm merely because
they possess the same request bytes.

Each arm receives the exact same original task bytes and frozen environment,
with its own actual artifact and call identity. The host-owned commands and
source reader are pinned outside model/task input. An arm does not receive the
fixture oracle or signing key in its input. This is a source-bound fixture
composition, not an OS sandbox or a claim that arbitrary same-user programs
cannot read the fixture configuration.

An existing committed claim never launches another arm or Observer. If no
complete original envelope is recoverable, it remains pending or failed.
Partial arm receipts and the unresolved claim are retained. A complete original
is stored before verification. Invalid original bytes are not replaced by a
new execution.

A complete original file whose write/sync acknowledgement was lost poisons the
live handle. Cold recovery may read, validate, and resync the same original
bytes/file before continuing; absence or uncertainty remains pending or
indeterminate. It never treats the old claim as a fresh execution permit.

The first actual verifier call and first report save share the original SQLite
writer transaction. This calls only the bounded Rust comparator/source readers,
not an arm, model or Observer action. A concurrent recovery reads the retained
report. It does not replace the report with different current-read timestamps
or process receipt bytes. The existing lock wait is bounded; contention or an
unknown outcome cannot recreate a claim.

The sequential comparison/receipt is constructed before final real source and
trust point reads. The current prefix is then checked again before accepting
the receipt. A final readback checks the same original prefix and actual owners.
No later revocation is represented as having been impossible.

## Outcomes are not process statuses

The concrete fixture rubric requires the correct task output and a successful
whole-batch return within the frozen deadline. A partial task output followed
by a failed batch does not satisfy that declared rubric. The reusable kernel
still requires the Observer to attest the applicable task acceptance rule.
For this bridge, Completed requires the original successful batch exit, an
actual output for that task, and a measured owned-wall interval strictly below
the frozen budget. Correctness still comes from the separate Observer-role
evidence. Parent and candidate outputs are distinct original bytes.

The original wait4 V2 receipt defines timed_out as an observed deadline breach:
wall_ns >= the frozen budget, including equality. It is computed from the
final measured interval even if wait4 first observes a naturally exited child.
The independent kill_requested field records whether the collector issued a
kill request; TimedOut does not assert that such a request occurred or caused
termination. Original status, exit code, output and costs are retained.
The Python collector reader and Rust receipt/arm verifier reject inconsistent
wall/budget/timeout fields. A late natural exit cannot become Completed or a
positive task outcome.

Known Failed or TimedOut executions may score zero only under the predeclared
ObservedDeadlineFailureIsZero rule and an observation that confirms the actual
task-by-deadline failure. Under NoNumericFailure they remain nonnumeric.
Cancelled, NotStarted, Indeterminate, missing quality, missing rows, and
unobserved outcomes do not become guessed zeros. All planned tasks and
physical-state counts remain present; omitted or extra tasks cannot improve the
denominator.

Only complete scoped quality and required scoped cost observations form a
PairedUnit. The source components contribute equal-component quality means as
frozen by this profile. One full batch is one statistical unit, irrespective of
how many tasks/components the batch contains. Whole-batch cost is never divided
into invented independent per-component costs.

## What was measured, and when

The named pre-comparison boundary ends after both actual arm processes and the
actual Observer process have returned and their original wait4 receipts exist.

For each arm the profile records its complete batch command's wait4 reported
user/system CPU and monotonic wall interval. CPU is the exact ceiling in
nanoseconds derived from the original reported floating-point ratios; this is
not a theorem that OS-reported counters upper-bound all physical CPU. The wall
interval runs from before Popen until returned wait4 and includes polling delay.
The receipt preserves raw status, PID, actual wait4 PID, ratios, output/input
bytes, command, and measurement scope. The end timestamp is the collector's
existing post-wait4 handling boundary; it includes polling/return handling,
rather than reconstructing the operating system's unobserved exact exit time.
A conservative late observation can therefore miss the deadline even if the
child happened to exit earlier.

A wait4 marker shorter than its complete 64-byte digest remains pending within
the same existing confirmation bound. A complete wrong or oversized marker
refuses. The child-start JSON is a bounded newline-terminated publication:
the fixture waits for the terminator, removes exactly that single framing
newline, then passes the unchanged body to the strict canonical JSON reader.
Additional whitespace/newlines are not stripped and remain refusals. All
original fields are then validated. Neither publication check extends a
deadline or launches replacement work.

The collector remains the unreaped owned process-group leader until the
controller requests group termination. The controller never releases that PID
before its cleanup request. The collector's later cleanup wait4 is retained
separately and is not added again to the arm's CPU. The measured child scope is
the actual wait4 process and its waited descendants, not an assertion that all
uncooperative process groups or remote services have been measured.

Two source-read processes plus the Observer process are retained as common
cost. These costs are not split between tasks or counted twice. The statistical
unit uses the frozen parent/candidate marginal axes; a common cost is not
silently described as a zero lifecycle expense.

Comparison, initial/final source checks outside that cut, actual prefix
persistence, and later replay are not retroactively included in the earlier
measurement. Native verifier/current-read commands each have their own actual
owned-process receipt. Every completion/recovery call also creates its own
completion-cost request and measured current-Python-process CPU/wall record.
A crashed call with only a request has unknown unfinished cost, not zero.
The first completed postlude is retained immutably in the prefix; later calls
retain distinct archive records and do not overwrite it.

Each Python postlude ends before its own state-read/archive/prefix-record
persistence. Those exclusions, other-process CPU, earlier lifecycle work, and
later replays are explicit. There is no circular claim that persistence was
already measured before it happened. Loading, training, transfer, retention,
observer deployment, failed recovery, and future service work still need a
separate full-lifecycle cost owner.

Accordingly all of these flags stay false: end_to_end_cost_complete,
full_lifecycle_net_utility_established, production_reward_authorized,
production_adoption_authorized, source_independence_established,
prospective_registration_verified, and cross_partition_consensus_established.
The kernel's AuthorityPosture is DENY_ALL.

## Joint finite bounds

The raw original cap is 32 MiB, each request/report is 1 MiB, the exact derived
receipt is 2 MiB, and the postlude cap is 64 KiB. The per-attempt reservation is:

32 MiB + 3 * 1 MiB + 2 * 1 MiB + 2 MiB + 64 KiB + 4096 bytes
+ 1024 * 256 bytes = 41,226,240 bytes.

This reserves original/request/intent/claim/report/seal/receipt/failure/claims
rather than betting on the result being small. The 512 MiB logical budget and
4096-attempt counter are joint limits: at most 13 worst-case reservations fit
before owner/registration overhead, and a tighter plan can stop earlier.
Reaching either limit retains existing pending/sealed fences and original risk.
The physical SQLite file is also capped at 1 GiB.

The Memory-backed source profile limits a batch to 255 source uses so that the
unchanged 256-token native prefix interface has room for the original outcome
token. The general Rust kernel's larger task/cost maxima do not override this
narrower host profile.

## Reproduction and remaining gates

VALIDATION_PROTOCOL_V2.md and SOURCE_REVIEW_ADDENDUM_V3.md together freeze the
same sixteen controls, expected real command counts, build commands, exact
source-binding readbacks, and failure retention.
run_controls_v1.py accepts only an exact frozen inventory and an actual
successful same-overlay native build receipt. It does not discover extra tests,
retry failures, invoke a training model, or call existing OPE fixtures.

The original V1/V2 validation protocols, proposal, controls and implementation
addendum are retained unchanged. The complete V1 and V2 source snapshots and
review patches remain in their separate source-freeze archives. V2 changed
publication readiness, terminal readback and observed-deadline consistency.
The V3 addendum records the pre-execution canonical JSON framing correction.
All pure receipt-boundary checks and actual arm/Observer counts remain fixed.
Historical proposal bytes, frozen source originals and previous experiments
are never rewritten.

A deployed authenticated Observer, production source/trust handoff, external
task safety and prospective sampling, lifetime cost ownership, final release
owner, and cross-host agreement remain separate unclosed gates. Passing these
local controls only establishes the stated local execution/recovery wiring.

## Actual V3 outcome and the cleanup successor

The one registered V3 campaign completed with fifteen passing cases and one
D08 ERROR, no skipped cases. Its exact source and all 3921 original
source/build/control files are preserved outside the worktree under
direct-pair-evidence/v3-original-seal. The actual 33-context / Parent 25 /
Candidate 23 / Observer 23 / owner-child 8 inventory was reached. The separate
Rust gate ran 187 passing tests and reported two skips; its JUnit retained
the 187 executed cases.

D08 failed while reading a missing collector-cleanup.json. Its command had
recorded PermissionError errno 1 without identifying which syscall raised
it. Neither confirmed cleanup nor a specific original syscall is inferred.

The proposed successor records cleanup signal, wait4 and publication stages
separately, retains the original failure, and quarantines an unconfirmed
actual process handle instead of using a saved PID for later signalling.
Group-signal uncertainty is not replaced by a successful direct-child reap.
Cleanup frame publication acknowledgement is a distinct post-write
observation; a complete frame with a failed acknowledgement remains uncertain.

[CLEANUP_REPAIR_PROTOCOL_V4.md](CLEANUP_REPAIR_PROTOCOL_V4.md) freezes six
explicitly synthetic syscall fault cases, one actual normal cleanup helper,
and only the previously failing actual D08 scenario. It does not rerun or
relabel the other fifteen V3 cases, the original Rust gate, or old model
experiments. This successor has not executed at source freeze; eventual
results must come from its retained actual commands.

Synthetic process values and costs are never passed to an Observer or
statistical prefix. All authority and full-lifecycle utility flags remain
false. No style command has run yet; earlier pre-commit test identities stay
tested_source_commit=null.

## V5 completion-scope correction before cleanup execution

V4 was reviewed but never executed. [CLEANUP_SCOPE_ADDENDUM_V5.md](CLEANUP_SCOPE_ADDENDUM_V5.md)
narrows its cleanup statement: signal acknowledgement and collector reap
cannot supply a missing original command-child wait4/cost record. The new
frame records those observations separately. In D08, actual collector
recovery must still leave cleanup_confirmed=false and unknown_group_tail=true.
Only C07's actual complete original child record supports completion in the
explicit collector-and-direct-command-child scope.

The same eight cases and all deadlines/counts are retained. The original
V3 failure and unexecuted V4 freeze remain unchanged; the V5 inventory and
actual new command receipts identify any successor execution.

## V5 actual result and the one-case V6 assertion successor

The V5 cleanup run completed with C01-C07 PASS and D08 FAIL. D08's final
total-count assertion counted a legitimate recovery completion-cost entry
as though it were a new execution. The actual extra entry contains only
its own retained request and measured postlude; no new arm or Observer
ran. Its original incomplete child result and unknown tail remain explicit.

[RECOVERY_COST_PROTOCOL_V6.md](RECOVERY_COST_PROTOCOL_V6.md) freezes only a
D08 assertion successor. It requires complete old-command byte equality,
unchanged claimed originals, exactly one separately measured recovery-cost
entry, and no new owned process. It does not rerun C01-C07 or relabel either
the V3 ERROR or V5 FAIL. V6 is unexecuted at this source freeze.
