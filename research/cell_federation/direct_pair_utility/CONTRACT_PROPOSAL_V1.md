# Direct paired utility after external-agent demonstrations — contract proposal V1

Status: design for review. No source changes, compilation, tests, model runs, or new numerical experiments have been performed for this proposal.

## 1. Decision

Add a direct-paired evidence path for actual parent/candidate executions. Preserve the existing OPE, CrossFold, ProductQualification, LedgerWriter, and native-owned-batch contracts unchanged. An external demonstration with an unknown candidate universe or behavior propensity remains an observation; it is never upgraded to ProductionDecisionV2 by filling in probability one, uniform probabilities, inferred candidates, or an artificial abstain action.

The direct path measures two actual outputs for the same frozen task/input/environment. It does not estimate an unobserved teacher counterfactual. Its new result type is not OpeRow or ProductQualificationReceiptV1. Its result carries DENY_ALL and does not append CreditBatch, adopt a candidate, or authorize model/source execution.

The recommended authoritative owner is an explicit successor to the existing exact-rational Python risk/prefix composition. It uses the same actual RiskLedger and sequential_utility implementation, retains permanent source/call claims, and adds a one-time execution claim plus original-result persistence. The Rust evaluation component verifies the direct observation and calls the existing signed-evidence verifier; it does not allocate risk, invent a second result owner, or coerce exact rational alpha into the separate Rust ppm domain.

## 2. Source-bound findings

Primary immutable readset: integration commit f452403f2d9df70990d6709ce1ca08dfaab90eee, tree d99edf461766195a98d595f6e26bbca4f5c51974. Original-result recovery readset: source commit ffb579418aa26f719d18ac1747fb610d61f4fcf2. Root subsequently integrated that implementation; these review inputs are deliberately still identified by the commits actually read.

READSET_INITIAL.json, READSET_SECOND.json, READSET_PROVIDER.json, READSET_PREFIX_CLOSURE.json record exact copied bytes, Git blobs, SHA-256 values, and commits. SOURCE_REVIEW_COVERAGE_V1.json records which complete files or relevant sections were actually read.

| Actual source/call | Existing requirement | Consequence |
|---|---|---|
| learning-ledger/production.rs append_decision | Current Generator evidence, complete candidate set, zero omitted bound, sole writer/witness commit | External observed choices are insufficient |
| production.rs append_outcome | Active authenticated Decision and independent Observer; principal/controller/credential/key checks | No fabricated Decision may be inserted to unlock outcomes |
| intelligence/outcome_credit_v2.rs | Active run/episode binding; outcome and conserved credit are separate commits | Direct utility statistics are not a reward allocator |
| agentd/intuition_policy.rs production_decision_from_authenticated | Actual authenticated intuition receipt supplies chosen propensity and completeness | Its abstain expansion is specific to that actual internal policy |
| infer-worker-host/native_terminal_learning.rs | Original acknowledged Decision and real durable terminal observation precede Observer/Commit | Existing capture cannot authenticate arbitrary external traces |
| native_terminal_durable_learning.rs / native_terminal_observer_transport.rs | Protected Unix peer; durable request and exact signed response; recovery queries original attempt/history | Concrete transport exists, but a generic paired outcome service is not thereby deployed |
| intelligence-eval/product_runner.rs | Metrics are IPS/SNIPS/DR; comparable observations require the same chosen action, behavior probabilities and original outcome | Existing comparison is two evaluation policies over one behavior log, not two executed arms |
| artifact_product_runner.rs | Exact supplied artifact bytes; provider still returns TemporalComparisonInputsV1 | Artifact identity does not supply teacher support/propensities |
| product_original_result.rs / original_result_file.rs | Consumed plan plus missing original means Pending; no second provider call; final authoritative read after comparison | Preserve these recovery semantics, use a different direct-pair codec/profile |
| closure.rs freeze_cross_fold_plan | Real multiple folds and model/prediction identities are required | Do not manufacture folds/predictions to borrow the Rust holdout owner |
| native_pair_utility.py | Full original archive replay; one measured batch is one unit; only owned CPU/wall scope | Its explicit incomplete-cost profile is not the new full-accounting profile |
| evaluator_prefix.py / prefix_codec.py | Exact actual RiskLedger reservation, immutable prefix, permanent aliases/calls; only fixture-only/native-owned-batch modes | A direct mode needs an explicit successor; seal_fixture is not a bypass |
| control-plane/wsp_context.rs | Registered quality/unit/price contracts; gross quality delta, equal-root aggregation, normalization before costs | No result-selected prices, targets, bounds or normalization |
| learning-ledger/signed_evidence.rs | Actual VerifiedLearningEvidence construction, current revalidation and actor separation | Strings naming an Observer or a trust digest are not verified evidence |

