# Anchored online Memory head learner — implementation design V1

## Scope and exact profile

Basis: Git 67aebcdc8300406e83e1b92b2adf5bbe967e4d65, work/memory-ridge-20261228-f83, /Users/qianqi/hepta-f83-continuation-20261227/work-memory-ridge. The previous 96-invocation comparison remains immutable. No ridge model, solver or control has run. The mathematical basis is the reviewed ONLINE_HEAD_FEDERATION_DERIVATION_V2.md, planned under research/cell_federation/persistent_memory/online_head/.

For q=4096, the actual Memory hidden_q12 validates original input and returns a=(h_q12,q). Signed-i16 head words Z produce actual raw Q24 output a^T Z. Soft observations supply original input_q12, explicit raw-Q24 targets, a u16 weight, an owner-approved original observation identity, original source-binding digest and expected epoch. They do not supply trusted hidden features. The existing actual feature extractor computes those.

The profile is D<=512, 1<=H<=256, p=H+1<=257, 1<=K<=16; lifetime identity capacity in 1..=4096; 0<=w<2^16; |target|<=2^38; integer lambda in 1..=2^48. Actual inputs remain in [-4096,4096]. Larger otherwise-valid Memory shapes return UnsupportedShape. Capacity maxima are not experiment invocation counts.

The immutable epoch binds complete anchor bytes/digest, dimensions, Q12 and drive profiles, encoder/preprocessor/target-projection/objective/source-scope digests, epoch identity, lambda and capacity. Nonzero declared digests bind content but do not authenticate it. The fixed anchor W0 never follows a newly served head. lambda_raw=q² lambda_normalized when converting the old normalized objective.

Private checked-i128 statistics are S=lambda I+sum w aa^T, B=lambda W0+sum w ay^T and C=lambda||W0||²+sum w||y||². S is column-packed upper-triangular at j(j+1)/2+i for i<=j; B is feature-major/output-minor. Maximum numerical storage is 596256 bytes. Original records, cached hidden values, anchor, metadata, copied buffers and solve workspace are additional. Every add/multiply/subtract is checked even within the proved envelope; no saturation occurs.

## Identity lifecycle and strict shard merge

The first API is a private-field synchronous owned value, mutated through &mut self plus expected revision. It does not trust arbitrary externally supplied matrices or hidden features. Read-only statistics copies cannot overwrite state.

Admission validates revision, epoch, shapes/ranges, original identity and lifetime capacity. Exact active-record retry is idempotent. Changed input/target/weight/source binding under the same identity is IdentityConflict. Tombstoned identity is RemovedIdentity, including original-byte replay. Genuine distinct events may share or contradict hidden features; they are not deduplicated by features alone.

A new observation gets one actual feature extraction. Zero-weight observations are still validated, feature-bound, retained and charged for actual work. Capacity includes active, zero-weight and removed identities. All recoverable checks and complete updated numerical arrays are prepared before publishing record/statistics/revision; no callback runs after partial mutation. Typed failures leave state unchanged. This is in-process transactional publication, not filesystem or cross-store durability.

Removal subtracts the exact retained active contribution, drops its active payload and retains a tombstone. Repeating removal is idempotent; missing identity refuses. Capacity is not reclaimed. V1 does not replace retired identities with new revisions; that requires an explicit new epoch/source review.

Merge V1 is strict disjoint union plus exact whole-shard replay. Both typed states must have identical descriptor and anchor bytes. An incoming active identity locally tombstoned is rejected before replay handling. Exact already-imported snapshot replay is idempotent only when it cannot resurrect a removed identity. Every other identity intersection returns OverlappingSamples; conflicting removal information requires an explicit authoritative removal operation.

A disjoint union must fit lifetime capacity. It combines S_left+S_right-lambda I, B_left+B_right-lambda W0 and C_left+C_right-lambda||W0||² with checked arithmetic before publication. Empty incoming histories refuse, so every accepted new import adds at least one bounded lifetime identity. Canonical contribution-set identity is separate from mutation revision/import history. Sequential admission and a disjoint merge must yield identical numerical statistics and canonical record sets, not necessarily the same mutation revision.

## Source authority and active model

Visible text/actions are not private logits or private reasoning. A target-projection profile must identify original observable sources and semantics; imitation targets remain distinct from independent outcomes. This numeric API cannot validate their upstream meaning.

The caller must use actual CognitiveStore read_shared_experience/revalidate_shared_experience grants with the correct Replay/parameter purpose and original receipt. A genuine owner must coordinate source-use checks/guards across features, statistics, proposals and adoption. MemoryCellModelPortV1 and JSON current=true provide no such lease or authority. Original event identity must come from an admitted namespace; choosing a fresh hash does not create a new user event.

