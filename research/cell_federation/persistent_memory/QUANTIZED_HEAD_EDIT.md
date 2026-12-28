# Integer head editing: numerical contract and proof

The implemented API is compile_memory_cell_weight_edit_v1. It takes a parsed HMCELL3 source artifact and original Q12 constraint rows, reuses the existing real affine compiler, and returns a complete immutable integer candidate only after actual integer checks. The exact exercised source and validation results are retained separately. This document describes the operation and its mathematical scope.

## Actual features and decoder

Write Q=4096 and let h(x) contain the H actual hard-tanh Q12 hidden coordinates and the final bias coordinate Q. The existing first layer uses its original integer dot, Euclidean division and clipping; the editor does not accept caller-supplied hidden values. The raw head and decoder are

\[
L_k(x)=\sum_{j=0}^{H}h_j(x)W_{jk},
\qquad b_k(x)=\mathbf 1\{L_k(x)\ge0\}.
\]

The bridge validates all caller-controlled dimensions, ranges, row counts and budgets before extracting features. Its supported limits are D<=512, H<=256, K<=16 and n<=512. Larger otherwise valid HMCELL3 artifacts receive UnsupportedShape. The source and candidate must have identical dimensions and first-layer words.

Two private helpers factor the original public predict_q12 path into hidden computation followed by integer head evaluation. Each row's hidden vector is computed once and cached. The complete candidate is serialized and parsed, and source.head_edit_bound(candidate) must succeed before candidate head evaluation uses that cache. Exact first-layer equality implies identical hidden vectors at the same original input. Consequently the cached candidate result equals a new complete candidate.predict_q12(x), including at clipping and rounding boundaries.

The cache has at most 512*257*8=1,052,672 payload bytes. The solver, inputs, artifacts, receipts and allocator overhead are additional storage.

## Real affine solve

The bridge uses

\[
a_j(x)=h_j(x)/Q,\quad
\theta_{kj}=W_{jk}/Q,\quad
y_k=L_k^{target}/Q^2.
\]

It supplies H nonbias coordinates; the existing compiler appends its own unit bias once. Artifact C order is hidden-row/output-column order. Affine parameter rows are output-major. The bridge transposes the complete head in both directions, including the bias.

For row matrix A and source parameters Theta_0, the exact-real edit equation is

\[
A\Delta^\mathsf T=Y-A\Theta_0^\mathsf T.
\]

A consistent solution has a unique minimum-Frobenius-norm row-space component. Every other solution differs by a null-space component orthogonal to that component, adding its squared norm while leaving the constraints unchanged. This is the exact-real minimum-norm statement used by the existing row-QR construction.

The implementation uses twice-reorthogonalized QR and preserves the existing finite, rank, orthogonality, represented-L2 and output-residual checks. Its numerical qualification is separate from the exact-real statement.

The original source conversion is exact: each integer product has magnitude at most 2^27, every partial-sum numerator is at most 257*2^27<2^36, and normalization uses powers of two. Binary64 therefore represents the original normalized source products/sums exactly at these limits. Later QR square roots and divisions remain floating computations.

## Weight rounding

For a represented proposed parameter theta, put s=Q*theta. The intended word is mathematical half-up rounding:

\[
R(s)=\lfloor s+1/2\rfloor.
\]

The implementation first restricts finite s to [-32768.5,32767.5), then compares s with floor(s)+0.5. The comparison threshold is exactly representable throughout this interval. The lower endpoint rounds to -32768; the upper endpoint would produce 32768 and is refused. The final i16 cast is reached only after this range check.

Evaluating the sum s+0.5 first is incorrect in binary64. At the representable s=0.5-2^-54, mathematical half-up returns zero, but the intermediate sum rounds to 1.0 and a subsequent floor returns one. The control plan retains that original counterexample and both neighbors of positive/negative half thresholds.

For the exact real values of the represented proposal,

\[
\left|\sum_j h_j\{R(Q\theta_{kj})-Q\theta_{kj}\}\right|
\le\frac12\sum_j|h_j|
\le2048(H+1).
\]

This bound does not turn a floating residual printed by QR into an exact real residual. The actual implementation resolves acceptance by checking the integer candidate, without adding an implicit rounding allowance to the caller's tolerance.

## Integer verification and preservation

ReplaceLogitsQ24 declares one absolute raw integer target per real head. Its permitted residual is maximum_constraint_residual_q24. PreserveLogits always requires exactly zero integer residual, independently of the replacement tolerance.

A returned row records the original-input digest, source logits/value, target logits, candidate logits/value and actual maximum absolute residual. Failure of any row rejects the whole candidate. No row is dropped and no target is relaxed.

Real feasibility and integer acceptance are different. If every nonbias hidden activation is zero, each integer logit is a multiple of Q. A target Q/2=2048 has a real half-word bias solution but cannot be met exactly by an integer head on that fixed hidden vector. The bridge refuses it at zero tolerance.

