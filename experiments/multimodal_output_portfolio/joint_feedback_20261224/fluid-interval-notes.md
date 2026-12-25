# Scope of the enclosing calculation

The measured arrays at the interface of tree_policy.Book are frozen.
Initial predictions, signed residual changes, fees, correct-token masses
and tilts, targets, prices and scales are their recorded binary values.
The endpoint lot tables are exact integers. The checked optimization is
the real extension of this interface, with risk parameters 3/20 or 15/20,
root 9/20, center 3/5 and width 7/20. This does not bound training error,
model uncertainty, population risk, model inference rounding before the
interface, or optimality over arbitrary output generators.

Assume IEEE binary64 round-to-nearest basic arithmetic and square root,
gradual underflow, and the specified semantics of frexp and nextafter.
Each elementary interval operation expands by a representable neighbor.
The sign-specific square bound includes zero when appropriate. Sums and
group reductions use explicit binary pairs. The logarithm uses range
reduction to [1,2), the odd atanh series through exponent 43, and the
same expansion at 2 for ln(2). For the omitted tail, use the exact
rational bound at 1/3, checked against the stored 1e-20. The numerical
linear solver and logarithm used to **propose** max weights and inequality
multipliers have no authority over the final bound. All rounding inside
the pricing, support and multiplier checks is handled by the enclosures.
Basic arithmetic and grouped reductions are cross-checked against rational
calculations. Independent 100-digit values exercise the root and log.

For the [support proof](FLUID_ZH.md), enclose the affine coefficients
using the four axis values and exact dates. A nonnegative schedule cannot
buy more probability mass than its per-head capacity. Use this lower
bound as well as the affine interval for the correct-token probability.
Apply monotonicity at each conditional pricing layer. The uniform checks
use all possible active heads and no chosen multipliers. At each fitted
point the separate sharper estimate uses the proposed nonnegative max
weights divided by their exact sum, theta=1/1000 and an outward upper
value of D. Check the resulting lower curvature margin at every edge.
When positive, the only support error is the propagated inactive-head
defect. Price each difference with the actual pre-expiry law. The LP
duals are re-evaluated against integer numerators and denominators. Raw
feasibility at the candidate is checked using exact binary fractions.

For the shared policy, add both transformed utilities with equal weight
and then maximize the resulting linear form on the common polytope.
Subtract that upper bound from the mean of the two separate feasible lower
prices. Positive separation excludes a common optimizer. Twice this margin
divided by 1+9/20 bounds the loss in CE units at any optimizer of the other
objective. The argument follows by evaluating the mixture at that optimizer
and bounding the derivative of the outer utility. See [the design](SEPARATE.md).
