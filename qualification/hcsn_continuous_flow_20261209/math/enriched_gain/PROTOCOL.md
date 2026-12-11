# Fixed first-passage features for supplied-threshold edits

This is a follow-up to a previously observed six-record fitting problem. All outcomes, including poor held-out behavior, will be reported. The totals below distinguish checking an optimizer from measuring target error. This study uses no task labels, no new financial inputs, and no learning on held-out rows.

## Fixed design

Reuse both six-record sets, physical cell, double-precision materialization, narrow and padded intervals, normalized gain triangle (epsilon=1/16), q_max=3/4 and positive ridge values .01 and .25 from hx_direct_gain_edit. Source identities are frozen before any fit. Keep both original external features and the regularized constant. Let t denote the first external feature in [-1,1]. Append exactly the following columns per arm.

| Arm | Added columns |
|---|---|
| base | None |
| repeat | Five copies of t, a width control with unchanged linear span and a changed ridge geometry |
| fp_raw | exp(-k beta d), k=1,...,5, with beta=1.5 and d=1+t/2 |
| fp_cheb | T_k(v), k=1,...,5, v=2(exp(-beta d)-exp(-1.5 beta))/(exp(-.5 beta)-exp(-1.5 beta))-1 |
| poly_cheb | T_k(t), k=1,...,5, an ordinary polynomial comparison with same column count |

The interval and scaling are fixed globally, independent of all responses or fold contents. No tuning or choice of winner occurs. The two first-passage bases have the same exact span including the intercept. Euclidean ridge in different coordinates changes the penalty, so differences measure parameterization as well as numerical conditioning. Five extra columns change baseline 5 trainable coordinates to 10 including the gains.

For all five arms use each of the two original positive ridge values with the same candidate joint gain solver. Separately, on fp_cheb only, minimize the summed half squared norm of all affine coefficients and normalized gains subject to the triangle and exact transformed equality. This is a different objective. It has no positive ridge tradeoff against residual. Compare all eleven arms on both sets and six leave-one-out (LOO) refits per arm. Per-row cost and feedback quantities may be precomputed at supplied thresholds, but only rows in the fit are passed to a solver or its independent check. A held-out forward takes only external features, observation state and trained coefficients. That row's target is used for scoring. All twelve targets are historical and these are diagnostic folds, with no blind generalization claim.

## Quantities and numerical checks

Report rank and nonzero singular-value condition of H, singular values, coefficient/gain norms, maximum design residual and squared-loss objective for full and fold fits. For every full fit, return all six edited physical fixed points and check them against independent high-precision feedback roots. For each LOO fit, return the one held-out fixed point and apply the same check. Report absolute maximum, mean absolute and RMS cost errors, maximum absolute physical-boundary errors and maximum fraction of the cost-window width. Report full and LOO separately. The evaluation target uses independent high-precision K(c) and b0 exp(c) at the binary threshold supplied.

Total 154 fits and independent 80-digit full KKT references, 264 actual stationary feedback roots and 264 independent 80-digit physical roots. Reuse the unchanged former actual-backend and physical-reference implementations. The full-space KKT checker enumerates the seven possible active sets. It does not use the candidate reduced matrix. Keep per-fit and per-prediction evidence. Both gain components and the slack must meet the exact binary triangle. Materialized contraction bound must not exceed q_bar+1e-12, using an outward nextafter bound below one. Full-space KKT solves require feasibility and stationarity within 1e-55. Candidate parameters must agree with the independent full-space optimum to 2e-9 after division by 1+|reference| componentwise and objective to 2e-10 under the analogous scaling. The equality arm also requires design residual at most 2e-10 and full H row rank in every fit. Every original and materialized-domain check used here must hold. Actual and independent roots must converge with scaled residuals at most 2e-12 and 1e-55 respectively. The actual cost divided-error scale is 1+abs(independent fixed-point cost)+window width, capped at 2e-9. Physical boundary disagreement must be at most 2e-9 on scale 1+abs(reference boundary). The full-data equality arm must achieve maximum actual cost target error under 1e-8 and maximum boundary target error under 1e-8. These are validation tolerances, not exact-real arithmetic. None of the other fit errors, and none of the LOO errors, trigger acceptance or any change to the protocol. Report them without filtering. Record numerical exceptions, counts and qualifications in a create-only result.

The frozen parent input and the later source manifest define the execution. Use Python 3.12, NumPy 2.3.5, SciPy 1.17.0, mpmath 1.3.0, CPU with BLAS threads set to one. No backward pass or paired speed claim.