The reviewed tree contains the Unix Observer client, its durable learning caller, and test service implementations. Searches are retained verbatim. No claim is made that an independent paired usefulness service is presently installed for arbitrary external agents.

## 3. Boundary with the input work owned by root

The input adapter supplies authorized observable text/actions and provenance. It may supply Unknown/Absent candidate coverage and propensity. No private hidden reasoning is required. User acceptance, physical Completed, and task usefulness remain distinct.

This change does not edit core-adapter, HMI, agentd, source grants, or existing Decision/Outcome encodings. Training on a demonstration and evaluating the trained candidate are separate uses, each subject to the actual source owner's permissions.

A direct-pair evaluation is a new prospective task use. First supported execution mode is a host-approved, isolated, resettable task without externally visible side effects. Both arms receive the same frozen input and initial environment. A production action such as sending a message or modifying a live object must not be blindly executed twice. Such cases return NotComparable under this profile. A later randomized live assignment would require a separate protocol; its known system assignment probability would not be the teacher's unknown behavior probability.

## 4. Frozen plan and exact data contract

Names below are proposed interfaces, not claims of implemented APIs.

### 4.1 DirectPairedPlanV1

Before outcome release, freeze and durably register:

- campaign/trial/plan identity, actual RiskLedger plan_binding/reservation ordinal/contract digest, and exact alpha numerator/denominator;
- exact parent/candidate payload digests, byte sizes, generations, runtime/loader/adapter identities and source pins;
- complete ordered task manifest, common input and initial-environment bytes/identities, allowed tool/state policy, population and component grouping;
- every canonical source-event identity and known alias, including parent lineage, episode/window/user grouping and training/evaluation separation;
- Observer/evaluator/generator identities in an already activated host-owned trust domain; rubric, quality-unit and pricing profiles;
- per-arm limits, deadline, zero retry policy and fixed arm order, or an order schedule selected before outcomes and retained in the plan;
- failure scoring rules, missing/censoring rules, all required cost axes, bounds and prices, one-time/shared cost ownership, result size/count limits;
- exact actual comparator/reader/binary pins and the authorization/currentness interface the host will use.

Initial bounded profile proposed for implementation: at most 256 tasks, two arms per task, at most eight cost axes, one complete batch per statistical unit, 32 MiB maximum original result. Constants must be frozen with the implementation before controls. Limits do not authorize source use.

The local register-before-execute order proves local ordering only. A valid signature or hash does not prove that an external operator never saw holdout material earlier. The existing P14 posthoc-acceptance limitation must remain explicit.

### 4.2 DirectTaskV1 and DirectArmResultV1

Each task has task_id, input identity, environment identity, fixed rubric identity, source identities, and fixed weight. Both arms must match these common bindings. Each arm has a distinct actual call/run identity and binds the payload actually loaded.

Keep physical status separately:
NotStarted, Completed, Failed, TimedOut, Cancelled, Indeterminate.

