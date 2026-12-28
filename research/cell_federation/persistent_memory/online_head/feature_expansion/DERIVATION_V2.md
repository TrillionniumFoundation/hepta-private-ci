# Memory feature expansion: exact migration and useful new capacity

Version 2 — 2026-12-28. Independent source-bound review clarified the epoch-transition identity rules and the observational novelty condition; Version 1 is retained unchanged. This note specifies a bounded extension of the actual HMCELL3 / MemoryCellRidgeStateV1 implementation at hepta-private-ci commit bb45a81a4fbf7d4f0c68ceac399a46956ace1440. Its mathematical claims concern the stated integer model and quadratic objective. Source-use authorization, serving adoption and independent useful-work evaluation remain separate owner operations.

## 1. Exact function-preserving embedding

Let q=4096, input dimension D, old hidden width H, output width K, and added hidden width r. An admissible input is x in the integer box [-q,q]^D. The existing first layer is the row-major matrix F of shape (D+1) by H, with the final row holding biases. The implementation computes

h_j(x) = clip_{[-q,q]}( floor((sum_i x_i F_ij + q F_Dj + q/2)/q) ).

Here floor is Euclidean integer division, including for negative values. This is the actual hard-tanh profile; it is not ReLU. With a(x)=(h_1(x),...,h_H(x),q), the raw output is a(x)^T W, where W has (H+1) by K integer words.

Choose additional first-layer columns Z_F of shape (D+1) by r. Form F+ by concatenating columns row by row. A flat append of the old serialized matrix is incorrect because the row stride changes from H to H+r. The expanded readout has the old H hidden rows, then r zero rows, then the original bias row. In symbols its implementation order is

W+ = [ W_hidden ; 0_{r by K} ; W_bias ].

**Proposition 1.** For every admissible input, the expanded artifact has exactly the same raw integer logits, decoded bits and clipped/padded port drive as the original artifact.

**Proof.** Each old hidden column uses precisely the same input words, coefficients, bias, integer rounding and clipping in both artifacts. Its activation is therefore identical. The additional activations multiply exact zero head words. The bias activation remains exactly q and multiplies its original head row. Every output sum is equal as an integer; hence threshold decoding and the identical clipping/padding rules are equal as well. The fixed dimension limits keep the sums inside the existing i64 range. No floating-point approximation is involved. ∎

Apply this construction separately to the fixed optimization anchor W0 and the supplied active head Wa. They can differ in their head words while sharing the same old feature map. A request must bind the actual active artifact digest and declared generation, then check that its old feature map equals the state's anchor feature map. The generation is a numerical binding, not an independently authenticated serving generation.

The original head_edit_bound deliberately rejects different hidden widths. This proposal does not weaken that check. After expansion, the padded active artifact and a trained candidate share the same expanded feature map and can use the original bound/finalizer. Adoption from the old-width artifact needs the explicit embedding relation above plus the real serving owner's contract.

Zero head words preserve function, not inference cost: the current backend still evaluates the added first-layer columns. That extra work must be measured and charged.

## 2. Exact sufficient-statistic migration

For the derivation, order the expanded feature vector as (a,z), where a includes the OLD bias and z contains only the r new activations. The actual implementation keeps bias last. The permutation maps old hidden indices j<H to j, old bias H to H+r, and new indices p+j to H+j, with p=H+1. Every matrix/vector comparison below must apply this permutation.

For active original observations (a_i,y_i,w_i), retain the existing objective

J_old(U) = sum_i w_i ||a_i^T U-y_i^T||_2^2 + lambda ||U-W0||_F^2,

with nonnegative integer weights, positive raw lambda and the existing raw Q12/Q24 scaling. Let

S = lambda I_p + sum_i w_i a_i a_i^T,
B = lambda W0 + sum_i w_i a_i y_i^T,
c = lambda ||W0||_F^2 + sum_i w_i ||y_i||_2^2.

The expanded anchor is (W0,0). With newly evaluated z_i, define

C = sum_i w_i a_i z_i^T,
T = lambda I_r + sum_i w_i z_i z_i^T,
B_z = sum_i w_i z_i y_i^T.

The complete new statistics, in derivation order, are

