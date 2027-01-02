# Gaussian Probability Field: Frozen Implementation Specification V1

Status: core specification frozen before implementation; final review amendments below frozen before the first functional update/test.
Scope: a new independent research module; no digits labels, model-quality evaluation, training of an encoder, change to ridge/QR/base code, Chain mutation, or consensus credit.

## 1. Pinned base and mathematical contract

Use the unmodified GaussianField implementation with SHA256 a05882d54866e318cada0afe3ab0c662af36a8d5eb4707c8f672093ce89d78ad.
Its source depends on NumPy and scipy.special.logsumexp. Missing dependencies fail explicitly; no substitute producer is installed.
The implementation uses shared fixed Gaussian gates p(t,x) and a strictly positive probability readout B0.
In exact arithmetic each B0 row sums to one and R0(t,x)=p(t,x)B0.
For labels yi and nonnegative raw weights wi, use fixed-parent responsibilities
r0_ij=p_j(0,xi)B0[j,yi]/R0(0,xi,yi).
Raw counts are C[j,v]=sum_i wi*r0_ij*1[yi=v], and global n[j]=sum_v C[j,v].
For one predeclared scalar retention c with 0<c<1:
B1[j]=c*B0[j]+(1-c)*C[j]/n[j] when n[j]>0; otherwise preserve the entire B0[j].
Unobserved columns of a positive-count row shrink to c*B0[j,v]. They are not retained separately.
This is the global minimizer of the fixed-responsibility surrogate Q(B|B0)+sum_j kappa[j] KL(B0[j]||B[j]), with kappa[j]=c*n[j]/(1-c).
It is not a one-step global MLE of the original incomplete-data likelihood.

## 2. Public API and provenance

responsibility_counts(field, x, labels, sample_weights=None) returns (ProbabilityCounts, report).
ProbabilityCounts holds read-only raw count values, total raw weight, sample-row count, and a SHA256 binding to the full actual parent field.
merge_counts(packets) returns (ProbabilityCounts, report), requiring identical parent bindings and shapes.
update_from_counts(parent, packet, retention) returns (candidate_GaussianField, report).
fit_probability_readout(parent, x, labels, retention, sample_weights=None) returns (candidate_GaussianField, report), calling the raw-count and closed-update functions.
probability_outputs(field, t, x) returns the unchanged base semantic_u as probability values, semantic_z as probability Z, and measured sum residuals.
exact_coefficient_retention_bound(parent, candidate) is an optional bounded Fraction-based coefficient check.

Counts are not divided by local shard weights or local row totals before merging.
All shards use the same original parent; merge raw counts first and perform one global update.
These bindings authenticate neither the truth of a data source nor physical execution.
Caller-constructed packets remain untrusted sufficient-statistic claims, checked only for shape, mass consistency, finiteness, and parent binding.
No old ridge readout is softmax-converted and claimed to preserve the old decoder.

## 3. Zero weight and zero-count semantics

Weights must be finite and nonnegative. The finite raw total may equal zero.
An all-zero-weight batch has all-zero counts, zero weighted objective, and an identity update by the global zero-count rule.
A zero-total shard may be merged with positive-total shards; there is no division by a shard total.
For a zero-mass Gaussian component or another numerically zero-responsibility row, preserve the whole parent row only when its aggregated global count is zero.
Reports distinguish actual floating zero counts from a theorem about all ideal libm inputs.

## 4. Admitted numerical domain

B0/B1 must be binary64 finite, strictly positive, with maximum absolute row-sum residual <=1e-12.
K (basis), D (state), and V (classes) each belong to [1,1024].
Responsibility, count, input, and requested probability arrays each have at most 4,194,304 scalar entries.
Respect the base query budget N*K*D<=16,777,216 and the unchanged base noise-field work limit.
The exact Fraction check allows at most 65,536 readout coefficients per field.
Labels are a one-dimensional integer array of length N with 0<=label<V; boolean or floating labels refuse.
Weights are one-dimensional, match N, and contain no boolean, negative, or nonfinite value.
Retention is a finite real scalar, excluding booleans, strictly inside (0,1).
Malformed dimensions, nonfinite arithmetic, zero observed parent likelihood, nonfinite weight/count sums, and positive probability/count contributions underflowing to zero refuse explicitly.
An already zero base gate is allowed and recorded; the wrapper does not prove an all-input guarantee about exp/log implementations.
No clipping or implicit renormalization repairs invalid input coefficients.
Outputs retain pB and the base Z. Any row-sum discrepancy is reported, not hidden by a post-hoc decoder normalization.

## 5. Diagnostic tolerances and exact-arithmetic interpretation

Use simplex/responsibility absolute tolerance 1e-12.
Use count-mass relative tolerance 1e-11 with absolute tolerance 1e-12.
For scalar objective/identity/stationarity and output Z-sum diagnostics use absolute tolerance 1e-10 plus relative tolerance 1e-9 times the explicitly reported scale.
Probability output sum tolerance is 5e-12.
Reports retain signed observed NLL changes and KL values; no negative residual is silently clipped into a theorem.
The closed update records c, row totals, zero-row count, simplex error, minimum coefficient retention gap, surrogate stationarity residual, surrogate identity residual, and actual tolerances.
fit_probability_readout additionally records weighted training NLL before/after, parent/posterior responsibility sums, and the strong KL identity residual:
L(B0)-L(B1) = sum_j(n[j]+kappa[j])*KL(B1[j]||B0[j])
             +sum_j kappa[j]*KL(B0[j]||B1[j])
             +sum_i wi*KL(r0_i||r1_i).
