# learning.eval production contract

This file is the normative public-surface and ownership contract for
`learning.eval`. The architectural guide, evidence-admission notes, native
mapping, Lane E matrix and execution dossier must not weaken this contract.

## Authority boundary

An evaluation can establish eligibility for a later independent selector. It
never selects, activates, promotes or releases a candidate. Every evaluation
decision remains `AuthorityPosture::DENY_ALL`.

Product qualification enters through `ProductEvaluationRunnerV1`, which derives
intervals from actual estimator receipts, invokes signature-verified V2/V3
admission and emits a sealed qualification receipt only after durable evidence
publication. Agentd retains its explicit action-evidence compatibility input,
adds a distinct model-qualified V2 input, and requires a typed published-product
invocation for configured ObjectiveStart. These contracts preserve different
subject and signature bindings; the compatibility input alone does not establish
ProductRunner provenance. Asserted
`AuthenticatedPrincipalV1` values alone are not external authentication.

## API status

| Surface | Status | Permitted use |
|---|---|---|
| `ProductEvaluationRunnerV1::qualify_and_persist` | **Production ingress** | Builds the exact bound bundle internally, runs signed V2/V3 verification and requires durable evidence publication |
| `consume_product_qualification_v1` | **In-process product consumer** | Reconstructs the exact estimator-bound bundle and rechecks the complete qualification decision under host-supplied trust at use time; Qualification scope only |
| `LockedFileProductEvidenceSinkV1` | **Owner-local publication adapter** | Durably records the full decision under namespace/execution identity; lookup is a storage observation, never a recovered sealed qualification |
| `AgentdIntelligenceProductRunnerV1::prepare_product_qualified_for_composition` | **Explicit product consumer** | Requires a sealed receipt, its exact dataset snapshot and a fresh request-bound evaluator use-attestation; produces an advisory envelope through existing owner/currentness gates |
| `AgentdState::start_canonical_intelligence` | **Configured ObjectiveStart consumer** | Requires `build_product_qualified`; a provider implementing only legacy `build` fails closed before owner preparation or run admission |
| `evaluation_signing_payload_v2` / `longitudinal_evaluation_signing_payload_v3` | **Public signer contracts** | External signers attest the exact runner-derived bundle/timing bytes |
| `decide_with_signed_evidence_v2` | **Public signed-admission primitive** | Used by ProductRunner and current Agentd; verifies the submitted bundle and metric gates but neither recomputes estimator inputs nor produces a sealed qualification receipt |
| `decide_with_signed_longitudinal_evidence_v3` | **Crate-internal verification primitive** | Used by ProductRunner and self-evolution selection preparation for signed observer/time admission; only ProductRunner emits product qualification |
| `freeze_product_evaluation_plan_v1` | **Production plan freeze** | Freezes V2 metric roles, metric-to-estimator mapping and candidate/baseline temporal plan identities before holdout release |
| `FencedFinalHoldoutOwnerV1` + `FinalHoldoutCasStoreV1` | **Production-required when multiple writers/hosts can contend** | Linearizable CAS, monotonic writer fencing and accepted-or-unknown reconciliation |
| `BudgetedFinalHoldoutCasStoreV1` + `FinalHoldoutRiskPolicyV1` | **Optional cumulative family-risk profile** | Enforces one immutable campaign budget through the existing CAS journal; all protected consumers must use this wrapper |
| `DurableFinalHoldoutJournalV1` | Single-host/cooperative-owner only | Local file durability when the host can guarantee exclusive namespace ownership |
| `trusted_inprocess::decide_independently{,_v2}` | **Trusted-only** | Explicit compatibility/test feature; never external qualification ingress |
| `trusted_inprocess::evaluate_legacy_inprocess_v1` | **Deprecated / trusted-only** | Legacy deterministic comparator; cannot be used as production qualification |

The `trusted_inprocess` module is absent from default builds and is available
only with the explicit `trusted-inprocess-eval` feature.

## Signed admission

For ordinary qualification:

