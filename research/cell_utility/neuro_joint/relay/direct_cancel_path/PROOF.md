# Joint path certificate without enumerating label schedules

Use the same scalar ridge policy as direct_cancel_reach. Write x
for the projected state before an event and x' after the decision.
Pay p n for acquiring its label. The event's gain relative to the
initial h, before its own fee, is

    f(h)−f(x),    f(x)=c x²−2g x.

Let [l,r] denote the exact projected prefix interval. Suppose the
gain of any subsequent attainable suffix starting after this event
is bounded by s x' + b. The induction base is zero. Importantly
s and b are common to every attainable hidden state with that
coordinate. They can depend on the full retrospective audit.

## One backward step

If no label is acquired then x'=x. If one is acquired, direct_cancel_suffix
puts x' between x and clip((x+g)/(1+c)). Before clipping, the latter
displacement is (g−c x)/(1+c). Since clipping can only attenuate a
movement from x in the unit interval,

    s(x'−x) − p n * buy <= max(0,s(g−c x)/(1+c) − p n).

This inequality also holds when s and the displacement have
opposite signs. Its right-hand side is convex and piecewise affine
in x. Bound it above by its chord on [l,r]. For a point interval
use its exact value as a constant. The current gain is concave.
Use its tangent at any z in [0,1] as another upper bound,

    f(h)+c z² + 2(g−c z)x.

Adding these bounds to s x+b yields an affine majorant valid for
every feasible history. If the slope is rounded from a to A, the
largest missing offset over this interval is the maximum of
(a−A)l and (a−A)r. Add this correction and round the constant
toward positive infinity. Both endpoints are checked exactly.
The grid is 10^−12. Induct backward to the fixed start x=h.
Every upper bound thereby applies simultaneously to all schedules
in this receiver stream, even under fully adaptive selection.

## Search for witnesses

Two fixed tangent choices are the initial h and the midpoint of
each prefix interval. A third uses a feasible retrospective path
that buys exactly when the known effect of updating on all later
requests at the old and new constant weights exceeds the fee.
For this path, compute the backward certificate. During a forward
pass, buy if using the actual update at the current state would
raise the affine continuation by more than the price. Repeat the
backward and forward passes three times, updating the tangent points
to the last feasible path. The final lower bound is the largest of
all these actual path gains, the best singleton or empty path, and
the all-label and quarter-label replays. The final upper is the
smallest of the five backward certificates and the previous bound.
All candidate path scores charge every acquired label. Their choice
is outcome-aware. A positive hindsight gain is not an online finding.

Distinct receiver streams have no common purchase budget. Add their
respective lower and upper bounds before comparing against the best
fixed baseline across the panel. Intervals are exact rational values
before reporting nearest trillionths. The static comparison uses
two separately rounded quantities. Margins of magnitude greater
than 10^−12 have unambiguous signs.
