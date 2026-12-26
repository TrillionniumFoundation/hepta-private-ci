# Exact break-even curve for stopping on paid observations

Retain the two observation trees and both spending caps from
direct_poll_tree, same preloaded airline records, lag measures,
charge definition and immediate no-feedback baseline. For this
analysis impose no additional per-world loss floor. Measure utility in
milli-success units and charge the same nonnegative price p to each
extra wire byte and dependent poll round. The three previous prices
can miss profitable or infeasible ranges. Compute every upper-hull
segment of the information-constrained objective for all p>=0.
Separate the best single evaluation-fitted fixed stop and the more
optimistic per-world reselected cut. Report the critical price below
which positive mean gain is possible, and where the earlier fixed
training selection lies.

Use exact integer and rational arithmetic. Prove the upper hull
composition over public branches and independently verify the
critical price by a sequence of weighted-gain optimizations or an
equivalent sharp upper and lower certificate. Check all previous
price probes. Evaluate a support policy at zero, one half and at
the break-even boundary, including actual wire bytes, rounds, worst
individual loss and fraction of weighted worlds with gain.
Verify on small literal scenario trees. This is another retrospective
bound using no new outcomes, with no deployment recommendation.
