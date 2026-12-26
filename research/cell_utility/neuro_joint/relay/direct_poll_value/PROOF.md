# Hindsight profit and uniform cover on a finite delay partition

Use the joint trace partition frozen by direct_poll_curve. The delay is
common to both held domains and orders remain fixed within each piece.
For a policy compared with a no-feedback control, let g be the success
count change minus one tenth the switch-count change, b the incremental
wire bytes, r the additional dependent decision-poll rounds and c the
change in the sum of archived agent and simulated-user charges. For
nonnegative prices x,y,z the profit difference on this piece is

    g − xb − yr − zc.

The two controls use one byte per assignment and two sessions of 33
control bytes. The longest jump must stay under 70 in the chosen routes.
No control reports are required. The charged-key scenario adds 32 bytes
per task only to the keyed policy. Unpriced processing and setup, if
positive, make these inequalities optimistic. Rounds here are counts
of dependencies, not a physical time estimate.

The best hindsight profit is the maximum of these affine functions.
Discard a vector only if another gives at least as much gain and at
most as much of each cost. This is safe even when c is negative.
Applying the same rule to negated vectors recovers a list sufficient
to find the minimum over every delay. The lists can include vectors
that never strictly determine the maximum or minimum. For any price
triple the first list gives an existence check and the second a
uniform check. A single vector with g nonpositive and c nonnegative
prevents strict uniform gains for any permitted triple.

At z=0 every row with g positive and b,r positive contributes the
condition x < g/b − y r/b. Price x can be nonnegative only while the
right hand side is positive. Intersect each line's dominance interval
against all others, starting at zero and ending at g/r. Retain only
positive-length pieces. Duplicate lines are collapsed, and linear
continuity handles ties at endpoints. The union reaches y=max(g/r),
where a tie but no strict improvement is possible. At y=0 its
intercept is max(g/b). If every g is nonpositive there is no strict
gain at nonnegative prices with z=0. At half of both separate
intercepts together, every row pays at least half its gain on each
component, so strict improvement is impossible.

Measures at the axis and joint probes are obtained directly from all
historical intervals, including those discarded from the extremes.
Only the first includes its left endpoint. A singleton at zero can be
an extreme without increasing the measured width. These widths are
geometric and cannot be interpreted as deployment probabilities.
No action or price is selected for deployment from these outcomes.