Keep exact original run/output receipts, exit/signal, timestamps, worker/host identity, owned-process measurement, stdout/stderr or retained references, and source/current-owner receipts. Completed does not provide a quality score. The two arms' outputs and outcomes are expected to be allowed to differ.

### 4.3 IndependentPairedObservationV1

An already authorized independent Observer scores each actual output under the frozen task rubric. The observation state is:
Observed(value), Pending, or Censored(reason).

The signing payload binds complete plan, task, arm, original output/run identity, rubric/unit, observation time, terminality/correction lineage and original support evidence. Existing LearningEvidenceVerifierV1 verifies the actual Observer role; existing actor-separation checks distinguish generator, evaluator and Observer by principal/controller/credential/key. Current trust is revalidated before returning a current result. No new trust root or private signing key is created by this path.

A paired observation is evaluation evidence, not automatically AuthenticatedOutcomeV1. An arm with a real existing acknowledged Decision may additionally use the original sole LedgerWriter path. An offline paired execution without such a Decision must not create a fake one.

### 4.4 Deterministic failure/missing rules

| Physical/evidence state | Quality handling | Statistical handling |
|---|---|---|
| Completed plus independent observed rubric value | Retain that exact bounded value | Eligible only with every other requirement satisfied |
| Failed/TimedOut plus explicit frozen task-by-deadline failure rule and independent confirmation | Record the rule's fixed value, possibly zero; retain failure and all costs | May be a genuine observed outcome, never relabelled physical success |
| Failed/TimedOut without that independent observation | Pending or Censored, no numeric value | No PairedUnit |
| Observer unavailable, refusal, bad/currently revoked evidence, or missing original response | No guessed value | Retain original failure/pending state; no PairedUnit |
| Cancelled/Indeterminate/unknown execution completion | No guessed value | Pending/Indeterminate, no rerun |
| A scheduled arm was never started | NotStarted with its reason | No complete pair; no deletion from denominator |
| Required cost partially observed or unknown | Preserve measured partials and missing axes | IncompleteCost; no full-cost eligible unit |
| Identical retry | Return original bytes/receipt | Does not increment any count or risk |
| Changed retry, missing/extra task, repeated source alias, altered candidate | Reject the whole submitted batch | No success-subset statistic |

The frozen scheduler states whether the unstarted arm is still executed after the first arm's known failure. Default first profile is to execute both planned arms when current permissions and the original resource budget still allow it. Safety cancellation/currentness loss stops further execution and leaves NotStarted, not a replacement sample. No deadline extension or retry after inspecting outcomes.

Counts include all planned tasks, per-arm attempted/returned/failed/timedout/cancelled/indeterminate/not-started, Observer requests/returns/refusals, complete pairs, censored pairs, missing pairs and exact replays. A process return count is not a utility pass count.

## 5. One authoritative risk/prefix/execution owner

Use a new, explicitly versioned direct-paired successor module/profile. Preserve the existing five-file risk/prefix/reader profile and old archives unchanged. The successor uses the same real RiskLedger reservation and the same exact sequential_utility formula, not a reimplemented allocator or a new alpha domain.

It must retain the earlier invariants:

- one complete ordered stream per frozen trial;
- globally unique call/attempt/unit/source/outcome identities across all trials and terminal states in the same database;
- permanent aliases; a cluster rename does not produce a new source;
- same id with the same bytes recovers the original reservation/result; conflicting bytes reject;
- pending/sealed/failed tails block a fresh current success;
- no risk refund, new alpha, stream reset or fresh holdout release on replay;
- bounded count and worst-case receipt/payload reservation checked before irreversible work;
- BEGIN IMMEDIATE and actual original RiskLedger snapshot checks, with uncertain commit reported as Indeterminate;
- no implied cross-database/cross-host/cross-partition uniqueness.

### 5.1 State machine

REGISTERED → PREPARED → EXECUTION_CLAIMED → ORIGINAL_STORED → SEALED → FINISHED.