S+ = [[S,C],[C^T,T]],   B+ = [B;B_z],   c+ = c.

Thus the old block, old target moments and scalar constant must remain exactly equal after applying the bias permutation. This provides a useful internal consistency check on migration; it also detects inconsistent private source statistics before returning an expanded state.

Every active observation is re-evaluated through the actual expanded artifact's hidden_q12 function. The first implementation intentionally reuses that full function, including its old columns. It does not claim to obtain the new cross moments for free. Even zero-weight observations undergo their actual feature extraction and retain their identities. Removed observations retain tombstones and are not re-evaluated or resurrected.

The migration carries every original input, target, weight and source binding for active rows; all removed identities; the identity-capacity bound; the imported-shard history; and a monotonically increased revision. It changes the explicit feature epoch and anchor artifact binding. Encoder, preprocessor, target projection, objective, source scope, lambda and lifetime capacity stay fixed. Each active observation is admitted into the new numerical state so that its content_digest is recomputed with the new epoch_binding. Copying its old content_digest would be incorrect. An old-epoch shard cannot be merged into the new epoch.

Imported contribution-set digests also include the old epoch. Carrying these historical digests prevents erasing the original import record, but cannot reconstruct a new-epoch shard digest without its original membership. If A imported B before expansion and A+ and B+ are then independently expanded, merge(A+, B+) returns Overlap, not AlreadyMerged. This refusal preserves the no-double-counting invariant. A first disjoint merge performed within the new epoch still supports exact AlreadyMerged retries within that epoch. Cross-epoch import-retry equivalence is not supplied by this migration. Active observation retries in the new epoch remain exact, and removed identities remain permanently refused.

This in-process migration is a numerical proposal. Before evaluating retained source inputs again, a real caller must have current authority for those uses. Copying a source digest is not renewal of a grant. No constructor in this proposal creates a durable claim, resets the global statistical ledger or authorizes a previously revoked observation.

For H+r<=256, K<=16 and at most 4096 lifetime identities, the existing checked-i128 bounds continue to apply because the total feature width is still at most 257. At the maximum shape, packed S/B/c occupies 596256 bytes. This excludes stored rows, tombstones, temporary allocations and the simultaneously retained old state.

## 3. Block optimum and exact training-objective gain

All algebra in this section is over the reals. Because lambda>0, S and S+ are positive definite. Let

U* = S^{-1} B,
H_s = T-C^T S^{-1} C,
G = B_z-C^T U*.

**Proposition 2.** H_s is positive definite, H_s >= lambda I_r, and the unique expanded optimum is

V* = H_s^{-1} G,
U+* = U* - S^{-1} C V*.

Its objective improvement over the old real optimum embedded with V=0 is

J_old(U*) - J_new(U+*,V*) = tr(G^T H_s^{-1} G) >= 0,

with strict improvement exactly when G is nonzero.

**Proof.** For any v, the Schur quadratic is

v^T H_s v = min_u { u^T S u + 2u^T C v + v^T T v }
           = min_u { lambda(||u||^2+||v||^2)
                      + sum_i w_i (a_i^T u+z_i^T v)^2 }
           >= lambda ||v||^2.

This establishes the required positivity. Completing the square in U gives

J_new(U,V)
 = J_old(U*) + ||S^{1/2}(U-U*+S^{-1}CV)||_F^2
               + tr(V^T H_s V)-2 tr(G^T V).

Completing the remaining V square gives the claimed unique minimizer and objective difference. ∎

For a supplied active head Ua that is not the real optimum, the gap to the expanded real optimum is

J_old(Ua)-J_new(U+*,V*)
 = ||S^{1/2}(Ua-U*)||_F^2 + tr(G^T H_s^{-1}G).

This formula distinguishes unfinished optimization in the original features from the gain obtained by the augmented optimization. It is a statement about the fixed training objective, not held-out behavior.

No implementation should explicitly form a dense inverse merely because the formulas use inverse notation. With an already maintained factor of S, compute S^{-1}C by triangular solves, factor the r by r Schur matrix, solve for V*, and back-substitute. The incremental block algebra costs O(p^2 r + p r^2 + r^3 + p r K + r^2 K), in addition to any old-head solve and the actual new-feature/moment work. Forming cross moments costs O(n p r + n r^2 + n r K) once feature values are available.

