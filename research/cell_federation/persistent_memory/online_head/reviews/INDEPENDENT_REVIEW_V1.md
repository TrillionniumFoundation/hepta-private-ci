# Independent review: exact online head statistics and federation

## Review disposition

I read the complete 24,769-byte ONLINE_HEAD_FEDERATION_DERIVATION_V1.md, SHA-256 ad53aea6d9e3ad841ef0ca01e3c676caec1546a2a9d1c79dfc1d1a5d102f31a1, including its final project references, and checked its stated algebra against the actual Memory implementation. No new model, solver, training control or numerical experiment was executed for this review.

There is no blocking error in the stated SPD/unique-minimizer proof, rank-one update, anchor-once disjoint merge, checked-i128 envelope, quantization bounds, conflict lower bound, feature-growth information counterexample or conditional removal equivalence. The 596,256-byte figure correctly describes only the packed numerical statistics. It is not a complete owner, dataset or transport footprint.

One project reference needs correction. The proposed implementation also needs to keep soft training observations separate from the older exact-row compiler's constraints. These are detailed below; neither requires changing or rerunning the frozen 96-invocation comparison.

## 1. Units and objective

The actual Memory artifact computes hidden values in [-4096,4096] and appends bias 4096. Its head stores signed 16-bit words in feature-major, then output-major order. Its raw integer output is a^T Z without a final division. The native implementation therefore matches the new derivation's a in raw Q12 coordinates, Z in head-word units and y in raw Q24 output units.

The old comparison used a/q, Z/q and y/q². A useful explicit conversion is:

J_normalized(Z/q) = sum_i w_i ||(a_i/q)^T (Z/q) - y_i/q²||² + lambda_normalized ||Z/q - W0/q||².

Multiplying by q^4 gives the raw objective with lambda_raw = q² lambda_normalized. Keeping the same numerical lambda while changing units would change the problem. The derivation already warns that lambda must be converted; this equation can be carried into the implementation profile to prevent ambiguity.

The previous C04 residual remains in normalized floating output units. No comparison result or integer prediction is altered by this unit conversion.

The target source distinction is appropriate: visible text/action is not an external model's private logit vector or internal reasoning. A pinned target projection may be defined, but its actual observation, purpose and output semantics must remain independently identifiable.

## 2. SPD, unique solution and completion of the square

For lambda > 0 and w_i >= 0,

v^T S v = lambda ||v||² + sum_i w_i (a_i^T v)² >= lambda ||v||²,

so S is SPD even for empty data, zero-weight rows, repeated features, contradictory labels or a rank-deficient data matrix. The unique continuous minimizer solves SW*=B, and expansion around that solution cancels the linear term:

J(W)-J(W*) = tr((W-W*)^T S (W-W*)).

This is a continuous statement in head-word units. Integer feasibility, trust-region acceptance and independent usefulness do not follow. The document correctly distinguishes them.

The scalar-conflict lower bound requires positive weights for both records, as stated. Its weighted-mean derivation is correct. Adding the anchor cannot lower that data-loss lower bound. With a bias-bearing feature row a != 0, arbitrary scalar t = a^T W is attainable over unconstrained real W; under integer or operational constraints the minimum can only be larger.

## 3. RLS update

Writing v = Pa and d = 1 + w a^T Pa, P SPD and w >= 0 imply d >= 1. Direct multiplication verifies

P' = P - (w/d) vv^T,

and expansion of P'(B + way^T) yields

W' = W + (w/d) v (y^T - a^T W).

The orientation is consistent for W in R^(p x K). The zero-weight case leaves the numerical statistics and optimum unchanged while the record's identity may still occupy capacity. That distinction belongs in the implementation receipt.

The O(p²+pK) rank-one arithmetic claim is valid when the needed factor/inverse is maintained. It must not be assigned to a fresh dense Cholesky solve after every batch: fresh factorization costs O(p³), followed by O(p²K) solves, in addition to statistics construction and all lifecycle work. The derivation explicitly allows that safer first implementation and does not claim its measurements.

A numerical implementation should keep the exact integer statistics authoritative. Real-arithmetic RLS equivalence does not certify a repeated floating inverse update.

## 4. Federation and identity

The equations for disjoint partitions add each data contribution and one anchor. For m already anchored objects, subtracting (m-1) copies of lambda I, lambda W0 and lambda ||W0||² is necessary and sufficient under the same coordinates, target semantics, anchor, lambda and epoch.

The disjointness qualification is essential and present. Reimporting a shard, inheriting a parent's already-counted records or changing an event's rendering cannot create additional weight. A content digest is a binding, not a proof of globally distinct originating events.

