# Stable ball-projected gradient correction

This is a new protocol after the v2 results, including already exposed test outcomes, were visible. It corrects an optimizer geometry problem and does not recreate blinding. All source choices, H/T, parameter sets, radii and validation gates remain those of v2. No model fitting has occurred under this protocol at the time of writing.

Let J(D) = C + <D,DG>/2 − <D,N>, with G = HᵀH/n positive semidefinite, g = ||G||F, n0 = ||N||F, and R > 0. The shared v2 radius satisfies n0 ≥ 2Rg for both the full-head and single-row domain. The source and target are fixed, as are the bias and every non-editable parameter.

## Correct projection and stable step

Use D_next = P_ball(D − η∇J(D)), where P_ball projects onto the closed Frobenius ball of radius R. For any L ≥ ||G||op and 0 < η ≤ 1/L, the projection optimality inequality and smoothness give

J(D_next) ≤ J(D) − (1/η − L/2)||D_next−D||².

Thus the method is monotonically decreasing in exact arithmetic. This is an ordinary gradient training baseline; it is not a claim of a gradient-free algorithm. The implementation uses Torch autograd only for the same fixed quadratic in D. No encoder/model-backbone gradients are taken.

The step is fixed once as the downward-rounded reciprocal of an upward-rounded Frobenius bound. There is no learning-rate menu, line search, stopping selection, or test-based adjustment. Exactly 1024 updates are budgeted for each of the six nonzero domains. Only the final candidate is selectable.

## Why the ideal iterations stay on the boundary here

Start with the exact ideal D0 = RN/n0. If ||D|| = R and J(D) ≤ J(D0), then

<D,N> ≥ <D,DG>/2 + Rn0 − R²g/2,

and consequently

<D,∇J(D)> ≤ R²g − Rn0 ≤ −R²g < 0.

For every positive step, ||D−η∇J(D)||² exceeds R². Its ball projection therefore lies on the boundary. Together with the descent inequality this closes an induction: every exact iteration remains on the boundary. It does not justify replacing ball projection with arbitrary sphere normalization for another optimizer. R = 0 or N = 0 returns the source; in the genuine H/T construction G = 0 implies N = 0.

## Floating-point limits

The executed common statistics are the same once-rounded F64 G/N used in v2. They are not mathematically identical to exact rational Gram entries. The numerical step bound covers both the rounded G and the exact Gram. Every proposal is finite; the ball projector leaves strict interior points unchanged and uses the existing 2^-40 inward guard only when the proposal is outside. Exact Fraction norms check numerical feasibility. The initialization uses the original v2 inward initialization; therefore the exact-boundary induction above is not silently asserted for floating-point iterates.

Each actual step records the rounded-quadratic change, outside/inside branch and norm range. A step with an increase greater than 2^-40 max(1,C) fails closed; small increases are reported, not erased. This fixed tolerance is for implementation roundoff, not a line-search acceptance rule: no retries, alternate step or rollback optimization are allowed. The final continuous norm must lie in the same exact [R(1−2^-34),R] interval as v2, without final sphere normalization of an arbitrary interior point.

The final actual F64 delta and F32 stored head are checked against the original exact H/T objective, exact global lower bound, physical cap, unchanged rows, and paired rounding envelope. The old direct solution and lower-bound receipt are reused without a new direct fit. A large final gap remains a result; it is not repaired by another learning rate or more updates.

## Independent checks

Synthetic fixtures must verify autograd against the explicit quadratic gradient, NumPy-versus-Torch updates, interior identity, exact projected feasibility, monotonicity, final radius, and exact final objective/lower-bound consistency before any real checkpoint work. On the cloud, original repair H/T byte hashes must match v2 before real updates. Retained source and direct predictions are bridged against their v2 byte hashes during original F32 evaluation. A bridge mismatch disqualifies that comparison and remains visible.

No new test data are claimed. All six new choices are sealed before the repeated test phase. The prior direct decisions remain frozen; they are re-evaluated only to check the new runtime bridge, never re-selected using test outcomes.