The first bounded migration will reuse the existing fresh Cholesky proposal solver on the expanded state. It therefore retains its O((p+r)^3+(p+r)^2 K) solve cost. The Schur derivation identifies a later optimization, not a performance already implemented or measured.

## 4. Quantized candidates and original hard gates

The zero-padded active artifact is an exactly representable, function-preserving baseline. The real optimum need not round to the constrained integer optimum, and the unconstrained proposal can violate a preservation, movement, drift or representability limit. Therefore the existing integer finalizer and exact objective checks remain mandatory.

Let e be the rounding error from the unconstrained real optimum to a representable integer head. For nearest half-up rounding, every component has absolute error at most 1/2. With the positive-definite expanded statistics,

J_new(W*+e)-J_new(W*) = tr(e^T S+ e)
                    <= tr(S+) (p+r) K / 4.

The bound uses ||e||_F^2 <= (p+r)K/4 and lambda_max(S+)<=tr(S+). It concerns a representable rounded head and does not guarantee the hard guards. The original range test, including the asymmetric half-up boundary, must run before serialization.

The actual decision compares the complete integer objective to both the fixed expanded anchor and the supplied expanded active head under the existing minimum-improvement threshold. A refused candidate preserves the source state and active artifact. No smaller threshold, jitter term, relaxed hard constraint or unrecorded fallback is introduced by expansion.

A residual check in an f64 linear solve is not a rigorous forward-error guarantee for every admissible condition number. Exact i128 evaluation of the returned integer candidate remains the final objective check. The original solver may refuse a poorly conditioned case.

## 5. Positive objective gain is not feature novelty

A duplicated feature can reduce the regularization penalty without adding a new real-valued function direction. This is a concrete reason not to pay useful-work rewards or spawn permanent cells merely because the training objective decreases.

Consider q=4096, two observations x=+q and x=-q, targets y=+4q and y=-4q, unit weights and lambda=q^2. With one identity feature and a zero anchor, symmetry makes the bias zero. The old scalar objective is

J_old(u)/q^2 = 2(u-4)^2+u^2.

Its optimum is u*=8/3 with J_old*=32q^2/3. Add a second feature that is identically the first. The new objective is

J_dup(u,v)/q^2 = 2(u+v-4)^2+u^2+v^2.

Its optimum is u=v=8/5 with J_dup*=32q^2/5. The real-valued feature span is unchanged. The difference comes from splitting one functional coefficient across two separately penalized coordinates. With integer heads, the old proposal u=3 has objective 11q^2; the duplicated proposal (2,2) has objective 8q^2. Its output function is already representable by the old integer head u=4. This example does not rely on an output-range expansion.

A finite-data novelty diagnostic can instead inspect the new directions after weighted projection onto the old feature columns. Let A contain the old row features, Z the new ones, D_w=diag(w_i), and X=D_w^{1/2}A. Then

N = (D_w^{1/2}Z)^T (I-X X^+) (D_w^{1/2}Z)

is positive semidefinite, and N=0 exactly when every weighted new feature column lies in the old weighted column space on these observations. Here X^+ is the Moore-Penrose pseudoinverse. This is an algebraic characterization, not a proposed inverse-based production implementation.

N≠0 means at least one additional observed feature direction, while N≻0 means that all r appended directions are linearly independent modulo the old weighted column space. Either statement describes the observed feature geometry only. It does not establish novel behavior on unseen inputs, semantic usefulness, independent samples, or an acceptable inference-cost increase. Distinct first-layer bytes are an even weaker condition: hard-tanh clipping and finite input coverage can make different columns observationally redundant.

A practical growth decision therefore needs a fixed independent utility comparison and complete cost accounting in addition to numerical feasibility. The existing direct-pair utility and continuing risk-owner work must supply that separate decision boundary.

## 6. A complementary feature that removes an actual limitation

Use the same two inputs and signed targets, but start with an old hidden feature that is identically zero. The only useful old feature is the bias q. Its optimum is zero and its objective is 32q^2.

