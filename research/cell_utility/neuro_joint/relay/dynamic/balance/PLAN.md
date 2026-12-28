# Can balancing restore request-dependent circuit utility?

Follow-up to [dynamic](../PLAN.md). The original hard gate put fewer
than 5% of test decisions in its minority direction for two of three
seeds. Earlier applications have already used SGD train and test.
Retain exactly those two splits, the previous frozen A controllers,
stride inputs, per-dialog evaluation, training allocation, B refit
seeds, optimizer and 10 epochs. No dev access, no new sources, no
adjustment using B or test frequencies.

## Controller interventions

Preserve each original 320-vector of local voting weights. Replace its
one intercept by minus the median of summed unbiased votes on A. Apply
to every step independently at B and test, with no lookahead. This
changes both the shared probability and threshold, so compare against
both fixed directions with the same recentered probabilities. Preserve
ties at the threshold in the reverse direction, report actual imbalance
and do not split ties using identity or a later step.

Repeat with two controls: cyclically relocate local 40-vectors by one
endpoint before recentering on A, and independently fit one logistic
projection by labeled BCE on A using the same A minibatches, zero
intercept at initialization, original vote initialization and Adam
schedule. Recenter this logistic fit on A by the same rule. Reuse
the original controller's byte-verified checkpoint. No extra parameter
for the threshold: the learned intercept is replaced. Charge the A
vote scans, as well as vote and broadcast traffic for each evaluated arm.

## Matching

For each controller and each original seed, train fresh B weights for
dynamic, fixed forward, fixed reverse, frequency-matched independent
random direction and one-round parallel transfer. Also train the dense
shared-context control for the primary recentered controller. All graph
arms consume 320 bytes and 1,959 fitted scalars, of which 321 are
frozen. Only the chosen path executes. Reproduce the prior unbalanced
scores as comparison. Separate routing gain from context gain using
the difference between dynamic and the mean of the two matched fixed
risks, both before and after recentering. Averaging risks does not
ensemble predictions.

## Test

Primary is the recentered original controller. Require 35% to 65%
reverse usage in each test seed. Require mean per-dialog Brier at least
.001 lower versus both matched fixed directions, random, parallel,
the matched dense control and the original unbalanced dynamic. Require
at least .001 improvement in the routing gain against average fixed
risk relative to the unbalanced and the relocated controllers. Report
all failures, input distribution effects, turn-balanced accuracy, dialog
hit/Brier, and paired intervals using 4,000 dialog resamples after
averaging seeds (seed 2412834). Freeze fitted digests before test.
Such a pass would still concern model partitions and simulated service
decisions, with no real user, network or task-execution claims.
