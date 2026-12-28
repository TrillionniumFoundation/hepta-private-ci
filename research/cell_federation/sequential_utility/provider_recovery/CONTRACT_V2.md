# Product provider original-result recovery: implementation contract V2

Status: revised contract after independent design review; reversible implementation is being prepared, no build or control has run. V1 and its original readset remain immutable. Base: `2eed190439b668456728b766e02df526e4990668`. Owned checkout: /Users/qianqi/hepta-f83-continuation-20261227/work-provider-recovery. The frozen Python prefix source, its 16 controls and original warnings are separate and unchanged.

## 1. Exact gap and chosen scope

The actual `ProductEvaluationRunnerV1::evaluate_temporal_comparison` validates the plan and provider manifest, calls the authoritative holdout owner's `consume`, calls `FinalHoldoutProviderV1::release_after_consumption`, then fits the fixed training-only nuisance models and derives the comparison receipt. The artifact overload supplies the immutable ordered policy payloads through `BoundProvider`. Neither provider trait currently offers durable original-result recovery.

The generic holdout store accepts an exact-plan no-op CAS. The opt-in `BudgetedFinalHoldoutCasStoreV1` deliberately refuses that CAS, protecting risk allocation and one release. Therefore a recovery path must read the original consumption rather than call `consume` again. Its existence must not weaken the budgeted store or silently give the old API new semantics.

This implementation adds an opt-in, concrete local original-result owner and directly wires it into new methods on the actual ProductEvaluationRunner, including its artifact overload. One authorized regular file retains one frozen request, at most one durable claim and at most one complete original provider response. The existing holdout owner remains authoritative for consumption. The new file cannot allocate alpha, manufacture a consumed plan, authorize a provider call from historical data, qualify, adopt or reward.

This is a fail-closed original-observation handoff. It deliberately sacrifices automatic recovery of work whose original result was never durably retained. It does not promise exactly-once arbitrary external side effects, cross-host consensus, truthful source records or power-loss behavior beyond the declared host storage contract.

## 2. Proposed minimal public surfaces

Names may receive mechanical Rust style changes before source freeze; the behavioral contract below is fixed.

| Surface | Purpose |
| --- | --- |
| `ProductOriginalResultPolicyV1` | Validated, immutable provider-owner ID and declared execution-policy/adapter-profile digest. These are host declarations, not execution attestations. |
| `ProductOriginalResultBindingV1` | Private-field request binding produced by the actual runner from the frozen product plan, both complete canonical temporal plans, policy, and its actual holdout namespace. |
| `ProductEvaluationRunnerV1::original_result_binding_v1(...)` | Derive and validate that binding without consuming or invoking a provider. |
| `LockedFileProductOriginalResultV1::{create,recover}` | Own the authorized file and existing process-aware OS lock. Creation requires empty storage. Recovery validates the exact binding, complete framed history and optional independently retained minimum anchor, then successfully syncs that same original file before accepting it. |
| `ProductEvaluationRunnerV1::evaluate_temporal_comparison_recoverable_v1(..., original: &mut LockedFileProductOriginalResultV1)` | Fresh consumption/claim/call/retention, or recovery from the exact original bytes, followed by the existing deterministic comparison code. |
| `ProductEvaluationRunnerV1::evaluate_artifact_temporal_comparison_recoverable_v1(...)` | The same path after checking the actual supplied artifact pair against the already frozen identities. It reuses the existing BoundProvider identity checks. |
| `read_original(...)` on the result owner | Read complete retained original inputs and identity only. It has no provider reference, evaluation callback or fresh-execution permit. |
| `ProductOriginalReadbackV1` and `ProductOriginalResultIdentityV1` | Exact request, original consumption references and complete original-input/frame identities, encoded size and DENY_ALL. The full `ProductRecoverableTemporalReceiptV1` separately labels Recorded/Recovered and contains the normal temporal receipt. |
| `ProductRecoverableEvaluationErrorV1` | Wrap existing ProductEvaluationError and new storage/Pending/Indeterminate failures without changing the old public error enum's variants. |

The new evaluation method returns the original `ProductTemporalEvaluationReceiptV1` together with the original-result readback. Its normal qualification path remains `qualify_and_persist`; the added readback is not a qualification receipt. All existing signatures, grants and policy thresholds are preserved.

The request identity binds all of: actual holdout namespace; complete frozen product-plan integrity identity (including metric roles and sources); complete candidate/baseline temporal canonical digests; final-holdout manifest; declared provider-owner and execution policy; and the fixed new storage/codec profile. The artifact path already binds ordered payload digests, generation, size, runtime and adapter semantics through the estimand. Mutable policy names or result-file names cannot be used to obtain a new execution for an already consumed plan.

