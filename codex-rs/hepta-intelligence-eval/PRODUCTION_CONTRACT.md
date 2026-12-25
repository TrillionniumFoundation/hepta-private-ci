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
publication. The ordinary Agentd consumer requires that sealed receipt and
revalidates its exact signed decision under current host trust and time.
Asserted `AuthenticatedPrincipalV1` values alone are not external authentication.

## API status

| Surface | Status | Permitted use |
|---|---|---|
| `ProductEvaluationRunnerV1::qualify_and_persist` | **Production ingress** | Builds the exact bound bundle internally, runs signed V2/V3 verification and requires durable evidence publication |
| `product_source16d_v1::consume_product_qualification_v1` | **Explicit Source16d Product consumer** | Reconstructs the exact bound bundle and rechecks sealed qualification at current use time; preserves the stronger ordinary Current Action ingress |
| `evaluation_signing_payload_v2` / `longitudinal_evaluation_signing_payload_v3` | **Public signer contracts** | External signers attest the exact runner-derived bundle/timing bytes |
| `decide_with_signed_evidence_v2` | **Public signed-admission primitive** | Verifies the submitted bundle and metric gates but neither recomputes estimator inputs nor produces a sealed qualification receipt |
| `revalidate_product_qualification_v1` | **Public current-use verifier** | Checks an existing sealed qualification against the exact signed decision under current host trust and time; consumes no new holdout and publishes no new evidence |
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

## Existing consumer guarantees

`codex-rs/hepta-intelligence/src/evaluated_shadow.rs::run_evaluated_shadow_v1`
accepts a sealed `ProductQualificationReceiptV1`, checks current host trust and
the dataset/objective/snapshot set, and requires the same evaluator to bind
actual candidate bytes and generation to that terminal receipt. It does not
re-run low-level V2 admission. Agentd's `cross_owner_terminal_validation.rs`
also requires sealed qualification, current independent selection and the
actual terminal artifact's identity, generation and digest, together with the
existing source and publication owners.

Ordinary Agentd `intelligence_evaluation.rs` requires a sealed
`ProductQualificationReceiptV1`, revalidates its exact signed decision, and
binds its evidence and publication digests to the current-owner attestation for
the actual run, context and selected action.
`hepta-intelligence/src/plasticity_product.rs` separately consumes signed V2
evidence without requiring this receipt. A nonzero receipt digest alone is not
proof of sealed estimator execution, authoritative durable holdout consumption
or qualification publication. The public self-evolution preparation wrapper
accepts a signed longitudinal bundle; a stronger consumer must bind its
selection evidence to the sealed qualification and actual artifact.

An action/proposal ID does not itself identify a qualified policy artifact.
Migrating ordinary consumers requires an explicit evaluated subject and actual
owner-provided artifact/execution bindings. These distinct guarantees must not
be collapsed into one repository-wide qualification claim. None of these
evaluation paths alone grants activation, promotion or release, or establishes
future-calendar efficacy.

### Current Agentd consumer boundary

`hepta-agentd/src/intelligence_evaluation.rs::AgentdEvaluationSessionV1::evaluate`
binds the current evaluation owner and an evaluator use-attestation to the run,
objective, snapshot, context receipt, candidate set and selected candidate. It
requires `AgentdSignedEvaluationV1::qualification` to carry the existing sealed
`ProductQualificationReceiptV1`. The V2 evaluator-use payload and resulting
consumption receipt both bind its evidence and publication digests.
`revalidate_product_qualification_v1` checks receipt integrity, the complete
qualification context, and equality of the reverified signed decision under
the host's current verifier and clock.

The legacy `intelligence_evaluation_binding_payload_v1` signing-preimage helper
remains available for existing format readers. Canonical Agentd consumption
requires the qualification-bound V2 payload; the V1 helper is not a downgrade
path. Supplying `AgentdSignedEvaluationV1` now requires the real qualification
receipt as well as its signed bundle and use attestation.