For implementation, sample identity and source authorization must be validated independently of numerical equality. Two genuine distinct events with identical features and different targets are valid noisy observations; one original event rendered twice is a duplicate. A same-identity, changed-content row must not become a new sample by choosing another hash. This requires an upstream owner-approved observation identity.

Numeric headers should keep the immutable feature/anchor epoch separate from the expected current active model version used during adoption. Head-only serving generations can advance without silently reanchoring the statistics. A merge is invalid if its original anchor or feature coordinates differ even when dimensions match.

The exact merge theorem does not itself implement a network protocol, deduplication authority, durable commit or privacy mechanism; the document says so.

## 5. Checked-i128 envelope

All proposed powers-of-two bounds are conservative and valid for the stated envelope p <= 257, K <= 16, N <= 4096, 0 <= w < 2^16, |a| <= 2^12, |y| <= 2^38, 1 <= lambda <= 2^48 and signed-16-bit represented heads.

For S, the data entry magnitude is at most N(2^16-1)2^24 < 2^52. Adding lambda <= 2^48 remains below 2^53. Every stored integer S entry is therefore exactly representable as binary64; the general caveat about rounded B and C is still needed.

For B, the anchor term is at most 2^63 and the data term is less than 2^78. Their sum is below 2^79.

For C, pK < 2^13 makes the anchor term below 2^91, while N(2^16-1)K2^76 is below 2^108. Hence C < 2^109.

For a represented candidate, |a^T Z| <= p2^27 < 2^36. Together with |y| <= 2^38, each residual is below 2^39. The weighted sum of squared residuals is below 2^110. Since the difference of two signed-16-bit words has magnitude below 2^16, the anchor penalty is below 2^93. Thus J(Z) < 2^111 is valid.

The expanded form also has bounded absolute intermediates. The quadratic term has fewer than 2^21 products, each bounded by 2^53 * 2^30, giving an absolute sum below 2^104. The cross term is below 2 * 2^13 * 2^79 * 2^15 = 2^108. Adding C < 2^109 stays below 2^110, so the stated less-than-2^111 bound is safe. This is a bound on all partial sums when the implementation uses the corresponding sums of absolute magnitudes, not merely on the final cancellation.

Signed i128 therefore has ample headroom for valid instances. Every multiply/add/subtract still needs checked arithmetic, and the record/count/header invariants must be validated before mutation. Arbitrary decoded arrays are not justified by the envelope merely because each entry fits i128.

The packed count is exact: 257*258/2 = 33153 S entries, 257*16 = 4112 B entries, plus one C entry gives 37266*16 = 596256 bytes. Source records, immutable anchor bytes, raw inputs, sample keys, tombstones, manifests, checksums, allocator capacity, working factors and outgoing frames are excluded and must be reported separately.

## 6. Quantization and solver error

For the real half-up map, the domain [-32768.5,32767.5) is correct, including the lower half-integer and excluding the upper. If rounding is in range, each coordinate error is at most 1/2 word. Therefore the per-output raw-logit error is at most ||a||_1/2 <= pq/2 and the normalized error is at most p/(2q).

The quadratic-gap bound

J(round(W*)) - J(W*) <= ||S||_2 pK/4 <= tr(S) pK/4

follows directly from completion of the square and S SPD.

For a finite proposal W_hat, SW_hat-B is the exact mathematical residual. Since ||S^-1||_2 <= 1/lambda, the Frobenius error bound ||W_hat-W*||_F <= ||R||_F/lambda is correct, and adding the rounding norm sqrt(pK)/2 gives the stated combined bound. The document correctly refuses to label an ordinary floating residual as a rigorous upper bound without rounding-error accounting.

The implementation must continue to use the existing half-threshold comparison, not literal floating evaluation of x+0.5. The current quantizer checks the finite half-integer range, computes lower=floor(scaled), and compares scaled with lower+0.5. The real formula in the derivation is fine; it is not a replacement implementation recipe for binary64.

An optional first-version numerical policy is an outward-rounded residual enclosure after the actual represented float parameter construction, followed by a fixed, declared solver-error threshold. That would be a separate implementation choice requiring review, not an already proven property of the unimplemented learner.

## 7. Actual Memory integration boundary

The old exact-row prepare/finalize path cannot be applied unchanged to every noisy training target. Its request enforces at most 512 constraints; replacement targets must also lie within the actual model's maximum representable logit magnitude Q12*(H+1)*32768. That magnitude is below 2^36 for H <= 256, whereas the proposed soft-training target envelope permits up to 2^38.

