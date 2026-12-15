# learning.eval production contract

This file is the normative public-surface and ownership contract for
`learning.eval`. The architectural guide, evidence-admission notes, native
mapping, Lane E matrix and execution dossier must not weaken this contract.

## Authority boundary

An evaluation can establish eligibility for a later independent selector. It
never selects, activates, promotes or releases a candidate. Every evaluation
decision remains `AuthorityPosture::DENY_ALL`.

`ProductEvaluationRunnerV1` is the composition that derives intervals from actual
estimator receipts and invokes signature-verified V2/V3 admission. Configured
Agentd ObjectiveStart requires a typed sealed-product invocation. The public
composition API also offers explicit product preparation alongside its existing
signed V2 supplied-bundle compatibility entry points. Those legacy signing
contracts are not reinterpreted. Asserted
`AuthenticatedPrincipalV1` values alone are not external authentication.

## API status

| Surface | Status | Permitted use |
|---|---|---|
| `ProductEvaluationRunnerV1::qualify_and_persist` | **Production ingress** | Builds the exact bound bundle internally, runs signed V2/V3 verification and requires durable evidence publication |
| `LockedFileProductEvidenceSinkV1` | **Owner-local publication adapter** | Durably records the full decision under namespace/execution identity; lookup is a storage observation, never a recovered sealed qualification |
| `AgentdIntelligenceProductRunnerV1::prepare_product_qualified_for_composition` | **Explicit product consumer** | Requires a sealed receipt, its exact dataset snapshot and a fresh request-bound evaluator use-attestation; produces an advisory envelope through existing owner/currentness gates |
| `AgentdState::start_canonical_intelligence` | **Configured ObjectiveStart consumer** | Requires `build_product_qualified`; a provider implementing only legacy `build` fails closed before owner preparation or run admission |
| `evaluation_signing_payload_v2` / `longitudinal_evaluation_signing_payload_v3` | **Public signer contracts** | External signers attest exactly the runner-derived bundle/timing bytes |
| `decide_with_signed_evidence_v2` | **Public signed-admission primitive** | Used by ProductRunner and Agentd compatibility preparation; verifies the supplied bundle and signatures but does not recompute its estimator inputs |
| `decide_with_signed_longitudinal_evidence_v3` | **Crate-internal verification primitive** | Used by the product runner for signed observer/time admission |
| `freeze_product_evaluation_plan_v1` | **Production plan freeze** | Freezes V2 metric roles, metric-to-estimator mapping and candidate/baseline temporal plan identities before holdout release |
| `FencedFinalHoldoutOwnerV1` + `FinalHoldoutCasStoreV1` | **Production-required when multiple writers/hosts can contend** | Linearizable CAS, monotonic writer fencing and accepted-or-unknown reconciliation |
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
owns it. The adapter does not dynamically prove that no aliases exist; separately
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

## Canonical product consumer

The repository's current signed consumer is
`codex-rs/hepta-intelligence/src/evaluated_shadow.rs::run_evaluated_shadow_v1`. It now accepts only a sealed `ProductQualificationReceiptV1`, checks its trust digest against the current host verifier, binds its dataset/objective/snapshot set and requires the same evaluator to sign the candidate bytes against that terminal receipt. It no longer re-runs low-level V2 admission. This closes the repository-controlled product qualification spine without claiming runtime activation, target-host qualification or production longitudinal efficacy.

### Agentd compatibility and explicit product consumer boundaries

`hepta-agentd/src/intelligence_evaluation.rs::AgentdEvaluationSessionV1::evaluate`
binds the current evaluation owner and an evaluator use-attestation to the run,
objective, snapshot, context receipt, candidate set and selected candidate. It
then calls public `decide_with_signed_evidence_v2` on `AgentdSignedEvaluationV1`'s
supplied bundle. This authenticates an evaluator's assertion; it does not require
`ProductQualificationReceiptV1`, join released rows to a frozen product cohort,
or independently recompute the supplied statistical intervals. This existing
path and its `evaluation-use.v1` signing bytes remain unchanged.
Its current signature checks must not be described as ProductRunner provenance
or as proof of independence, simultaneous coverage, or cross-generation gains.

`prepare_product_qualified_for_composition` instead accepts
`AgentdProductEvaluationV1`. It validates the private qualification seal, binds
the exact dataset/objective/single-snapshot set, checks the qualification against
host-activated current learning trust, and verifies the same evaluator's fresh
use-attestation against the current `learning.eval` owner key and authority epoch.
The new `hepta.agentd.product-evaluation-use.v1` signer contract binds the run,
objective, canonical snapshot, actual context receipt, candidate set, selected
candidate and terminal qualification/publication identities. It never re-runs
low-level admission over caller-replacement intervals. Supplying legacy signed
evidence together with this new input is rejected, without fallback.

Both preparation entry points share the existing bounded worker, owner algorithms,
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
use-attestation from its real evaluator. This synchronous provider boundary runs
before the bounded worker and must not reconsume holdout data to manufacture a
receipt on each retry. No receipt deserializer, private-seal constructor, signing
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