Revalidation consumes no additional holdout, does not republish evidence and
does not independently rerun the estimators. Host-owned storage, authenticated
original rows, actual candidate artifact/execution binding and statistical
independence remain separate obligations. This consumer check establishes no
activation, release, simultaneous coverage or cross-generation gains.

## Explicit Source16d Product consumption

The ordinary Action consumer above continues to require the Current sealed
qualification receipt and its current-use revalidation. The explicit
`product_source16d_v1::consume_product_qualification_v1` interface is a separate
Product-consumption profile; it does not downgrade the ordinary Action ingress
to the signed-admission primitive or make its nominal receipts interchangeable.

In that profile the consumer rechecks the exact frozen temporal plan,
qualification receipt, estimator bundle and metric roles against the persisted
signed V2 decision. A Product use requires a Qualification claim and exact
candidate, baseline, objective, plan, evidence and decision identities.
Longitudinal V3 admission remains a separate contract. Consumption grants no
selection, activation, promotion or release authority.

The Agentd Product branch is explicit in
`src/intelligence_product_evaluation.rs`. The Product preparation interfaces
retain the supplied product bytes, generation and host policy binding.
Product bytes must be nonempty and at most 16 MiB, the generation must be
nonzero, and the policy's byte/generation identity must match the supplied
Product. A Product candidate is distinct from an ordinary Action identifier.
The emitted use attestation is the Product V2 attestation; Action still
delegates to `AgentdEvaluationSessionV1`.

Preparation, RunStart and admission retain the Current bounded worker,
absolute RunStart deadline, final snapshot and envelope checks. Only a Ready
Product result exposes the consumed Product receipt. Action has no Product
receipt, and reading back an evaluation result does not manufacture authority.
These are source-interface statements for the named profiles. Historical
component receipts do not qualify a newly integrated revision or a target-host
deployment.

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
host-observer-signed joint V2 observation over the exact resource receipt,
sealed temporal execution, full evaluation metrics, role separation and timing.
`CellSplitResourceReceiptV1` retains its own data contract; a standalone legacy
resource signature does not satisfy the joint V2 domain. Existing OPE support
digests and sealed product-runner provenance are preserved. The adapter binds utility, old-task retention, task coverage, negative transfer,
latency, memory, communication, training cost, failure rate and rollback rate.
It returns evidence only; it cannot select, activate, route or retire a child.

`CellSplitLifecycleJournalV1` is a replayable state boundary for
`proposal -> evaluation pending/accepted -> canary -> retained/quarantined ->
retired/rolled back`. Retired and rolled-back states are terminal, so replay
rejects stale append attempts to that lifecycle history. This data-level
terminal state is not proof that an external process, route or writer has
stopped. The journal is not itself a durable writer; the owning learning
ledger must persist its events and head digest. `canonical_bytes()` is the
replay payload for that owner; it does not claim fsync, CAS commit or witness
publication.

`CellSplitProposalSourceV1` and `run_cell_split_automation_v1` provide the
machine-driven source boundary: an observed parent trigger deterministically
emits a proposal receipt. The coordinator binds the split and workflow,
validates the complete bounded journal before continuing, and consumes typed
phase observations. It does not dispatch external effects or infer completion
from a digest. Missing, pending or indeterminate observations remain
unconfirmed; recovery reads the already recorded phase evidence.
`CellSplitAutomationJournalOwnerV1` is an explicit adapter seam. The in-memory
implementation is source qualification only. The durable TaskFlow/ledger
adapter retains bounded references to complete witnessed payloads; its two
stores do not constitute an atomic cross-owner commit.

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
is the subsequent step that validates a cloned candidate before installing
those receipts into the fully validated split record. A failed bind leaves the
original contract unchanged. A passing canary additionally requires at least
one observed request, a valid receipt shape and the exact split candidate
generation; zero observations do not establish a passing canary.

These source contracts do not confer signed authority, independent host
acceptance or proof of completed external effects. Qualification results must
identify the exact tested source and selected controls.