1. freeze the V2 plan and metric roles before holdout observation;
2. durably consume the exact frozen plan through the authoritative holdout owner;
3. authenticate the generator's signature over the frozen plan digest;
4. authenticate the evaluator's signature over the exact V2 evaluation payload;
5. verify current host-owned trust, scope, objective, authority epoch, lifetime and revocation; generator, evaluator and longitudinal observer must be pairwise distinct by principal, credential chain, signing key and controller;
6. run the bound statistical, support, safety and claim-scope checks;
7. persist the decision together with trust/authentication digests.

A `SystemLongitudinal` claim additionally requires V3 signed observer/time
evidence. Synthetic future IDs or virtual timestamps are never future-calendar
efficacy evidence.

## Final-holdout ownership

### Single host

`DurableFinalHoldoutJournalV1` is valid only when the host provides an
exclusive authorized regular file, independently retained current anchor and
durable containing-directory semantics. Its file lock coordinates cooperating
local owners; it is not a distributed lock.

### Multiple processes or hosts

A multi-writer deployment must implement `FinalHoldoutCasStoreV1` with
linearizable compare-and-swap semantics. The authoritative record binds:

- scope binding;
- writer owner identity;
- strictly positive monotonic fence generation;
- lease/fence digest;
- complete replayable journal snapshot;
- state digest.

A newer generation may take ownership only through CAS while preserving the
journal. Once that CAS succeeds, an older writer's expected state is stale and
its next consume must conflict. A store write whose commit status is unknown
must return `Indeterminate`; the owner poisons the handle and requires reload
and reconciliation before any further use.

The repository provides `LockedFileFinalHoldoutCasStoreV1` as a concrete
single-filesystem CAS backend. It holds an exclusive OS lock, appends checksummed
fence/plan events, fsyncs each committed transition, replays on recovery and
requires an independently retained `FinalHoldoutCasAnchorV1` minimum to reject
backup rollback. `HoldoutFenceIssuerV1` resumes generation from that retained
anchor and binds issued leases to a host authority digest. The backend provides
cross-process semantics directly; cross-host use additionally requires a shared
filesystem whose locks and fsync are documented as linearizable across those
hosts.

The host remains responsible for authenticating the store namespace, retaining
the minimum anchor independently of the journal backup, containing-directory
durability, retention and physical storage policy. A backup must not be able to
manufacture a newer fence or current authoritative state.

## Cumulative family-risk profile

`BudgetedFinalHoldoutCasStoreV1` wraps the existing authoritative CAS backend.
`FinalHoldoutRiskPolicyV1` binds a campaign identity, a cumulative limit in
integer parts per million, and an evaluation-protocol digest. Construct the
underlying store and fenced owner with `policy.binding()`; changing the policy
creates a different binding and cannot reopen the old history under new terms.

The wrapper validates the original journal and sums each committed plan's
`family_alpha_ppm` once. This is the already family-adjusted allocation, so it is
not divided by `simultaneous_comparisons` again. Consumption must append exactly
one plan at the current fence. Takeover may advance the fence with identical
history. Reset, batch append, excess allocation, and same-fence no-op CAS are
rejected before delegation to the original linearizable store.

Consequently an exact-plan retry through this profile cannot call the product
runner's `release_after_consumption` again. The earlier `manifest_digest` call
remains subject to the provider's nonrevealing contract. A provider failure after
committed consumption does not refund the allocation. An uncertain commit stays
`Indeterminate`; the original owner is poisoned until authoritative recovery.
`risk_anchor()` reports current accounting with `AuthorityPosture::DENY_ALL`.

A cumulative error guarantee additionally requires each allocation to be fixed
before its reveal and its error bound to hold conditional on all previous
information, including partial information from failed providers. The wrapper
accounts allocations; it cannot establish those statistical premises, prevent
separate campaign issuance or store forks, or constrain direct access to an
unwrapped store/provider. Deployments need one authoritative campaign binding
and must route every protected comparison through this profile. Integer-ppm
accounting is finite risk spending, not an implemented unbounded e-process.
Validation replays the original history; no high-throughput bound is claimed.

## Canonical product evaluation chain

