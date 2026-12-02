# Exact certificate study for the completed original4324 Belief49 LP

This is a separate, zero-forward study after the completed action-map proposal. The original proposal remains `NUMERICAL_NO_ENDPOINT_UNPROVEN`: one SciPy/HiGHS call, no endpoint, no candidate, no native or owner request. Its empty returned NPZ has no primal endpoint or marginals. No original optimization request is repeated or reclassified by inspecting its numerical status.

## Fixed inputs and additional work

Read the already supplied binary64 coefficient/RHS archive, its threshold enclosures, the unchanged original result/manifest, and the post-run audit. The scientific source is `4dd482b3f448677dcc3579cc5f5a62540037e83c`. All 59,256 states and 128 disclosed worlds are inherited; no additional worlds, checkpoints, target labels, native forwards or owner operations are permitted.

The previous L1 epigraph has 49 unrestricted-above nonnegative coordinates. Its objective is minimized without an additional objective-value cutoff or feasibility constraint. For every finite coefficient vector w, t_j=abs(w_j-w_old_j) satisfies its epigraph inequalities, nonnegative lower bounds, and infinite upper bounds. Therefore removing these coordinates and inequalities is exact for feasibility in w. The driver verifies the stored lower/upper bounds and original objective words before projecting. Retain the 72,405 action inequalities and append 98 declared box inequalities +w_j<=8 and -w_j<=8. This produces A w<=b with 49 columns and 72,503 rows. This reformulation makes no additional modeling assumption.

Perform exactly one additional certificate-only LP, with variables lambda over those 72,503 rows:

    minimize b^T lambda
    subject to A^T lambda=0, sum(lambda)=1, lambda>=0.

Use `scipy.optimize.linprog(method="highs-ds")` with the previously pinned SciPy 1.16.3/HiGHS 1.8.0 environment, presolve true, threads 1, parallel false, random_seed 0, time_limit 120, maxiter 10000 and primal/dual tolerances 1e-10. Save all supplied words, the complete returned vector, warnings and numerical status. No second solve, alternate objective, phase-I or endpoint correction is allowed. The original proposal count stays one; this separate study adds at most one explicitly accounted solver call and zero model calls.

## Exact certificate construction from an approximate returned vector

A returned finite vector is only a proposal for proof multipliers. Retain every returned binary64 word in the private archive. For each action row, deterministically set its proof multiplier to max(0, returned_lambda_i), treating the selected nonnegative binary64 value as an exact rational. Record negative entries and their positive-part projection. This operation constructs a proof witness; it never edits a model parameter or original proposal endpoint. Discard the returned box-row multipliers and construct exact box multipliers independently.

Compute with exact rational arithmetic:

    v = A_action^T lambda_action
    s = b_action^T lambda_action.

For each v_j>0, add multiplier v_j to -w_j<=8. For each v_j<0, add multiplier -v_j to +w_j<=8. This gives nonnegative multipliers with exactly zero total coefficient vector and total RHS

    s + 8 sum_j abs(v_j).

If that exact rational is strictly negative, the result is an exact Farkas contradiction. The test is sufficient without a floating equality tolerance, exact rational nullspace reconstruction, numerical optimality or any second optimization. If it fails, preserve the failure and stop this scope. A numerical LP status alone never supplies a certificate. An absent/nonfinite returned vector does not permit another solve.

The independently serialized certificate must retain the original row indices, exact rational multipliers, all 49 rational residual components, every added box multiplier, and the exact negative RHS. A separate verification routine reloads the frozen original supplied matrix and certificate and checks all coefficients, nonnegative multipliers, exact zero stationarity and strict negativity. The 49 unused epigraph coordinates have zero certificate coefficients, so the contradiction also excludes the complete original inner LP.

## A more permissive mathematical outer check, without another solve

Reuse the same exact action and generated box multipliers. For each continuation row replace the contracted RHS by the smallest binary64 value at least `upper_L(q)+E`. For each terminal row replace it by the smallest binary64 value at least `-lower_L(c)+E`. Here the original exact 192-bit log enclosures and the original upward F64 affine error bound E are immutable; remove the positive margin m entirely. All box bounds remain +/-8.

These relaxed rows are necessary for the intended action map when the affine fold is allowed any error within +/-E and the decoder uses the exact mathematical sigmoid. Terminal strict inequalities are relaxed to weak inequalities. A negative exact weighted RHS therefore excludes this larger mathematical family as well as the contracted inner family. The supplied outward RHS words and both exact sums are preserved. Failure of this relaxed test does not invalidate a successful inner certificate.

This does not establish a bound or monotonicity theorem for the installed native exp/sigmoid implementation. No finite probe is promoted into a global libm claim. Even a successful relaxed certificate does not establish impossibility for every actual native Belief49 program, other action policies, larger coefficient boxes, different hidden bodies, compensated continuations or all improving original4324 edits.

## Resources and closure

This study has its own 180 CPU second / 360 cooperative wall second / 2 GiB budget, one 120-second solver and a 420-second outer supervisor. Construction, source/runtime/input checks, rational proof arithmetic and final acceptance checks are included; final evidence serialization is separately reported. Record the request before dispatch, preserve the one original durable job identity, and never repeat an UNKNOWN scientific request. No live pointer, trading operation, production adoption or claimed NDU gain occurs. Setup cost is recorded, and NDU remains Unpriced.