Claim/seal mutation methods are crate-private. A user cannot submit a public `FinalHoldoutJournalReceiptV1` or a caller-constructed Fresh flag to obtain execution permission. Only the runner's just-completed authoritative consumption branch can call the fresh claim method.

## 3. Actual caller ordering

Both new overloads use the same ordered algorithm.

1. Validate the product plan's integrity, both complete temporal canonical digests, the exact result-file binding and artifact identities when applicable. No mutation or provider call occurs on a binding failure.
2. Read current authoritative holdout state using a new crate-private method on `FencedFinalHoldoutOwnerV1`, available only for the explicit `FinalHoldoutCurrentStoreV1` capability. Verify current binding, fence, non-poisoned state and complete journal equality/replay; compare the entire retained CrossFoldPlanReceipt, not only its digest or plan name.
3. If the exact plan is already consumed, do not invoke any provider method and do not perform a new CAS. Recover only the matching complete original-result frame. Missing claim, missing result, conflicting identity, partial frame, failed durability or unreadable storage yields Pending/Indeterminate or a binding/corruption refusal. There is no fallback to release, execute, repair the file to empty, replace the request or start a second stream.
4. If the plan is absent, require the result owner to be empty for this frozen request. Only this branch obtains `manifest_digest` and compares it with the frozen final-holdout manifest. It calls the existing authoritative `consume` once. The returned receipt must be a new Recorded transition.
5. Persist the claim frame and complete `sync_all` before entering `release_after_consumption`. A failed or uncertain claim write never yields a permit. A claim recovered after a lost response is an existing claim, never a fresh permit.
6. Invoke the existing provider exactly once in this fresh branch. The artifact route still passes the original immutable artifact slices and uses its existing response-identity check. A provider error leaves the claim spent and yields a pending/indeterminate diagnostic. It does not erase the claim or authorize a retry.
7. Encode the complete returned inputs, append the original-result frame, and sync it before returning those inputs for comparison. Store representable original results before the semantic estimator checks, so a rejected cohort/outcome cannot be silently replaced by a later response. A result exceeding the frozen retention bound leaves the claim unresolved; there is no truncation or synthesized completion.
8. Use the same original consumed receipt and the shared existing deterministic comparison implementation, then finish constructing both the temporal receipt and the original-result wrapper. Do not normalize the original consumption into a new IdempotentReplay receipt or substitute the current journal head. The original head at that consumption is its record digest, so later unrelated journal appends do not change the original consumed identity. Equality of the recomputed statistic remains conditional as specified in section 6.
9. Only after comparison and receipt construction, revalidate the actual holdout fence/state and exact original consumption with a final authoritative current read. Apply this ordering to fresh and recovered branches. If takeover occurred before that read, do not expose successful old-owner evaluation. The last successful authoritative read is this return's currentness linearization point; a later takeover does not retroactively alter the historical result or imply perpetual eligibility. Qualification/publication/source grants retain their own later checks. The original result remains retained for the current owner; this read cannot cancel an arbitrary in-flight external effect.

Every `load_current` on the new capability must be an authoritative linearizable read of the same namespace on which CAS linearizes. An eventual/stale snapshot cannot implement it. The locked-file backend delegates only because its lifetime cooperative OS lock excludes another participating writer and its normal load checks process, poison and file length. The budget wrapper forwards to the inner strong-read method and validates the unchanged accounting rules. No no-op CAS is introduced.

The readonly consumption helper must fail on stale/poisoned owners and recheck the actual store. It reconstructs the original Recorded receipt from the validated retained record: original sequence, record digest, original use receipt, original head, DENY_ALL. A new fence takeover preserving history may recover that original semantic record; it does not rewrite it.

The new methods are actual ProductRunner entry points, not standalone owner demonstrations. The fresh path crosses the existing real `release_after_consumption` call; the recovery path reaches the same comparison helper using retained bytes. The old entry points remain explicitly outside this opt-in recovery guarantee and retain their previous behavior.

## 4. State machine and failure table

The file has three valid logical states: Empty, Claimed, Complete. There is no reset/delete/refund/replace operation. The authoritative holdout journal adds the independent Unconsumed/Consumed state.

| Holdout state | Result state | Allowed action |
| --- | --- | --- |
| Unconsumed | Empty, matching binding | Existing preflight, consume, then fresh durable claim |
| Consumed by this call | New claim sync confirmed | One provider invocation using this live branch only |
| Consumed | Claimed, no complete result | Pending/Indeterminate; read-only reconciliation only |
| Consumed | Complete, exact original identity | Read original bytes; no provider invocation or new risk spend |
| Consumed | Empty/missing result owner | Pending/Indeterminate; never reinterpret old consumption as fresh |
| Unconsumed | Claimed/Complete | Inconsistent owner relation; refuse |
| Any | Wrong binding, malformed/torn/trailing data, minimum-anchor mismatch | Refuse; preserve original bytes |
| Any | Stale/poisoned holdout owner or uncertain storage commit | Refuse/Indeterminate; require explicit cold recovery |