`ProductEvaluationRunnerV1` is the canonical evaluation composition. It freezes
the metric-to-estimator mapping into the bound estimand, consumes the final
holdout through `FencedFinalHoldoutOwnerV1`, and only then invokes the
`FinalHoldoutProviderV1::release_after_consumption` boundary. Candidate and
baseline metric intervals are derived from sealed `TemporalEvaluationReceipt`
and `ClusterOpeEstimate` receipts; a caller cannot submit replacement
`MetricGateV1` intervals. The runner builds the signed qualification bundle itself and returns success only after `ProductQualificationEvidenceSinkV1` returns a nonzero durable publication digest. The resulting `ProductQualificationReceiptV1` has a private integrity seal and binds the candidate, evaluator, objective, dataset, snapshot set, claim scope, signed decision and durable publication.

The product freeze retains a canonical commitment to the final fold's training
and held-out principal, episode and window sets. It now rejects a final fold
containing multiple windows: the V1 plan permits such folds but does not encode
which members belong to each window, so a final-window subcohort cannot be bound
without additional information. This is a new fail-closed product constraint.
After durable consumption and release, the runner requires exact
set equality before estimating either policy; changing membership or dropping
the last row of a declared lineage fails. Reordering rows does not change the
commitment. This binds the declared marginal sets only: authentic row records,
joint lineage relations, the complete decision/row universe, true outcomes,
cluster independence and family error across repeated or cross-generation
evaluations remain separate evidence obligations. This check protects the
ProductRunner path only.

### Durable local publication and reconciliation

`LockedFileProductEvidenceSinkV1` implements the product sink using the existing
exclusive file-lock capability. The trusted host supplies an authorized regular
file and a nonzero binding for its namespace and owner generation. It also owns
containing-directory durability and independently retained checkpoints. The
constructor does not authenticate a namespace or create a signer. This is a
cooperating single-filesystem owner boundary, not a distributed publication quorum.
The host must transfer exclusive access to this open file description, excluding
cloned or aliased reads, seeks, writes and lock/unlock operations while the store
owns it. On Unix, operations also reject a handle inherited by another process
through the existing lock owner's process check. The adapter does not dynamically
prove that no aliases exist; separately
opened read-only descriptions are not excluded by this condition. The host must
retain each required minimum checkpoint independently before relying on rollback
detection for that prefix. The adapter does not atomically commit that external
checkpoint with the journal; checkpoint-owner reconciliation remains the host's job.

Each record commits the namespace, execution, sequence, previous record and every
field of the signed decision, including ordered failed metrics. It uses the
existing canonical V1 encoding under a new storage type. Existing evaluator
signing bytes, qualification evidence digests and private receipt seals are
unchanged. Identical retries return the same durable publication digest without
appending; a different decision for the same execution rejects. The adapter caps
the file at 32 MiB, decisions at 32 KiB and records at 1,024. These are storage
bounds, not a process-memory or throughput claim.
At capacity, new records reject while committed idempotent retries remain
available; automatic deletion, rotation and checkpoint reset are not provided.

A publication returns only after `sync_all`. Uncertain writes poison the handle.
Recovery requires a minimum checkpoint from independent trusted state, validates
the whole bounded hash chain and never truncates an incomplete tail. Lookup must
match the exact decision; `NotObserved` refers only to the validated local prefix.
Recovery errors or uncertain storage must not be translated into nonpublication
or permission to consume a holdout again. A complete recovered record can resolve
a storage observation; it cannot recreate `ProductQualificationReceiptV1`'s
private seal, authenticate a new evaluator, satisfy current owner/trust checks or
grant FinalUse. The production CLI provider, independently durable checkpoint
owner and sealed-receipt recovery protocol remain separate integration work.

## Existing consumer guarantees

`codex-rs/hepta-intelligence/src/evaluated_shadow.rs::run_evaluated_shadow_v1`
accepts a sealed `ProductQualificationReceiptV1`, checks current host trust and
the dataset/objective/snapshot set, and requires the same evaluator to bind
actual candidate bytes and generation to that terminal receipt. It does not
re-run low-level V2 admission. Agentd's `cross_owner_terminal_validation.rs`
also requires sealed qualification, current independent selection and the
actual terminal artifact's identity, generation and digest, together with the
existing source and publication owners.

