# Finite two-parameter feedback learning, TRAIN/VAL only

Prerequisite evidence is 59e8b7689e34cb7dc465be5573844df2247eaed2.
This protocol is fixed before any finite update. It follows the six observed
common cones; it does not relabel the diagnostic as unseen confirmation.
No new population is generated. No old UNKNOWN confirmation is rerun.

## Fixed model and equal opportunity

Keep the source-defined effective self/cross Frobenius-orthonormal basis from
feedback_plane. The original effective R is fixed, including the ordinary
linear model's old normalization. Never renormalize R or the two directions
after a parameter update. Both eta coordinates are trainable for every backend.
The common absolute matrix radius is .2; this is not an equal relative radius.
Recompute the two-dimensional direction after every accepted iterate, so this
is not a scalar search on a line chosen from the initial observation.

Keep the two hidden seeds, three backends, first 64 original TRAIN/VAL instances,
times .8/1.4/2, internal dt .025/.0125, 26-feature zero-intercept response head,
104 head coefficients, original scales, original principal-26 metric, ridge
1e-4 and mesh penalty 10. No query-time feature is added. HCSN and tanh have
two real/reference states; ordinary retains its proven exact single state.
All forward, reference, eligibility, head fit, derivative and cache costs count.
The slow memory owner is unchanged and remains separate from these parameters.

## Budget and direction

For every model allow at most four iterations / accepted state updates.
At an iterate, independently encode both eligibility axes on TRAIN and VAL,
refit the exact augmented TRAIN-optimal head, and compute both implicit head
derivatives by QR/linear solves. The five loss rows are TRAIN two-world NMSE,
VAL two-world NMSE, and the full augmented TRAIN objective.

Choose the same max-min unit-circle common direction as feedback_plane. Its
angular margin must be >=.05. Independently re-encode the center with zero
eligibility and refit the head to measure repeated-execution loss differences.
Also actually encode and refit both eta +/-1e-4*d points. Their profiled central
difference must agree with the analytic directional derivative within 1e-7
absolute OR 2e-4 relative, for every loss. Strict negative direction derivatives
must exceed 10*(absolute FD discrepancy + repeat-loss discrepancy/1e-4).
These are empirical numerical checks, not a rigorous interval error bound.

Try exactly .05, .025, .0125 in order, stopping at the first accepted step.
No extra candidate grid or alternate direction is searched. Every trial gets
an actual complete head refit. All five observed improvements must exceed each
of the following thresholds:

1. 0.1 times the first-order predicted improvement (Armijo condition).
2. 10*(step*absolute directional FD discrepancy + repeat-loss discrepancy).
3. 128*float64_epsilon*max(1,absolute current loss).

Thus a near-zero slope or favorable angle alone cannot cause acceptance.
Every TRAIN and VAL time/mesh/output MSE must additionally be <=1.05 times
its original aligned baseline, plus only the same float64 floor. The maximum
individual mesh NMSE must be <=1e-4. Keep all state domain checks; the ordinary
actual proposal infinity gain must be <=.875. Recompute the HCSN feedback
bound for the actual R; a large bound is reported, never called contraction.

Stop at a nonusable cone, failed numerical direction check, three rejected
trials, radius exhaustion, or four accepted steps. Do not replace a failed
model by another seed, loosen a view, raise the radius, or train extra directions.
Retain the last accepted state (including eta=0 if none is accepted).

## Evidence and limits

Record every derivative, center repeat, FD side fit, rejected/accepted trial,
parameter norm, actual loss, per-view MSE, mesh error, elapsed cost and fitted
weight. Persist original arrays remotely with a manifest, plus a sealed small
head/parameter file. Final memory reads must be bitwise unchanged and every
actual prediction-head publication must preserve the slow owner's digest.
This is ownership isolation, not a projected full-system learner proof.

The maximum scheduled work per model is four iterations each with two axis
encodes, one center repeat, two directional FD probes and three trial points,
each on TRAIN+VAL. There are at most seven head fits per iteration, one QR and
two implicit solves. Early stopping reduces realized cost but not opportunity.
All earlier diagnostic and method-selection cost remains additional sunk cost.

Only after these actual TRAIN/VAL outcomes are sealed can a separately frozen
fresh protocol assess utility. A small TRAIN/VAL descent does not meet a 10%
task-improvement gate or establish HCSN superiority, RSI, or global stability.
