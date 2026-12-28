# Learning evaluation admission after consolidation

The restored Lane E source includes strict learned-operator fitting, immutable
dataset/admission receipts, and replayable final-holdout/lifecycle journals. The
journals implement semantic replay and expected-head checks; the host still owns
exclusive writing, fsync, crash recovery and a trusted persisted head. Their
existence is not evidence of a running long-term learner.

The normative production surface is [`PRODUCTION_CONTRACT.md`](PRODUCTION_CONTRACT.md). When this note and compatibility examples are read together, that contract controls which API may be exposed to external callers and which holdout owner is required for multi-writer deployments.

## Authenticated evidence boundary

`AuthenticatedPrincipalV1::validate` and the V1/V2 dataset receipt APIs validate
supplied structure and digests. They do not authenticate an
external caller or prove that an estimate was produced by an independent actor.
The unsigned legacy evaluation entrypoints in this crate are available only
through the explicit `trusted-inprocess-eval` compatibility feature. Default
builds also expose `decide_with_signed_evidence_v2`, which verifies actual
signatures and role separation but accepts caller-supplied metric evidence.

Qualification-scoped product evaluation enters through
`ProductEvaluationRunnerV1::qualify_and_persist`. The runner derives the exact
bundle from sealed estimator receipts, invokes signed V2 verification and
requires durable qualification publication. A `SystemLongitudinal` product
request uses the same runner with the crate-internal V3 verifier and observed
time evidence. The public signed V2 verifier is a weaker attested-decision
surface: it does not require the runner's sealed estimator, authoritative
holdout owner or publication receipt. Signed window names alone are insufficient;
V1/V2 reject the stronger longitudinal claim with `MissingLongitudinalTiming`.
The host constructs `LearningEvidenceVerifierV1`
from its authority store and distributes the resulting trust digest to signers.
Never construct that verifier from the same remote request being evaluated.

Requiring a sealed product receipt at the configured Agentd `ObjectiveStart`
boundary covers that consumer only. Explicit Action compatibility and the
governed-plasticity consumer still use signed V2 admission. The separate Product
V2 input binds model qualification and actual action use without equating their
candidate identities. These contracts do not establish all-entry sealed
admission, provision a production invocation provider or trust distribution,
restore persisted receipt seals, or grant FinalUse authority.

1. Register scoped Ed25519 public keys, role assignments, controlling authorities,
   credential lifetimes, objective and authority epoch in host-owned trust state.
2. Persist the frozen evaluation plan before accessing its holdout. The generator
   signs the frozen plan digest. Claimed signature timestamps do not prove the
   order of observations; the host's durable registration establishes that order.
3. The independent evaluator signs the exact `evaluation_signing_payload_v1/v2`
   bytes. These bind the entire supplied bundle and V2 metric-role contract.
4. Admission verifies the actual payload digest and signature, issuer assignment,
   role, scope, objective, epoch, lifetime and revocation, and rejects shared
   principal/key/credential/controller identities. A private verified type is
   produced only by this verifier. Rotate/revoke by replacing trusted state and
   reverify outstanding evidence; cached objects do not consult live revocations.
5. Run the existing frozen-plan, holdout, lineage, interval and claim checks.
   Preserve both the decision and its authentication/trust digests for audit.
   All resulting decisions retain `DENY_ALL` authority.

A signature proves an authorized key attested the bytes. It does not establish
unbiased measurement, honest controller registration, actual organizational
independence, valid confidence coverage or future learning gains. Data collection,
estimation and selection/promotion authorization remain separate host duties.
Exact signed-request replay is read-only evaluation; one-use holdouts remain the
registry/journal's responsibility. This does not replace AuthBus execution replay
protection or authorize effects.

Agentd Action compatibility and plasticity still consume the public signed
V2 surface; current-owner/run binding does not supply missing product provenance.
The evaluated-shadow and cross-owner-terminal consumers already require sealed
product qualification and additional actual-artifact bindings. Their guarantees
must be retained when ordinary action/proposal consumers are migrated; see
the production contract's consumer guarantees. This distinction grants no new
authority and does not equate an action ID with a qualified policy artifact.

## Preregistered metric roles

`freeze_cross_fold_plan_v2` assigns every metric exactly one role and requires at
least one primary objective. Directions, absolute bounds, roles and nonnegative
margins enter the sealed plan/metric digests before holdout consumption:

- `PrimarySuperiority`: conservative direction-adjusted improvement must strictly
  exceed the registered minimum improvement.
- `NonInferiority`: improvement may equal minus the maximum permitted regression.
- `AbsoluteConstraint`: the registered bound alone gates this metric. For a
  maximize metric it is a lower bound; for minimize it is an upper bound.