Agentd's explicit Action compatibility input in `intelligence_evaluation.rs`
verifies the public signed
V2 bundle and a current-owner attestation for the actual run, context and
selected action. `hepta-intelligence/src/plasticity_product.rs` also consumes
signed V2 evidence. These paths authenticate their evidence but do not require
a `ProductQualificationReceiptV1`; a nonzero receipt digest is not proof of
sealed estimator execution, authoritative durable holdout consumption or
qualification publication. The explicitly named
`self_evolution_compatibility_v1::prepare_self_evolution_selection_v1` accepts the
original signed longitudinal bundle without a product qualification. Root
self-evolution preparation requires the current sealed qualification. A consumer
must choose its declared profile and cannot pass a compatibility token as a
current qualified selection.

An action/proposal ID does not itself identify a qualified policy artifact.
The model-qualified V2 and published-product Agentd paths below add explicit
evaluated subjects and actual owner-provided artifact/execution bindings. Other
consumers retain their stated contracts. These distinct guarantees must not
be collapsed into one repository-wide qualification claim. None of these
evaluation paths alone grants activation, promotion or release, or establishes
future-calendar efficacy.

### Agentd action and model qualification boundaries

The ordinary `AgentdIntelligenceProductRunnerV1` accepts explicit
`AgentdSignedEvaluationInputV2::Action` and `::Product` variants. The Action
variant retains `AgentdEvaluationSessionV1` and its V1 signing domain. Its
supplied bundle authenticates an evaluator assertion; it is not ProductRunner
provenance or model qualification. Existing host callers migrate the source
input with `Some(signed.into())`; no existing signature changes meaning.

The Product variant consumes an `AgentdSignedProductEvaluationV2` through the
same bounded worker, canonical owner stages, freshness fences and admission
path. `consume_product_qualification_v1` validates both private receipt seals,
reconstructs the exact product bundle and metric roles from the temporal
comparison, and requires the current signature-verified decision to equal the
persisted qualification decision. Its V2 evaluator use-attestation binds this
qualification to the actual run, snapshot, context, legal action set and chosen
action, and separately to the model artifact bytes and generation used in the
host-supplied intuition policy input. Model candidate and selected action IDs
are separate identities. SystemLongitudinal is outside this consumer's V1
qualification contract and still requires its independent V3 timing evidence.

A Ready model-qualified preparation exposes the consumed terminal receipt through
`PreparedAgentdIntelligenceRunV1::consumed_product_qualification`; Action
preparations return None. The receipt is an observation and never an adoption,
selection or FinalUse grant. Private in-process seals are not a wire signature.
The host still owns authenticated current trust, publication durability, raw
record provenance, model loading and independent operational evidence. Standard
daemon startup still needs to activate that trust and attach the real owner
providers. These interfaces do not establish model improvement, actual
Adopt/NoUpdate, later-task use or production longitudinal efficacy.

### Published-product preparation and configured ObjectiveStart

`prepare_product_qualified_for_composition` accepts
`AgentdProductEvaluationV1`. It validates the private qualification seal, binds
the exact dataset/objective/single-snapshot set, checks the qualification against
host-activated current learning trust, and verifies the same evaluator's fresh
use-attestation against the current `learning.eval` owner key and authority epoch.
This contract requires the qualification candidate to be the selected action;
it does not reinterpret the model/action separation of the V2 input above.
The `hepta.agentd.product-evaluation-use.v1` signer contract binds the run,
objective, canonical snapshot, actual context receipt, candidate set, selected
candidate and terminal qualification/publication identities. It never re-runs
low-level admission over caller-replacement intervals. Supplying legacy signed
evidence together with this new input is rejected, without fallback.

All preparation entry points share the existing bounded worker, owner algorithms,
stage budgets and final currentness fence. Preparation produces an advisory
envelope; it does not itself admit a run, load a Cell, consume FinalUse or authorize
an external effect. Dataset row truth, independent control domains, target-host
execution and forward gains remain separate evidence obligations.

