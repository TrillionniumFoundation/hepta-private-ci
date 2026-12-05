# Exact contradiction for the fixed joint-safe target

This is a post-result proof diagnostic. It does not retry the compiler, change
its selected root, write any model, or read any held-out policy results.

The original joint-safe compiler fixed 31,799 action comparisons, including
the target at TRAIN ordinal 7 / global State 3164 / action 2. Its single
floating-point LP reported infeasible. That report alone is not a proof.

Let x = (Delta, t) have 294 coordinates. The first 147 coordinates are the
original Q-head displacement and obey [-16,16]; the auxiliary 147 coordinates
obey [0,16]. The retained auxiliary inequalities are +/-Delta_j <= t_j and
sum(t_j) <= 128. Thus the feasible projection is exactly the original
L-infinity / L1 budget. Every action comparison is independently rebuilt from
the actual frozen hidden F64 words, the trained 608e Q-head words, the frozen
native terminal scores, and the selected comparison description. The final
right side uses the ORIGINAL delta = 2^-20 plus one epsilon = 2^-35 for every
Q score in that comparison. The compiler's internal 2-delta constraint is
not substituted for this final domain.

For any nonnegative vector y, define s = A^T y and v = b^T y using exact
rationals. On the box [l,u],

    m = min_x s^T x = sum_j (l_j s_j if s_j >= 0 else u_j s_j).

If A x <= b, multiplication by y gives s^T x <= v. Consequently

    K = m - v > 0

is an exact contradiction. This argument does not require y to satisfy any
floating-point dual equation or to be an optimal dual solution. Any residual
in A^T y is fully charged at the original box endpoints. No tolerance enters
the positive-K decision.

One separately sealed dual LP proposes y. With width w = u-l, B = A diag(w),
d = b_bar-A l, and b_bar a numerical relaxation of the final right side, solve

    min d^T y + 1^T v
    subject to -B^T y - v <= 0, sum(y)=1, y>=0, v>=0.

The stored internal RHS is rounded down; b_bar is its next representable
upper neighbor plus delta, rounded upward. This numerical construction is
only a witness proposal. The final checker discards its rounded RHS, reloads
all nonzero witness constraints from the immutable sources, and computes K
with exact Fraction arithmetic. Negative floating y values, if any, are
replaced by zero before conversion; this is a fixed proposal rule and cannot
invalidate the nonnegative-certificate theorem. A nonpositive K or any
source/translation failure remains INCONCLUSIVE. There is no second solve.

The proof concerns only this fixed target, original margin and budget, and
the compiler's sufficient preservation halfspaces. It does not prove that
every jointly improving policy is impossible, that the other 24 eligible
targets are impossible, or that the encoder/full network cannot be improved.
No conclusion is made about unenumerated costs, environments or populations.

The portable witness carries only its support rows, actual hidden/score
words, original Q words, exact coefficients/RHS and y, together with source
pins. A standalone standard-library verifier recomputes its algebra. Native
source authenticity and correctness of the prior full cost-closure audit are
separate, already retained prerequisites; this proof does not rerun forward
or the full environment dynamic program.