Two gaps are intentionally retained. If the process dies after consuming but before claiming, later execution is refused. If it dies after claiming but before retaining a complete result, later execution is also refused. A claimed invocation may have performed no work, partial work or a completed external effect; absence of a local result cannot distinguish these.

A complete frame written before a sync failure or lost reply poisons the current handle; it cannot return success or retry the provider. Cold recovery may validate the existing exact bytes, claim/result linkage, schema and minimum anchor and then perform a new successful sync_all on that same original file. A second sync error remains Indeterminate. This is recovery of original bytes, never a renewed claim, and the host retains the original failure receipt. Actual consumed-plan verification still occurs through the ProductRunner authoritative read before returning evaluation success.

A complete result after a lost caller response is recoverable under those conditions. Repeated reads reproduce the same encoded original-input identity. Provider Unavailable/Rejected does not prove that no external side effect occurred and must not turn the owner back to Empty.

## 5. Concrete file and input format

Reuse the current `HoldoutFileLock`, including inode/process ownership checks and fork behavior; do not modify that implementation. The result owner takes the exclusive lock for its lifetime. Cooperating callers acquire holdout ownership before result ownership. Try-lock failure is Busy, not permission to use another file or namespace.

The new versioned format is separate from all existing holdout files:

- fixed magic/profile and immutable request binding;
- at most one length-bounded claim frame containing the consumed-record identity, original sequence/use identity, execution-request identity and observed issue fence/anchor;
- at most one length-bounded original-input frame bound to that claim;
- each frame has a length and existing Digest32 byte-integrity check;
- parser requires exact EOF, correct order and exact identities; unknown tags, duplicates and partial trailing frames fail closed;
- write/flush/sync uncertainty poisons the handle. No tail truncation or automatic rewrite is permitted.

Use only existing types and std file I/O; no new Rust dependency or serialization framework is planned. Digest32 is used as the existing content-identity API; no cryptographic implementation or algorithm is changed.

Proposed finite storage envelope: one result body at most 32 MiB, header plus claim/frame overhead at most 4 KiB, total file at most 32 MiB + 4 KiB. A single frozen request owns one file; this is not a multi-plan allocator. Encoding and decoding check lengths before allocating, writing or multiplying sizes. The hard byte cap and input-count caps apply jointly.

The owner-local deterministic codec covers every field of `TemporalComparisonInputsV1`, in its returned vector order:

- training decisions, principal/episode/window/action identities, exact Q32 outcome, observed time and evidence digest;
- label-free target identities, decision times and every action ID;
- both complete observation arrays, including chosen action, complete-candidate flag, every action's behavior/evaluation probabilities and supplied prediction, optional finalized outcome, observed time and both evidence digests;
- decision-to-cluster assignments;
- complete snapshot and future-window IDs.

Use the existing integer widths and exact tags, validated StableId lengths and complete bounded slices. Do not drop fields the estimator currently ignores, sort away original ordering, change absent outcomes to zero, average rows, synthesize sources or add timestamps. The storage codec is owner-local; no cross-language wire interoperability or source-authentication claim follows.

Counts must be no looser than the actual applicable evaluation bounds: training 100,000; held-out rows 16,384; per-target/per-observation actions 128; aggregate target action cells 262,144; candidate and baseline action cells each no more than 262,144. Snapshot/future-ID collections receive explicit finite retention caps (100,000 each) under the byte envelope. These are storage/admission ceilings for the new opt-in API, not relaxed statistical thresholds. Rejecting an oversized response after claim leaves pending state and cannot permit a replacement observation.

## 6. What recovery recomputes and what it does not

`read_original` is strictly a file read/verification/decoding operation. It does not call a provider, fit a nuisance model, run inference or derive a fresh statistic.

The new full ProductRunner evaluation method may, after retrieving those same retained inputs, replay the existing pure training-only tabular fit and deterministic estimator. Exact original inputs and original consumed-record identity are the persistence guarantee under the declared storage/owner assumptions. Equality of the recomputed sealed temporal receipt additionally requires the same actual comparator implementation, configuration and numerical semantics. This source-bound finite experiment verifies that condition; a declared host profile digest is not evidence of installed code. A changed estimator or cross-version migration must not reuse the old statistical-result identity and remains a separate explicit gate. This recomputation is not a second observation or alpha allocation. It still consumes CPU and must not be described as a cached zero-cost result. No runtime artifact training, policy inference, external tools, new holdout release or source polling occurs in the recovery branch.