The configured `ObjectiveRuntimeHost::submit` ->
`AgentdState::start_canonical_intelligence` route now calls
`AgentdIntelligenceInvocationProviderV1::build_product_qualified`, which returns
an in-process `AgentdProductQualifiedInvocationV1` with a nonoptional product
qualification. Its default returns `product_qualification_required`; the daemon
never calls legacy `build` as a fallback. The original invocation validation,
live AuthBus/Fleet checks, durable Running generation/fence, intuition policy
gate and run/context admission remain in place. An unmigrated configured provider
therefore stops at this boundary; the explicit no-composition development profile
has not been redefined as product qualification.

Host implementations must supply an already-published receipt and a fresh
use-attestation from its real evaluator. This synchronous provider call runs in
the existing supervised blocking worker, under the original RunStart's remaining
microsecond deadline and the existing provider cutoff. It must not reconsume
holdout data to manufacture a receipt on each retry. No receipt deserializer, private-seal constructor, signing
owner or CLI provider is added here. Provisioning a concrete production producer,
durable receipt lookup/recovery, physical execution and FinalUse remain open
integration obligations. Tests of this consumer use real ProductRunner receipts,
SQLite AuthBus, Fleet and a durable RunStart under the explicit Test intuition
profile; they do not establish the separate production intuition workflow.

## CI closure evidence

Repository-controlled source qualification is the
`Hepta Lane E gap closure` workflow. For `learning.eval`, the mandatory
`learning-eval-qualification` job must retain a commit-addressed artifact that
binds at least:

- source commit and tree;
- workflow run identity and build identity;
- `Cargo.lock` digest;
- this production-contract digest;
- `NATIVE_MAPPING.md` and Lane E traceability digests;
- coverage report digest and measured line coverage, with `>=85%` line coverage enforced by CI;
- repeated fenced-holdout stress result;
- signed cross-crate E2E test identity and evaluated-shadow signed runtime-admission E2E;
- creation time and expiry.

The manifest is provenance-attested by GitHub Actions. These are repository
source/CI facts only. They cannot self-issue live outcomes, real future-calendar
observations, independent semantic/operator acceptance, canary, selection,
promotion or release evidence.

## Completion states

`source_qualified_exact_head` may be claimed only for a candidate whose exact
head and ordered-parent synthetic merge pass the Lane E workflow including the
mandatory learning-eval qualification artifact. External evidence gates remain
open independently and must not be collapsed into source qualification.

## DecisionCell split evaluation

`CellSplitEvaluationRequestV1` is the adapter for the typed
`hepta-types::CellSplitV1` contract. It requires the existing product runner's
sealed candidate/baseline temporal receipts, a `SystemLongitudinal` bundle,
V3 observed-time windows, pairwise independent Generator/Evaluator/Observer
verification, a timing Observer distinct from a resource Observer, and a
host-observer-signed resource evidence. The original
`evaluate_cell_split_long_horizon_v1` verifies the joint V2 payload returned by
`cell_split_resource_observation_signing_payload_v2`: the resource receipt,
sealed temporal execution, complete evaluation metrics and roles, and exact
observed window are bound together. Metric support digests retain their own
estimator domains; a standalone resource signature cannot satisfy this entry.

`evaluate_cell_split_long_horizon_with_standalone_resource_v1` names the
separate resource-aware producer profile. It keeps the existing standalone
resource signature and requires the six resource metric support digests to
equal that resource payload digest. Neither evaluator falls back to the other
signature profile. Both return evidence only and preserve the current signed
product/holdout/timing owner. The adapter binds utility, old-task retention, task coverage, negative transfer,
latency, memory, communication, training cost, failure rate and rollback rate.
It returns evidence only; it cannot select, activate, route or retire a child.

`CellSplitLifecycleJournalV1` is a replayable state boundary for
`proposal -> evaluation pending/accepted -> canary -> retained/quarantined ->
retired/rolled back`. Retired and rolled-back states are terminal, so replay
rejects stale append attempts to that lifecycle history. A journal terminal
state does not independently prove that an external process, route or writer
has stopped. The journal is not itself a durable writer; the owning learning
ledger must persist its events and head digest. `canonical_bytes()` is the
replay payload for that owner; it does not claim fsync, CAS commit or witness
publication.