PENDING/INDETERMINATE preserve the same claim; FAILED is terminal and preserves all claims. STOPPED is allowed only from the existing complete idle boundary, not by discarding an unresolved attempt.

Prepare commits all task/source preclaims and byte reservations. ClaimExecution atomically marks the attempt as started before invoking any provider. Only the process that just committed the fresh transition receives a process-local one-use FreshPermit. An identical second call gets Existing/Pending and can only query/read the original. A Python object or JSON permit is not a hostile-client security boundary; only the trusted owner exposes this invocation path.

After ClaimExecution, the owner calls the fixed trusted host execution provider once for the complete planned batch. The provider really executes both arms, retains each phase's original status and partial costs, and uses the independent Observer. It must not accept arbitrary executable/signing configuration from task/model JSON.

The sole authoritative result is stored by this same successor owner before semantic comparison. Representable invalid responses are stored as original invalid responses and cannot be swapped for better ones. An over-bound or incompletely received response produces a retained failure/indeterminate record and no successful unit. There is no second independently authoritative Rust paired journal in the recommended first implementation.

The caller then runs the actual pinned Rust direct verifier/comparator over those original bytes. Only a valid complete pair is converted to one PairedUnit and sealed. Finish rechecks the same complete prefix, original bytes, actual current owner and source/trust authorization, then publishes the exact original diagnostic receipt.

### 5.2 Crashes and currentness

- Crash after risk reservation or Prepare: same identities remain reserved. The successor can proceed to a first ClaimExecution only if its authoritative state proves that transition has never occurred.
- Crash after ClaimExecution but before process start: Pending. Loss of progress is accepted; there is no second execution permit.
- Crash during either arm or Observer: query original execution/observation journals. Never restart either arm for this attempt.
- Original complete bytes present but fsync failed: the live handle is poisoned/indeterminate. Cold recovery may validate and re-sync the same exact file/database bytes under the established storage contract; it cannot call the provider again.
- Claim exists but original bytes are absent, including an empty replacement result: Pending/Indeterminate, not fresh.
- Semantic validation fails: raw original and failures remain; no replacement outcome or successful subset.
- Final current-owner/trust/source check fails after comparison: no current receipt; retain the completed historical computation without authority.
- Later revocation does not rewrite a historical original receipt, but prevents subsequent current use.

The final successful authoritative current read occurs after comparison and receipt construction; it is the currentness linearization point. A stale cache, caller-copied digest, or no-op CAS cannot substitute for this read. The host must use its actual source/lifecycle owner; an unavailable production owner is a real unresolved dependency, not an excuse to accept test configuration.

### 5.3 Relation to existing Rust recovery

The released original_result_* codec is for TemporalComparisonInputsV1 and stays unchanged. Do not encode paired outcomes as fake OpeRows to obtain its persistence.

Likewise, Rust CrossFoldPlanReceiptV1 requires real folds/predictions and its RiskPolicy counts ppm. The direct successor obtains execution and statistical reservation from the exact-rational owner. No synthetic CrossFold plan, ppm rounding or second holdout consumption is created. A future generic common storage helper would require a separate byte-compatibility review; this proposal does not require refactoring the already reviewed recovery code.

## 6. Full cost and statistical scope

Full cost means complete measurement for a named predeclared accounting scope, not a universal claim.

Preserve per phase and owner:
input/model loading, actual parent execution, actual candidate execution, independent observation, comparison/verification, result persistence, and any required GPU/I/O/network/token/remote charge. Retain training/editing/data-ingestion/storage/transport receipts separately as one-time or shared costs. Every axis is Measured(value, unit, exact scope, source receipt), NotApplicable(predeclared justified scope), or Unknown/Partial.

Any required unknown/partial cost prevents full-cost eligibility. wait4 CPU and wall prove only their owned-process scope. They do not measure GPU energy, remote service expense, all training, or other hosts. Do not subtract different measurement scopes to infer unobserved overhead. Do not divide a batch CPU number across tasks and call them independent cost samples.