The V1 file does not serialize a terminal signed qualification or publication acknowledgment. Final qualification/publication remain the original independent owners. The new readback binds the original provider data to the actual comparison invocation; migration of every consumer to require this new provenance and durable recovery of final publication are separate gates.

The outcome table, samples and costs in finite fixtures are synthetic. This change adds no measured full-cost envelope and cannot turn synthetic outcomes into useful-work evidence.

## 7. Grants, provenance and authority

All data files stay in the private authorized evidence/storage scope. Host code must supply authorized regular files, enforce the existing source-use and retention policies before retained-result access, persist containing-directory entries and retain minimum anchors independently. Reopening a local file alone does not prove that source grants are still valid. No new digest-shaped caller assertion substitutes for that grant owner.

This change does not alter source-grant evaluators, signed admission, generator/evaluator/observer separation, family-alpha ppm, Python rational alpha, stopping rules, temporal gates, or final-use owners. It does not convert the Python risk plan into the Rust budget policy. The existing `BudgetedFinalHoldoutCasStoreV1` CAS/risk admission remains unchanged and rejects repeated consume; the only addition is the explicit stronger read forwarding path.

The local file cannot solve cross-filesystem aliases, hostile rollback, cross-host partition consensus, truthful provider behavior, original source independence or hidden-before-exposure provenance. A copy of a completed result is the same historical observation, not a new trial. The later Python/native stream bridge must retain source-token deduplication; it is not wired by this change.

All result, evaluation, qualification and evidence readbacks retain DENY_ALL. No live selector, runtime adoption, production workflow or reward path is activated.

## 8. Implementation footprint and validation gate

The scoped modules are `original_inputs_codec.rs`, `original_result_types.rs`, `original_result_frames.rs`, `original_result_file.rs`, `fenced_holdout_original.rs`, `product_comparison.rs`, `product_original_result.rs` and dedicated sibling controls. Small changes will expose crate-private readonly consumption and shared plan/comparison helpers; both original and new ProductRunner routes use the same comparison logic. The artifact adapter receives a new overload with existing byte-identity checks.

Avoid growing the approximately thousand-line product_runner module with new standalone logic. Extract its current post-release comparison block into a small shared module if necessary, preserving its order and exact behavior. No existing hash domains, historical file encodings, crate dependencies, source-grant implementation or crypto implementation should change.

After design review, implement in independently reviewable stages, targeting fewer than 500 changed source lines per complex stage and fewer than 800 for the fixture/test stage. Freeze the complete actual patch, fixture, exact commands and source/build identity before running controls. Do not claim those sizes or any pass count before the actual diff and execution.

The finite cases and expected observations are registered separately in CONTROLS_V2.json. They exercise actual ProductRunner, the concrete locked-file holdout/risk wrapper, actual new result files, real independent processes and genuine sync/exit boundaries. Scoped crate validation uses `just test -p codex-hepta-intelligence-eval`; any isolated leaf build must bind its complete source/dependency manifest and may not masquerade as the full workspace. After the agreed tests, run scoped `just fix -p codex-hepta-intelligence-eval` and `just fmt`, retaining actual changes without a test rerun. No model/campaign/native experiment or workflow dispatch is part of this design stage.

## 9. Independent review, CPU scopes and explicit fault labels

The V1 independent review is retained at ROOT/evidence/provider-recovery-independent-runtime-review-v1/INDEPENDENT_DESIGN_REVIEW_V1.md, 26,708 bytes, SHA a56de1958c77b96c9b5ab9c57e983f538e33416b0230d9e7d134c445435d6400. Its R1 strong-read and R2 post-comparison final-read requirements are incorporated above. That report is design/existing-source review, not acceptance of a later implementation.

Record separate whole owned invocations for (a) cold original read/verification/decode without evaluator construction and (b) same-original-input full comparison. Each includes its actual process startup, file reads, decode and any actual comparison. Record CPU and wall from real process ownership; do not subtract invocations to invent pure comparator CPU, split one batch into independent units, or label wall time CPU. Synthetic provider fixture work is not a measured native-inference/training envelope.

Controls distinguish genuine subprocess exit/lost-ack boundaries from deterministic injected IO-return failures. A test-only assertion of a sync error after actual complete frame writes is labeled an injected returned error, not an observed physical filesystem or power failure. It must exercise the same production append-completion/poison path; there is no production environment variable or runtime fault switch. Cold recovery subsequently performs the real file sync. No power-loss guarantee follows from process exits.

The final implementation/fixture/command freeze is a separate required artifact. All current source remains uncompiled and untested until that complete freeze is reviewed.