Append the true identity feature z(x)=x, implemented by a Q12 weight q and zero bias. The centered cross block is zero, the new Schur scalar is 3q^2 and G=8q^2. Proposition 2 gives the expanded optimum 8/3 and objective 32q^2/3. The integer head word 3 yields outputs +3q and -3q, data error 2q^2 and regularization 9q^2, for a total 11q^2.

The old constant-output model cannot distinguish the two inputs. The expanded model can. This finite example is suitable for testing the actual artifact/migration/proposal path. Its literal labels are a numerical control, not an independent downstream benchmark. The implementation must report the actual integer prediction and bit changes rather than substituting the real-valued optimum for its output.

A second control must retain the duplicate-feature example from Section 5. Reporting only the complementary example would leave the regularization-confounding failure mode untested.

## 7. Old aggregate statistics cannot reconstruct arbitrary new features

**Proposition 3.** In general, the old S/B/c and a description of a new deterministic feature are insufficient to determine its required new cross moments.

**Proof by two admissible data sets.** Take the old hidden feature to be zero, include the constant bias q, and use one unit-weight observation with target y=q. In data set L, the input is +q; in data set R, it is -q. The old feature vector is (0,q) in both cases. With the same anchor and lambda, S, B and c are identical.

Append z(x)=x. Then the new feature-target moment B_z is +q^2 for L and -q^2 for R. Its cross moment with the bias also changes sign. A function of the identical old aggregates and identical new-feature description would have to return the same result for both, so it cannot recover both correct expanded statistics. ∎

Consequently, feature growth needs retained authorized observations, retained sufficient cross-statistics for that already specified feature, or a new authorized evaluation by data holders. It cannot be advertised as a general zero-data transformation of old model weights. Network and verification costs of remotely obtained cross moments belong in the growth cost.

For distributed accumulation under one fixed expanded feature epoch, disjoint shards can sum their data statistics and include the anchor exactly once. If shard s stores its own anchored statistics, an m-shard merge subtracts (m-1) copies of the same anchor term. The current exact merge code does this pairwise. Overlapping observation identities, mismatched epochs and resurrected tombstones remain refusals. Merely matching dimensions does not establish common feature semantics.

## 8. Teacher disagreement, observation limits and scaling

Suppose two teachers produce different targets for the same observable input and the student is deterministic in that input. Any deterministic added features of that same input remain identical across the two observations. For weighted squared loss, the best common prediction is the weighted conditional mean; the residual weighted variance cannot be removed by adding such features.

For example, identical inputs with targets 4q and 8q have minimum unregularized data loss 8q^2. A deterministic feature expansion cannot make both exact. A richer observed context or an explicit task/teacher-conditioned policy can resolve some such aliases, but inventing unobserved teacher state cannot.

More users can provide more authorized samples and more computation. They do not by themselves guarantee independent samples, wider task coverage, new feature directions, better target quality or a larger representable model class. Under a fixed feature map, data accumulation estimates the same finite statistical problem. It can also change effective regularization relative to total sample weight, so comparisons must hold the intended objective convention fixed.

The current target width K<=16 is a bounded numeric Memory readout. It is not a generative language vocabulary or a multimodal decoder. A foundation model requires an actual shared representation, target/decoder contract, coverage and held-out transfer evidence in addition to this local update mechanism. HMI capture supplies only the visible input/output actually observed by its transport owner; it does not recover hidden prompts, private reasoning or missing environment state.

The ongoing capture, source-owner, learning-state, circuit and utility components provide concrete interfaces for that larger experiment. No cell-count or architecture-naming argument substitutes for measuring the resulting policy.

## 9. Implementation contract and finite validation

The proposed API is a pure, revision-checked expansion proposal on MemoryCellRidgeStateV1. It takes the actual active artifact, expected state epoch/revision, expected active digest/generation, a new nonzero epoch identifier and explicit bounded first-layer columns. It returns the expanded numerical state, exact padded active bytes and a receipt bound to all inputs and outputs.