That broader soft-target envelope is mathematically valid: a bounded candidate may reduce error to an out-of-range target without exactly realizing it. It is nevertheless an explicit interface difference. New ridge training rows must not be silently reinterpreted as old exact replacement constraints or have their targets clipped to pass the old request validation.

A coherent connection is to build statistics from the original, bounded, identified soft observations; solve in head-word units; use the actual Memory quantizer/artifact decoder/full-head checks; and separately enforce the finite hard-preserve/task guard set with the appropriate original semantics. Training objective reduction and independent task quality must remain different records. Reusing shared artifact/quantization gates should preserve the existing exact-row compiler's public behavior.

The actual frozen private feature extractor appends the Q12 bias and computes the source hidden activation once. Its private readout helper is reusable only for the same actual first-layer bytes. head_edit_bound checks identical dimensions and the complete first-layer word slice before such cached reuse is justified.

MemoryCellModelPortV1 verifies immutable artifact/config tuples. It does not authenticate a trainer, grant source access or issue a lease spanning asynchronous work. The ownership caveat in Sections 8–10 is accurate and remains an integration requirement.

## 8. Feature-growth counterexample and source removal

The abstract a=1 counterexample correctly proves that old Gram/cross statistics alone do not determine arbitrary new-feature statistics. It need not itself be an executable Memory fixture.

An exact native-unit embedding is available if a future control needs one: use input x=+q or -q, an old first layer whose single hidden output is zero, and old augmented row (0,q). Let y=q². Both underlying inputs give identical old A, D and E. Grow the hidden map to outputs (0,x), making the new augmented row (0,x,q). The cross entry between x and bias is +q² versus -q², and the corresponding target cross entry is +q³ versus -q³. Both constructions obey the real raw Q12 input and hidden ranges. No model execution was done for this explanatory embedding.

Exact removal of retained data terms equals clean recomputation only while the anchor, feature map, target construction and remaining weights stay fixed. The document explicitly includes this dependency condition and correctly rejects unconditional unlearning claims.

A bounded implementation should retain removed identities or an authoritative tombstone frontier, so an old shard cannot resurrect a removed contribution. Capacity accounting should include retained identity history, not just current nonzero data terms. A new epoch must be explicit; it cannot reopen a consumed useful-work claim or erase an unresolved provider outcome.

## 9. Reference and path verification

The project path in the final reference is wrong:

- Present text: research/cell_federation/memory_head_comparison/PROTOCOL_V1.md
- Actual path: research/cell_federation/persistent_memory/head_comparison/PROTOCOL_V1.md
- Actual result paths: research/cell_federation/persistent_memory/head_comparison/evidence/20261228/{RESULTS_V1.md,FINAL_RECEIPT_V1.json,UNITS_ADDENDUM_V1.md}

This is the only concrete text correction required by this review. The original V1 bytes should remain retained; a small correction or addendum can bind the changed reference.

The cited primary URLs were opened independently:

- Stanford EE263 PDF: https://ee263.stanford.edu/lectures/recursive.pdf . Its displayed title is Recursive estimation. Its rank-one inverse update and quadratic versus cubic arithmetic discussion support the general background used in Section 3.
- NeurIPS 2020: https://proceedings.neurips.cc/paper/2020/hash/18df51b97ccd68128e994804f3eccc87-Abstract.html . The official page identifies Tao Lin et al. and the cited ensemble-distillation title. Its abstract describes model fusion using client outputs on shared unlabeled inputs; it does not grant external-agent feature access.
- NeurIPS 2025: https://proceedings.neurips.cc/paper_files/paper/2025/hash/96dd63ab8fd79163a5399e0b385f208d-Abstract-Conference.html . The official title and first author match the current V1 citation. The page states that separate projection layers align different client architectures, consistent with the document's caveat.

The review uses those pages only for bibliographic/background verification, not to claim new project measurements.

## 10. Next implementation review conditions

Before numerical execution, freeze the exact state/profile/header schema, deterministic sample identity and conflict behavior, zero-weight behavior, capacity/tombstone policy, atomic rollback, permitted merge variants, actual feature/label construction, solver/refusal policy, represented objective and task gates, command order, retry policy and complete cost scopes.

It is reasonable to start with exact statistics plus a checked fresh solve instead of a persistent floating inverse. That is a design choice about bounded correctness and total cost; it must not inherit the RLS O(p²) solve claim.

The prior 96-run comparison and its 131-byte post-campaign reader failure remain immutable. No new experimental result is supplied by this review.
