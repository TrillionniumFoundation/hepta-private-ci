# Exact value-aware filtration of an original dual certificate

The original fit 53 quantitative certificate proves a positive exact stored-DAG
gap of 3.469446951953614e-20. Its two upper values round to the same binary64
display. This proposed diagnostic asks whether that weak minimum comes from
near-tie constraints that can be removed while the remaining constraints still
exclude the original parameter ball. It does not edit weights or rerun training.

## Conditional proof

Let d be the 147-coordinate displacement, with ||d|| <= R = ||q_parent||/2.
For each retained desired decision i, the original outward enclosure supplies
a necessary constraint A_i d >= b_i at this same R. Every original lambda_i is
a stored finite binary64 nonnegative number. Let delta_i be the already
certified exact loss in the fixed weighted objective if that decision's winner
is forbidden, with all other legal decisions unrestricted.

For each distinct positive c in the complete delta support, retain lambda_i
exactly when delta_i >= c. Define alpha = lambda^T b and beta = ||A^T lambda||^2.
For every t >= 0, weak duality bounds the minimum of ||d||^2/2 subject to those
constraints below by

    D(t) = t alpha - (t^2 beta)/2.

When alpha > 0 and beta > 0, t = alpha/beta maximizes this ray exactly and
D(t) = alpha^2/(2 beta). When alpha <= 0, t=0 is the maximum over t>=0.
When beta=0 and alpha>0, the ray is unbounded: the finite rational witness
t=(R^2/2+1)/alpha already gives D(t)=R^2/2+1.

A strict D(t)>R^2/2 proves that at least one retained necessary decision fails
for every displacement in the original ball. The authenticated forbidden-action
Bellman value then yields objective <= U-c. Other worlds cannot exceed their
unconstrained exact upper values. This is a quantitative infeasibility proof;
it does not find a feasible candidate or show the bound is attained.

All thresholds are evaluated and reported, including unsuccessful thresholds.
The largest certified cutoff is best only within this finite nested family.
The method does not assume success is monotone after removing constraints.
No statistical feedback or fresh-world selection is involved in this logical
certificate search. The original radius and outward enclosure never change.

## Implementation and accounting

The core converts only original binary64 words and exact rational loss records
to Fraction arithmetic, accumulates the original positive-loss ray once, then
removes whole lowest-loss buckets. Each of the at most 64 cutoffs recomputes
147 exact squared components. All retained multipliers are symbolically scaled;
there is no conversion of the witness back to binary64 and no numerical QP.

The input/output bounds, budget callbacks, intermediate rational bit bounds and
complete threshold reports are explicit. The separate owner must authenticate
the full original matrix, RHS, multiplier vector, parent, row identities,
numeric profile, whole quantitative result and original execution chain. It
must match the first unscaled positive-loss dual, original ball bound and old
minimum gap exactly before accepting any improvement. The core itself labels
these source premises unauthenticated.

## Controls and limitations

Five manufactured controls cover a removable near tie, a high-loss subset
that becomes feasible, exact equality/nonpositive rays, independent Fraction
reconstruction with row-order invariance, and malformed input/budget failures.
They do not load an original model or its prior private certificate.

The original 40274-byte quantitative result is identified by a whole SHA in
PROTOCOL.json, but no original execution is qualified in this draft. A separate
frozen owned protocol is required before using that result. No original graph
DP, neural call, gradient step, numerical optimizer, parameter write, new world
or production adoption is part of this diagnosis.

This is an exact stored-DAG objective claim. Ordered binary64 evaluation,
NumPy mean rounding, head argmax behavior outside the original outward
enclosure premises, fresh generalization and financial returns are not
certified by this core.