The implementation must:
1. Reject stale or mismatched inputs, invalid dimensions and revision overflow before feature work.
2. Preserve old first-layer columns row by row and old head/bias rows under the exact permutation.
3. Construct and decode actual HMCELL3 anchor/active bytes.
4. Re-evaluate every active original row, including zero-weight rows, through the actual expanded hidden-feature implementation.
5. Carry every removed identity, identity-capacity bound and historical imported-shard digest without capacity reset. Recompute active content digests for the new epoch; reject cross-epoch old shards and overlapping independently expanded historical imports. Do not report those cross-epoch overlaps as exact-import no-ops.
6. Compare the permuted old S/B block and c to the original exact state.
7. Return a new state only after all recoverable checks succeed; never mutate the input state on failure.
8. Keep all existing hard guards, quantization rules and independent owner boundaries.

Finite controls will include exact zero embedding with nontrivial row stride; complementary and duplicate features; active-head versus anchor distinction; exact merge after identical expansion; tombstone, new-epoch observation retry and lifetime-capacity preservation; explicit Overlap for an independently re-expanded historical import; source-statistic mismatch; maximum shape with one actual observation; unchanged-source-on-failure; the two-data-set aggregate insufficiency example; and same-input contradictory targets. Algorithms, literals, thresholds, call budgets and commands will be frozen before execution. Their original outputs and any failures will be retained.

The first implementation does not maintain an incremental Cholesky factor, install an automatic topology-growth policy or change the fixed-query circuit owner's artifact. Those are concrete integration steps after the numerical mechanism and its costs have been verified.

## 10. Relation to current editing research

The literature check on 2026-12-28 supports three implementation choices without equating local editing to complete foundation-model training.

- RLSEdit formulates cumulative layer-wise editing with soft quadratic penalties and a Woodbury recursion whose update cost is independent of edit-history length. Its scope motivates separating our exact statistics from repeated fresh factorization.
- StableEdit combines running normalization and ridge updates; its algorithm explicitly extracts value gradients. Closed-form weight assignment therefore does not imply a gradient-free end-to-end pipeline.
- M-ORE uses a fixed low-rank edit subspace with module-specific statistics and recursive updates. The accessible author manuscript explicitly separates editor overhead from forward/backward work; its timing cannot be imported as a Hepta speed result.
- Guided-OPD studies multi-turn distribution shift and schedules teacher guidance during student rollouts. This motivates a separate on-policy or independently evaluated stage beyond passively captured trajectories.

Primary sources:

1. Wang et al., “Beyond Hard Writes and Rigid Preservation: Soft Recursive Least-Squares for Lifelong LLM Editing,” IJCAI 2026, https://ijcai.org/proceedings/2026/265 .
2. Ma et al., “More Edits, More Stable: Understanding the Lifelong Normalization in Sequential Model Editing,” ICML 2026, https://proceedings.mlr.press/v306/ma26f.html . Author full-text version used for algorithm inspection: https://arxiv.org/html/2605.11836v1 .
3. Li et al., “Modality-Decoupled Online Recursive Editing,” ICML 2026, https://proceedings.mlr.press/v306/li26ji.html . The accessible author-hosted manuscript at https://fangmingliu.github.io/files/icml26-mllm.pdf is a reviewer-version text; method/cost observations from it are version-qualified.
4. Li et al., “On-Policy Distillation with Curriculum Turn-level Guidance for Multi-turn Agents,” EMNLP 2026, https://aclanthology.org/2026.emnlp-main.1424/ .

Local source anchors: codex-rs/hepta-neuron/src/memory_model.rs; memory_ridge.rs; memory_ridge_stats.rs; memory_ridge_lifecycle.rs; memory_ridge_solve.rs; memory_ridge_proposal.rs; and research/cell_federation/persistent_memory/online_head/DERIVATION_V2.md. The block optimization identities are derived above for the explicit local objective; no empirical Hepta speed or foundation-model result is inferred from the external papers.

## Version 2 implementation cost clarification

The first concrete migration deliberately rebuilds the complete expanded exact statistics through the existing observe operation for every active row. This requires O(n (p+r)^2 + n (p+r) K) statistics work, in addition to actual first-layer extraction, and retains both source and proposed states during construction. The O(n p r + n r^2 + n r K) cross-block update described above is an available algebraic optimization, not the implementation's measured complexity. The candidate solver still computes a fresh full Cholesky factor. No incremental-factor timing advantage is claimed for this first implementation.