Existing absolute bounds apply to all roles. The V2 evaluator verifies the same
plan and metric contract; changing roles/margins or reinterpreting V2 with the
legacy all-superiority evaluator fails. Zero-event safety can remain at zero
while a primary utility improves. Simultaneous coverage and estimator validity
remain obligations of the supplied confidence evidence.

## Temporal claim limits

Current temporal fitting and per-fold lineage require distinct training and
holdout principals. This estimates generalization to previously unseen subjects;
it does not test whether the same subject improves through its own history.
The existing `SystemLongitudinal` requirements (multiple snapshots and future
windows, retention and unlearning receipts) are structural gates, not observed
long-term gains. No new learning level or benchmark gain is claimed here.

An individual-longitudinal protocol needs a separately registered estimand:
fixed subjects/cohort and baseline history; forward-only time splits permitting
shared subjects while excluding future decision/outcome/episode leakage;
policy/objective snapshots; dependency-aware subject or episode clusters (or
justified temporal blocks for one subject); independently measured future outcomes;
retention and unlearning after updates; and holdouts inaccessible to the learner.
Do not weaken the current cross-subject isolation to imitate this experiment.

## Capacity failure atomicity

`FinalHoldoutJournalV1::with_record_limit` exposes a host admission budget bounded
by the existing one-million-record ceiling. Capacity and sequence checks precede
registry mutation. Full journals still permit exact retries; a failed new request
changes neither journal nor registry digest. Snapshots keep their existing wire
shape. Hosts retaining a lower limit reopen through
`from_snapshot_with_record_limit`; the legacy constructor uses the original cap.


## Durable final-holdout owner adapter

`DurableFinalHoldoutJournalV1` wraps the existing semantic journal, not another
holdout authority. Its actual caller supplies an authorized regular `File`, a
nonzero scope binding and an independently retained `HoldoutAnchorV1`. `create`
is explicit initialization; `recover` never recreates or trims a damaged file.
The adapter takes an exclusive file lock, replays bounded frames and checks the
acknowledged chain prefix. `consume` checks the expected anchor, validates the
next semantic state, writes and synchronizes bytes, then publishes memory state.
An uncertain write poisons the handle. Exact retries do not append duplicates.

Host-owned format `HEPTHO01` is distinct from cross-owner protocols: an eight-byte
magic, 32-byte binding and 32-byte header checksum precede length-prefixed sealed
plan payloads and their checksums. Integers are big-endian, IDs are bounded ASCII,
frames are at most 2,048 bytes, files at most 16 MiB and journals at most 8,192
records. Unknown/truncated/corrupt bytes reject. No implicit migration is allowed.

Before releasing confirmatory labels or acknowledging consumption externally,
the host must durably retain the returned anchor independently of this journal.
A backup cannot manufacture its own expected anchor. The host still owns current
trust/revocation distribution, directory durability, retention and the production
scheduler. Locks exclude cooperating writers, not hostile filesystem mutation.
Tests in `src/durable_holdout_tests.rs` cover a different loading process,
idempotent retries, acknowledged-history truncation, corruption, writer collision
and write uncertainty. They are not production-caller or future-window receipts.

For deployments in which more than one process or machine can contend for this
authority, the file adapter is insufficient by contract. Use
`FencedFinalHoldoutOwnerV1` over a host implementation of
`FinalHoldoutCasStoreV1`. The store must provide linearizable CAS, while
`HoldoutWriterFenceV1` supplies a monotonic generation and lease digest.
Takeover preserves the replayable journal and changes the authoritative state
digest; an old writer therefore fails its next CAS. Accepted-or-unknown store
writes return `Indeterminate`, poison the handle and require reopen/reconcile.

## Observed-time longitudinal admission

V3 binds `ObservedFutureWindowV1` records to the frozen plan, objective, dataset,
snapshot IDs, exact window set, observed source cuts and a host-preregistered
minimum window duration. Time values use **Unix microseconds throughout the
selected trust profile**, including signer lifetimes and the caller's current
time. The frozen time must equal the generator's signed plan timestamp. Windows
must follow freezing, not overlap, have nonzero observed counts and distinct
source cuts, and end before the observer's signed observation and trusted current
time. The final holdout window must be among those observed windows.

The independent observer signs `future_window_signing_payload_v1`. The evaluator
signs `longitudinal_evaluation_signing_payload_v3`, including the time evidence,
observer signature and minimum duration; a changed policy requires new evidence.
Existing trust, role separation, support, intervals, retention and unlearning
checks still run. The host must authenticate durable preregistration and the
observer's actual collection/clock provenance; signatures alone do not prove the
calendar elapsed or that measurements are honest. Native virtual-clock tests are
explicitly **not** future-calendar efficacy evidence. No capability level changes.
