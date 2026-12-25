# Residual-corrected exact weak duality

Write the permitted increment as `d` and auxiliary absolute-value variables as
`t`. The objective is `c^T x = sum(t)`, with `x=(d,t)`, action and auxiliary
inequalities `A x <= b`, `d` in `[-B,B]`, `t >= 0`, and `sum(t) <= R`. Feasible
auxiliary constraints include `t >= d` and `t >= -d`.

For any exactly represented multiplier vector `y <= 0`, multiplying the
inequalities gives `y^T A x >= y^T b`. Let `r=c-A^T y`, partitioned as `r_d,r_t`.
Then every feasible point satisfies

\[
c^T x \ge y^T b-B\lVert r_d\rVert_1
       +R\min(0,\min_j r_{t,j}).
\]

The box term is the exact minimum of `r_d^T d` over the increment box. The last
term is the minimum of `r_t^T t` over the relaxed nonnegative simplex. Relaxing
other constraints when minimizing the residual preserves a lower bound. Keeping
an explicit budget inequality in `A` as well is valid; it merely adds a redundant
domain description. The nonnegative objective gives an additional lower bound
of zero.

Saved floating-point multipliers may be converted to exact dyadic rationals and
clipped to be nonpositive. They need not satisfy exact dual stationarity or
complementarity, since the residual is charged explicitly. The matrix and RHS
must be reconstructed for the actual final margin. Multipliers from a stronger
internal solver margin do not justify using that stronger RHS to certify the
weaker final problem.

An independently accepted serialized feasible candidate provides an exact upper
bound. If a computed lower bound exceeds it, the certificate must be refused.
Their difference bounds the remaining L1 gap only in the fixed sufficient
affine action class. It is not a minimum support-size result, an optimum over
all neural weights, a maximum value guarantee, or a new-environment result.

`weak_duality.py` is a new generic exposition of this formula. It contains no
retained multipliers, model words, observed states, source locations, or private
data. It is not the original experimental auditor or an additional run of it.
