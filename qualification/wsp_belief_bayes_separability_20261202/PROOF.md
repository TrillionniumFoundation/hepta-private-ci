# Oracle Belief-direction affine separability

This is a structural question on the already disclosed128 world captures. Let h_s be the exact49 stored binary64 hidden words (including bias1), and let p_s be the exact stored posterior word. Omit only p_s=1/2. Set y_s=+1 when p_s>1/2 and -1 otherwise. These are oracle labels from the graph, not the earlier admitted X83 interval labels or fresh observations.

We ask whether a real affine head has y_s h_s·w>0 for every retained state. There is no norm, sparsity, retention, cost or continuation constraint in this question.

## One always-feasible phase-I LP

Minimize xi subject to y_s h_s·w + xi >= 1 for every retained state, w in R^49, xi>=0.

w=0,xi=1 is feasible. If any strict separator exists on this finite set, its minimum signed margin is positive; scaling it makes all margins at least1, so xi=0 is attainable. Conversely any feasible xi<1 gives a strict separator. Therefore the exact LP optimum is either0 or1.

A numeric solver status or approximate optimum does not establish either answer. This experiment allows one fixed HiGHS dual-simplex call, then only exact verification of its existing primal/dual output.

## Positive certificate

Interpret a finite returned w49 as exact F64 rationals and calculate every retained y_s h_s·w exactly. A strictly positive minimum proves real affine separability. The xi value and numeric feasibility tolerance are not used as proof premises.

All rows are checked with common-denominator integer dot products. Save the weights as a mathematical witness and all exact minimum/violation statistics. No neural checkpoint is created and the original neural backend is not invoked. Every exact affine certificate dot product is counted separately and its compute cost is included; this is mathematical readout work, not free computation.

A conservative gamma100 sum|w_j| + 100(1+gamma100)2^-1074 may be compared to the minimum margin to report a conditional RN readout sign bound. This does not qualify a sigmoid, actual checkpoint, native hidden state or continuation policy.

## Negative certificate

A finite list of retained row indices and exact coefficients lambda_s>=0 satisfying

sum lambda_s = 1
sum lambda_s y_s h_s = 0 in every one of49 coordinates

proves no strict real affine separator exists: multiplying all strict inequalities by these nonnegative weights yields a positive sum, while the displayed identity forces it to zero.

The theorem of alternatives guarantees such a finite witness when strict separation is impossible, and a witness with at most50 support points exists. Our single numeric solve need not expose that smallest support. The implementation attempts one deterministic exact recovery from all positive returned dual weights, capped at128 rows; larger support or failed exact recovery means UNPROVEN. It never changes the data or invokes a second LP.

Recovery constructs the50-by-k exact matrix [y_s h_s;1] and RHS [0;1]. Perform exact RREF with deterministic first-nonzero pivots. If free variables exist, keep their original positive numerical dual proportions as exact rational values and solve pivot coefficients. Accept only if all coefficients are nonnegative and an independently assembled sum verifies every one of50 identities exactly. Negative coefficients, inconsistent equations or budgets exhausted cannot be called an impossibility proof.

## Scope of an exact negative result

The certificate excludes a real-arithmetic affine Belief logit that gives every oracle direction a strict margin on these captures. It does not exclude arbitrary nonlinear decoders (the preceding finite-lookup audit was optimal), bounded-error task performance, compensated full-policy value, or all possible floating-point decision programs whose roundoff can affect signs at a zero real margin. In particular it is not a complete F64 weight-space exclusion.

Both outcomes concern a finite disclosed cohort and use oracle labels. No new capability, unseen generalization, native parity, complete NDU optimum or trading-profit claim follows.
