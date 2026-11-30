# A common editing parameter across all rivals

The existing correlated score bound retains the shared parameter within each
49-coordinate score. Its separate score intervals can still allow an action
whose different rival comparisons require incompatible parameter values. This
component preserves that correlation between competing actions at one state.

Assume the actual score of each legal action a obeys

    |S_a(t) - (A_a + B_a t)| <= E_a

for every represented binary64 parameter t in a fixed inclusive domain, with
E_a >= 0. Terminal scores can use their original fixed binary64 word as A_a,
B_a = E_a = 0. All scores use the original smallest-action-index argmax tie rule.

If a actually wins, then for every legal rival j<a, S_a-S_j>0. For every legal
rival j>a, S_a-S_j>=0. In both cases

    S_a(t)-S_j(t) <= (A_a-A_j) + (B_a-B_j)t + E_a+E_j.

Therefore the affine expression on the right must be strictly positive when
j<a and nonnegative when j>a. Intersect all these necessary half-intervals
with the original parameter interval. An empty intersection proves that a
cannot win at any admitted parameter. A nonempty intersection is only a
necessary condition and is not an attainability certificate.

For nonzero slope the boundary is an exact rational. The Python implementation
intersects exact rational endpoints with explicit open/closed flags, then rounds
inward to the first and last represented binary64 parameter and adjusts strict
equalities by one word. A nonempty real interval may have no represented point;
that case is rejected. The parameter domain uses nonnegative word keys from +0
to 1. Negative zero is numerically equivalent to +0, not a second ordered key.

This proof never asserts that the actual floating scores are monotone. Only the
necessary affine comparison is monotone. Consequently cancellation-induced
nonmonotonic score behavior remains covered by the original error allowance.
The necessary condition also relaxes dependence between the individual rounding
errors. It retains every actual winner without claiming to characterize them
exactly.

For example, let the candidate score be zero and let two smaller-index rival
scores be t-2/5 and 3/5-t on [0,1]. Neither rival's independent interval dominates
zero throughout the domain. Winning would nevertheless require both t<2/5 and
t>3/5, which is impossible. This is information absent from independent score
interval comparisons.

Intersecting the resulting candidate mask with the previously qualified mask
can only remove impossible actions. Under the existing acyclic graph and
nonnegative transition assumptions, the original ordered upper-value DP is
monotone in its permitted action set. The new mask therefore gives an upper
bound no larger than the previous bound. If a world's complete mask is unchanged,
its authenticated previous upper-value array can be reused without a new DP.

The method does not yet impose one common parameter across *different states*;
their possible actions are still relaxed independently by the DP. It does not
prove a global optimum in the 147-dimensional weight ball. Input-envelope
validity, score-source identity, legal-action masks, original tie semantics, and
the ordered-DP assumptions remain explicit premises. The numerical helper
cannot create authority for caller-supplied coefficients.