The immutable feature/anchor epoch is separate from the solve request's expected active artifact/serving version. Active dimensions and complete first-layer bytes must match the anchor. A numeric proposal does not certify current serving authority; adoption remains an existing-owner current-source/CAS operation.

Statistical removal is fixed-dependency recomputation, not unconditional unlearning. Dependencies in the anchor, encoder, label mapping or teacher require their own rebuilding. A new epoch cannot reopen provider work or useful-work credit.

## Solve and exact represented acceptance

V1 keeps exact statistics authoritative and performs a fresh deterministic binary64 Cholesky solve, O(p³+p²K). It does not maintain an inverse or claim the O(p²) RLS solve cost. The centered RHS B-SW0 is computed in checked exact integers before conversion. Any common power-of-two solve scaling is declared and recorded. Nonpositive/nonfinite pivots or values refuse; there is no adaptive jitter, changed lambda, fallback optimizer or numerical retry.

After forming the actual float head W_hat=W0+Delta in word units, a fixed diagnostic checks max |(S W_hat-B)_jk|/(1+|B_jk|+sum_l |S_jl W_hat_lk|), rejecting above 1e-10 or on nonfinite intermediates. It is diagnostic-only, not an interval certificate or rigorous forward-error bound. Reports must not substitute it into the mathematical exact-residual bound. Exact integer objective and real represented-artifact gates are the acceptance facts.

Soft observations do not become old exact-row constraints. A separate nonempty hard guard set has at most 512 rows and retains MemoryCellEditRequestV1 semantics: PreserveLogits is exact; replacements retain their actual-logit target range and declared integer tolerance. No original label is clipped, and the old public exact compiler/profile is not widened.

The ridge bridge reuses actual hard-guard preparation, original hidden/readout helpers, exact half-threshold word quantization, represented L2 checking, full artifact serialization/decode, complete first-layer identity, full-head integer drift and hard integer row checks. It also checks pre-quantization parameter movement with the existing finite/norm semantics. It never fabricates a QR certificate or calls the QR exact-row residual validator on noisy training rows.

For an actual candidate Z, evaluate J(Z)=tr(Z^T S Z)-2tr(Z^T B)+C with checked i128. Evaluate the same exact objective for the original anchor and supplied active head; report separate data loss and anchor penalty. Equal active bytes return NoUpdate. A changed candidate must meet the request's declared nonnegative integer minimum objective improvement against the active head, J(Z)<=J(W0), and every hard/operational gate. Reduced in-sample loss cannot override preservation, task failure, expiry or stale active version.

The result is a complete immutable candidate with epoch/dataset/request/active bindings and actual diagnostic, exact objectives and native gate receipts. It is neither adoption nor independent utility. Quantization or a better prior active head may cause refusal; no line search or target adjustment is added to force acceptance.

## Costs, controls and source review

Admission charges original validation, actual O(DH) features, ordered identity lookup, O(p²+pK) contribution work, staging/copies, digest framing and publication. Zero-weight/refused work is retained. Merge charges full identity intersection, bounded history copies and numerical combination. Removal charges actual subtraction/tombstone work. Fresh solve, diagnostics, hard-guard feature work, integer serialization/decode, exact loss, native checks and result publication all count. A clean-reconstruction control is a separate invocation.

Phase wall times are not CPU. Complete-owned-command CPU, numerical storage, payload/copies and actual serialized bytes are recorded separately from RSS. Optional remote authentication/reconstruction is not silently included in this typed in-memory API's cost.

Before any build, test or model invocation, freeze actual source, literal cases, commands, order, finite call counts and retry policy. Required behavioral controls are: actual Memory extraction with conflicting soft labels and lower exact objective; original-identity retry/conflict; zero-weight capacity and rollback; sequential/disjoint union with one anchor; snapshot replay and overlap/source mismatch; removal/clean reconstruction, tombstones and capacity; changed first layer/encoder/target profile and stale revision; malformed range/state refusal; nonfinite/unresolved solve; half-grid/range/movement/drift refusal; improved training objective refused by a hard task/preserve guard; and actual NoUpdate.

Control fixtures remain explicitly synthetic and non-authorizing. Capacity 4096 does not authorize 4096 executions. All refusals and collector failures remain results. Source will be split into <=800-line logical commits for state/statistics, lifecycle/merge, solver/native bridge and controls, with complex blocks preferably <500 lines. Independent source/protocol review precedes numerical execution; then scoped just test/fix/fmt, with no test rerun after fix/fmt.

A remote shard protocol, durable cross-process owner, real observation-to-target/Replay ingress, independent evaluator and serving handoff remain explicit integrations. Root is implementing genuine HmiRequests visible-event capture separately. This numeric module will not bypass those dependencies with an authority-looking field.