`CellSplitProposalSourceV1` deterministically emits a proposal receipt from an
observed parent trigger. The original `run_cell_split_automation_v1` accepts
`CellSplitAutomationExecutorV1`, whose methods only observe separately retained
typed evaluation, canary and retirement completions. It does not dispatch an
effect. Missing, pending, indeterminate or failed observations cannot authorize
a retry, quarantine, rollback or retirement. A recovered retirement requires
its own checked typed owner completion rather than a tombstone digest alone.

`run_cell_split_dispatch_automation_v1` and
`CellSplitDispatchAutomationExecutorV1` explicitly name the existing execution
profile. Its signed evaluator/canary/retirement calls, pending reconciliation,
unknown-ACK handling and no-repeat recovery are retained. The two coordinators
share data contracts but have no fallback into each other.

`CellSplitAutomationJournalOwnerV1` remains the journal adapter seam. The
in-memory implementation is source qualification only. Production composition
must supply the actual owners, admitted evidence and host protocol linking the
durable TaskFlow and learning-ledger chains.

`CellSplitLearningLedgerJournalOwnerV1` is the durable learning-ledger side of
that seam. It wraps `CellSplitLearningLedgerV1`, which fsyncs each lifecycle
frame, advances an independently retained witness frontier, and replays the
exact `proposal -> evaluate -> canary -> retain/quarantine -> retire/rollback`
prefix after restart. It rejects a foreign split, sequence rewrite, state-tag
rewrite, support-digest rewrite, stale predecessor, or unwitnessed tail. This
adapter deliberately does not claim that a learning-ledger event is a
TaskFlow event: its owner-event digest is a deterministic binding for the
ledger frame. A production host must bind this ledger chain to the fenced
TaskFlow run (and retain both commit witnesses) before claiming the combined
TaskFlow/learning-ledger gate. The adapter therefore supplies durable
replayability, not the missing host-level atomicity by itself.

The cell-split adapter uses `CellSplitV1::evaluation_subject_digest()` before
evaluation. The subject digest excludes final evaluation, retention,
negative-transfer and cost receipts so the frozen plan can be bound before
holdout collection. `CellSplitLongHorizonEvaluationReceiptV1::bind_contract`
validates a cloned candidate before installing those receipts into the fully
validated split record. Failure leaves the supplied split unchanged. Passing
canary evidence still requires a positive observed-request count, valid receipt
shape, exact split generation and checked digest; the current constructor also
rejects a zero-observation receipt before lifecycle admission.

### Durable owner replay and retries

The original `CellSplitTaskFlowJournalOwnerV1` keeps the csl1/csl2 storage
profile: tokens are at most 256 bytes, lifecycle events at most 256, scanned
TaskFlow events at most 4,096 and aggregate payload at most 4 MiB. Inline role
bytes exceeding the token budget fail before any write. Its joint
`commit_async_with_role_qualification_in_ledger` API first validates
the complete append and current TaskFlow frontier, then stores the full bounded
role bytes in the actual witnessed learning ledger and publishes a csl2
reference. Reopen resolves the full bytes against the same ledger binding,
record identity and witnessed frontier. A missing ledger cannot be replaced by
a digest, and the two stores are not one atomic transaction. A ledger append
may survive a later TaskFlow failure; recovery must reconcile that evidence.

`CellSplitTaskFlowEvidenceJournalOwnerV1` explicitly names the existing
WaitWithEvidence storage profile. It uses `taskflow_event_page`. Every page must match the
same owner, workflow definition, run, thread and complete verified run snapshot;
a concurrent change rejects the read. Only decoded lifecycle records are
accumulated across pages, and the last wait identity must match the verified
run projection. Complete role records use the bounded
`WaitWithEvidence` field (16 KiB); the original payload-free `csl1` wait
token and the engine's 256-byte token limit remain unchanged. Existing bounded
legacy `csl1:...:hex` records remain readable.

The WaitWithEvidence owner and shared learning-ledger adapter compare the
payload on the exact last lifecycle record
during a retry, including an empty payload. They cannot reuse an older
nonempty record for a later empty transition. The WaitWithEvidence owner validates
the complete candidate journal before registering a definition or creating a
run, and rechecks the lifecycle frontier after acquiring a writer fence.
An interrupted Wait/Resume/terminal suffix can be completed from durable
history without calling the evaluator, canary owner or retirement owner again.

