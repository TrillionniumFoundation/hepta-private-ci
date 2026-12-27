# Pointwise geometry obstruction and a joint output-loss lower bound

This is a post-training analysis of the unchanged fixed-dimensional task.
The parent qualification, its goals and all training results remain unchanged.
It uses the existing positive boundary derivative and global spatial slope
bound of the fixed-upper margin/Risk geometry.

For a desired margin/risk pair `(m*, p*)`, the risk values at that exact margin
occupy the interval

\[
I(m^*)=[P(m^*,b_-),P(m^*,b_+)].
\]

The derivative at fixed margin is positive on the declared boundary box.
Let `delta = dist(p*, I(m*))` and let `S` satisfy
`|partial_m P(m,b)| <= S` for all margins and permitted boundaries, including
the constant extensions. For any feasible predicted pair `(m,P(m,b))`,

\[
\delta\le |p^*-P(m^*,b)|
\le |p^*-P(m,b)|+S|m-m^*|.
\]

Cauchy-Schwarz therefore gives

\[
(m-m^*)^2+(P(m,b)-p^*)^2\ge\frac{\delta^2}{1+S^2}.
\]

Summing over time yields a lower bound on the unweighted identity-head SSE
for every trajectory staying in the same geometry family. This remains valid
if the controls are independent at every time, so such an obstruction cannot
be attributed only to the six-parameter shared control law. A risk-only gap
`delta^2` would not be a valid lower bound on the joint SSE, because the
prediction can also change its margin.

Conversely, being inside every pointwise interval does not establish dynamic
boundary reachability or realizability by shared weights. Those are additional
conditions. The loss lower bound does not prove optimality of the trained
weights, explain the unique cause of a channel trade-off, or imply that NDU
improved.

The existing spatial bound is

\[
S=\frac{a_{\max}(-\lambda_-)}2,
\]

where `a_max` is the largest reset-modified risk amplitude over the boundary
box. It is retained as `operator.constants.risk_spatial_max` in the parent
qualification and uses the same expression as
`MarginRiskGeometry.spatial_slope_bound`.

[FIXED_TARGET_DIAGNOSTICS.json](FIXED_TARGET_DIAGNOSTICS.json) records the
pointwise endpoint evaluations and per-channel errors.
[TARGET_LOWER_BOUND.json](TARGET_LOWER_BOUND.json) evaluates the formula from
those retained values with [evaluate_target_bound.py](evaluate_target_bound.py).
The numerical values are binary64 evaluations, not new outward-rounded interval
enclosures. The theorem concerns exact values under its stated slope bound.
This analysis executes no trajectory, performs no parameter update and does
not modify the training objective.