A permitted numerical replacement also has a decoding boundary. Target -2048 may produce candidate logit zero after rounding, satisfying a tolerance of 2048 while decoding to bit one. The target's sign would decode to bit zero. Returned logits and bits retain this distinction. For a nonzero target, absolute target margin greater than the residual cap is sufficient for bit agreement. Strict PreserveLogits retains the original bit even at a zero margin.

## Complete candidate budgets

Three checks have different units:

| Check | Checked quantity |
| --- | --- |
| Pre-quantization trust region | Floating norm of the represented QR parameter difference |
| Post-quantization trust region | Floating norm of actual integer word differences divided by Q |
| Exact head drift | B_k=Q sum_j abs(candidate_word_jk-source_word_jk), for every complete output column including bias |

The same maximum_delta_l2 applies to both floating norm checks. Quantization can increase that norm, so the first check does not replace the second.

The existing head_edit_bound additionally compares all first-layer words and dimensions, binds the two full artifact digests plus inference/drive profiles, and computes all B_k in i64. Every real head must meet maximum_raw_logit_delta_q24. There is no component-wise or staged-proposal reset of the reference artifact.

For a common encoded input, |L_k(candidate)-L_k(source)|<=B_k follows from |h_j|<=Q and the triangle inequality. Port clipping is nonexpansive; unchanged padding has zero drift. See [THEORY.md](THEORY.md) and the [memory-to-router gain](../../cell_runtime_continuation_20261227/memory_router_gain/README.md) for the separate complete-router composition.

The two floating norms retain numerical comparison semantics. The integer B_k gate supplies a separate exact bound. Candidate compilation itself performs no model adoption.

## Identity and real output coverage

The new MemoryBitLogit and NonnegativeBit enum variants append discriminant 5. Old 0..4 values and accepted old pairs remain unchanged. The new pair permits 1..16 outputs and rejects other decoder families.

The bridge request identity binds complete source artifact, declared encoder/objective, exact inference/drive/edit/decoder profiles, dimensions, f64 budget bytes, both integer budgets, ordered original Q12 inputs, goal tags and integer targets. The original affine request remains separately available.

Different raw inputs can map to identical hidden rows. They may then have the same affine request and candidate, while retaining different bridge request/input identities. Conflicting targets on an identical hidden row remain a refusal.

Identities describe data and declarations; the owner authenticates source, current grants, objective and adoption. Existing model ports pad drive to max(output_bits,5), clip real raw logits to [-8*2^24,8*2^24], and emit a separate zero prediction vector. Padding is not an additional learned output. Four-head routing requires at least four real output bits at both endpoints.

## Complete cost and training-time comparison

With n rows, p=H+1, k heads and row rank r, the operation includes O(nDH) actual feature extraction; O(npk) original/candidate integer heads; O(nr(p+k)) row elimination; O(r^2p) basis checks; O(rpk) parameter assembly; O(npk) floating constraint checks; O(n p log(n+1)+n k) ordered-map row deduplication and target copies; and O(DH+pk) full artifact work. A BTreeMap key comparison can inspect all p coordinates. Many distinct rows can have low rank, so this deduplication term is not generally absorbed by the rank-dependent QR term.

This accounting uses bounded-word/floating arithmetic costs. Input validation, raw-input/request serialization and hashing, key/target copies, artifact encoding/parsing and retained-record construction are actual work; their linear byte/word terms are included in the displayed bounds at these positive dimensions. Source admission, permission checks, owner publication, runtime activation and independent evaluation add separately measured costs.

This path performs no reverse-mode differentiation. A useful timing comparison must match target residual, preservation constraints, integer semantics and accepted-candidate quality, and include feature extraction and rejected proposals. Reusing features in one arm while recomputing them in another changes the experiment.

A full-network BP update changes the feature map and can solve a different representation problem. A head-only result cannot establish a matched-quality full-network training advantage.

## Online Cell learning boundary

The operation provides a source-bound local edit proposal with actual integer row checks and a uniform same-input head bound. These artifacts can supply a future owner-specific adapter. That adapter must bind the active source/candidate, current authority, exact input/profile identity and complete drift budget, then use an implemented adoption/publication path. This head compiler does not install the adapter or adopt a model.

If two observations have the same frozen hidden row and different requested logits, this head cannot satisfy both. More observations alone do not remove that collision. The broader system needs sufficient context representation, governed target arbitration or additional differentiated cells.

The eight new finite groups cover layout/cache equality, strict preservation, rounding/unreachability, input identity collisions, overflow/L2, whole-head drift, request/decoder limits and four actual model-port calls. Those calls use independent numerical fixtures and configurations. Same-owner adoption, subsequent real-user utility and foundation-model generalization are separate integration and experimental questions.