The governed planner retains the current `CellSplitV1` contract. A `Copy`
state transform preserves the admitted schema; transformed schemas remain
explicit for Partition, Reset and Custom. The current temporal receipt's
integrity validator is exposed without replacing its paired-evaluation checks,
and the current role replay validator keeps the pre-evaluator evidence binding.

Source integration requires the matching bounded TaskFlow evidence transition
and the learning-ledger implementation. Formatting, official dependency
generation and the repository's original native test commands are the
acceptance gates for this composition. The regression sources exercise real
temporary ledger/witness files and TaskFlow stores, complete role payloads,
multi-page replay and interrupted terminal suffixes; their presence is not a
claim that those native runs or a production deployment have passed.

## Separate self-evolution input and signature contracts

The root selection API retains its current mandatory qualification argument,
qualified receipt commitments, current-use fences and V2 ordinary/V3 product
selector payloads. The original successful ten-argument preparation is restored
under `self_evolution_compatibility_v1`, with the original public types, exact
V1 ordinary and V2 product-bound selector bytes, original bounded dataset/ledger
verification, future-window checks, independently signed selector and rollback
admission, and complete selected-candidate citation consumer. The product-bound
compatibility entry still requires the original sealed qualification and exact
candidate binding; it is not an unsigned alternative.

The compatibility namespace's opaque prepared, selected, rollback and census
values are distinct from the root values. Neither namespace exposes a conversion
that can manufacture the other's private token. Each admission entry verifies
only its own exact payload. The real-ingress regressions use the existing signed
ledger/product fixture: qualification-free preparation, original rollback,
authentic cross-profile signature rejection, current qualified success and
original dataset/generation/candidate-byte rejection are separate assertions.
No caller is automatically retried through a less restrictive entry.

A selection proves its stated evidence admission, not current durable-state
compatibility, live writer fencing, preservation of successor writes, model
activation or FinalUse. The existing Agentd model/current-owner consumers retain
root qualified tokens and their original current-use checks. Historical V1
material must explicitly choose the compatibility namespace and its lower
provenance claim; it cannot be relabelled as a current V2/V3 qualification.

## Artifact-bound completed execution and exact replay meaning

`evaluate_artifact_temporal_comparison` retains the current direct evaluation
contract: once the holdout is consumed, a repeated call fails before another
provider release. The added `evaluate_or_readback_artifact_temporal_comparison`
validates the same ordered artifact bytes/generations/runtime/adapter identities
and exact frozen product plan, then delegates to the original durable execution
claim/complete/readback owner. A newly claimed execution invokes the existing
adapter and evaluator attestor once. An existing completed execution verifies
its original signature and raw bounded record under the current temporal plans,
namespace, evaluator and current holdout owner. Pending or unknown work remains
unresolved and cannot trigger another computation or signature.

`readback_artifact_temporal_comparison` accepts neither a provider nor an
attestor. It cannot claim or complete an execution. Cold reopening uses the
actual locked holdout and execution files and independently retained minimum
anchors; a public receipt or digest is not a substitute for either owner.

This is an explicit semantic migration of the original exact-plan replay test:
the successful repeated result is the original authenticated receipt, including
its `Recorded` holdout disposition, and both durable anchors stay unchanged.
The original two provider releases and synthesized `IdempotentReplay` receipt
are superseded by one provider release and a completed-record read. The former
strict repeat-release rejection test and all original artifact mismatch,
post-consumption failure, payload bound and durable qualification assertions
remain in place alongside the restored positive result-replay case.

## Trusted threshold diagnostic compatibility

Under the non-default `trusted-inprocess-eval` feature,
`evaluate_legacy_inprocess_v1` keeps the current incomplete-evidence-first
classification. `evaluate_legacy_failed_metrics_first_v1` explicitly preserves
the original V1 comparator: when a known regression coexists with unsupported
metrics, it returns `Ineligible` with the original failed-metric list and digest;
the current entry returns `InsufficientEvidence`. Both decline eligibility.
The two classifications and their evidence digests are not treated as identical.
All original threshold tests are retained against the historical function,
while the existing incomplete-evidence regression stays bound to the current
function. Neither trusted entry is signed production admission.