It checks numerical nonincrease within the declared tolerance. This is bounded functional evidence, not a new model-quality result.

## 6. Optional exact coefficient certificate

Read the actual finite B0/B1 values as exact Fraction objects; require unchanged Gaussian basis/parameters and matching dimensions.
Compute r=min_jv B1[j,v]/B0[j,v].
Compute floor=min(1, r * min_j sum_v B0[j,v] / max_j sum_v B1[j,v]).
Return floor and the rational upper bound (1-floor)/floor, together with the exact coefficient ratio and row-mass factors.
This certifies a deterministic bound for ideal shared nonnegative gates and normalized readouts.
It does not certify the execution of NumPy/BLAS/libm, the equality of source data, or a same-BSDE property after arbitrary decoder normalization.

## 7. Five fixed synthetic functional test groups

1. Two-component rational fixture: symmetric gates at x=0, dyadic parent rows, two labels, nonuniform weights, retention 1/2; compare to independently constructed Fraction coefficients and verify shrinking of an unobserved column.
2. Zero-mass/zero-responsibility row and all-zero-weight identity cases; preserve whole globally zero-count rows.
3. Nonuniform-weight two-shard raw-count addition; compare merged counts/update to the same global raw-weight batch, reject parent mismatch.
4. Probability/Z output sums at declared points, coefficient retention certificate, training NLL nonincrease, fixed-surrogate stationarity and strong KL descent identity.
5. Admission refusals: invalid probability rows, labels/weights/retention, mismatched parent, oversized arrays and exact-certificate coefficient cap.

Fixtures are newly authored synthetic mathematical examples. They are not independent real-data quality evaluations.
The guarded runner instruments every public count/merge/update/fit/output/certificate call, including rejected calls, and records nested wall/process-CPU costs.
NumPy and SciPy SVD/QR entry points are patched to refuse; attempted calls must remain zero. No neural BP is used.
The runner emits one complete JSON with source hashes, versions, runtime/thread facts, all operation events, test outcomes/errors, observed residuals, and accounting.
No pass status is fabricated for missing dependencies or unavailable execution.
All sources plus pinned base remain below 262,144 UTF-8 bytes; each new module/change remains below 500 lines.

## Pre-implementation floating-simplex clarification

This clarification was frozen before any module execution or functional update.
A row-sum tolerance is not exact categorical normalization: raw pB can have a small mass residual, and sum_v Z_v need not be mathematically zero.
For actual binary64 coefficients, readout sums B1*log(B1/B0) and B0*log(B0/B1) are named log-ratio terms; their exact-KL interpretation requires exact simplex rows.
Reports check raw algebra/identity residuals and observed nonincrease within numerical tolerance, without asserting exact floating-point EM monotonicity.
fit_probability_readout also records a separate explicitly normalized decoder diagnostic, and the numerical lower bound G_raw+W*log(min_j rowmass(B0)/max_j rowmass(B1)) for total raw weight W.
This decoder diagnostic is not substituted for the base pB/Z outputs and is not asserted to solve the same BSDE.
At W=0, raw weighted objectives are zero and the update is an identity; mean NLL is null and no training-improvement claim is made.

## Final pre-execution static-review amendments

The initial pre-implementation specification remains available as Git blob 66860ba8be18a2074fca87a9ca3d72ea82e4a004.
These amendments were made after source drafting and before any functional execution, without reading labels or changing an experimental recipe.
Numeric array/scalar inputs may be converted to binary64 with ordinary representational rounding, but any nonzero value converted to zero is rejected.
This includes extended-precision weights, raw counts, and scalar total weights. A parent field is interpreted as the actual binary64 object created by the unchanged base; its earlier input provenance is not reconstructed.
Positive C/n ratios and positive (1-c)C/n increments that underflow to zero are rejected, in addition to positive posterior/count products and retained coefficients.
The requested probability Z tensor has shape N*V*D and must contain at most 4,194,304 scalars; this check happens before calling the base evaluator or allocating the requested Z.
The refusal fixture temporarily lowers the wrapper budget and guards both base output methods, so it verifies preallocation refusal without creating a large tensor.
In the normalized-gain diagnostic, G_raw means the freshly recomputed observed raw loss decrement L_raw(B0)-L_raw(B1), not a sufficient-statistic surrogate lower bound.
After count construction and update, fit_probability_readout reevaluates the Gaussian gates and both observed-label likelihood/posterior arrays for this diagnostic.
These additional prediction and log-score calculations are included in the full fit operation wall/CPU receipt; nested timings are inclusive and must not be summed.
No claim is made that this diagnostic can be obtained from raw counts alone or without recomputing observed outputs.