The existing statistic uses candidate quality minus parent quality minus frozen marginal cost differences and minimum_gain. It is not automatically a lifetime profit test. The direct record retains shared and one-time costs even when they are outside that statistic. A separate predeclared charging/amortization contract must assign them once, with permanent cost-source tokens, before any lifetime-net-utility claim. Until then full_lifecycle_net_utility_established and reward authority stay false. This is a concrete open accounting gate, not a change to the previous diagnostic threshold.

The first valid statistical unit is the complete measured batch. Marginal task observations do not become multiple independent units when they share costs or correlated sources. The martingale's original conditional-null and predictable-process assumptions remain required. A signed batch and locally durable order do not prove statistical independence or prospective data origin. Repeated views/replays of one batch add no evidence.

## 7. Minimal implementation boundary

Recommended first patch sequence:

A. Direct evidence kernel in hepta-intelligence-eval:
- new direct_pair_types.rs: frozen plan, task/arm/status, observation, cost coverage and DENY_ALL readback;
- new direct_pair_verify.rs: complete task identity, exact artifact/input bindings, independent evidence/current validation, deterministic aggregation and missing/failure rules;
- a small direct_pair host/runner interface that takes only a fresh trusted-owner invocation and does not expose ProductQualification conversion;
- lib.rs exports only; new focused tests and actual two-process fixture;
- no edits to existing OPE/ProductRunner/LedgerWriter/agentd/adapter or crypto implementations.

B. Exact owner successor in tools/cell_learning:
- direct_pair_prefix.py: actual RiskLedger registration, permanent claims, Fresh/Existing distinction, original response and finish transitions;
- direct_pair_codec.py: bounded closed canonical request/result schema and actual source/binary pins;
- direct_pair_host.py: one actual composition that claims through B, runs the two configured arm commands/independent Observer, keeps complete phase receipts, calls A, and finishes the same prefix;
- test_direct_pair_prefix.py and a bounded research/cell_federation/direct_pair_utility control runner/protocol.

The host bridge must be concrete in the source freeze: use an existing host-owned activated trust/currentness interface, or add a bounded Rust helper that loads and verifies the existing host-owned signed trust distribution and configured source-currentness service. Its trusted configuration is outside model/task input. It must invoke the actual existing verifier, not merely accept a field saying verified=true. The source inventory must include that helper/reader/comparator implementation and every executable used.

A-only tests establish the evidence kernel, not a production risk/execution connection. B with a fixture verifier establishes local orchestration only. The complete source review must identify the actual selected owner/bridge before a production-capable claim. If the deployed independent Observer/source-currentness service is absent, preserve that blocker explicitly while validating the finite local test composition.

No alternate owner, new trust root, direct credit writer, source permission or reward transition is introduced. Proposed path names may be finalized during source freeze; responsibilities and refusal semantics must not change.

## 8. Validation and reporting

CONTROLS_PROPOSAL_V1.md fixes the proposed finite scenarios. Freeze exact source, fixture, command list, source/build closure and test count before execution; retain actual red/green/failure/skip results. Do not rerun old model/utility experiments or original cryptographic verifiers. Scoped fix/fmt follows the repository contract; no automatic test repetition afterward.

The completion claim is precise: direct actual pair evidence and local exactly-once admission/recovery under one trusted owner, conditional on configured independent observation and current authorization. It is not arbitrary external-effect exactly-once, cross-host consensus, independent real-user population evidence, foundation-model superiority, lifetime profit, or production activation.

## 9. This review's activity

Only immutable Git-byte exports, read-only source inspection, call searches and design artifacts. No repository source edits or test/model execution. No Git push or CI dispatch. The prior provider recovery source/evidence commits and their original tested_source_commit=null receipts remain untouched.
