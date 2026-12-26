# Do training-only combinations outperform single teachers at equal event and fitting budgets?

Use the same [matched public simulations](../teacher_transfer/PLAN.md),
visibility filter, four trial IDs, split, donor order and six target
panels. These public targets and prior comparisons have been inspected.
Bind plan and source before fitting and coefficient digests before
scoring. No additional teacher queries, reward filtering, target
feedback or selection by target losses.

## Labels and comparisons

Preserve each task's exact four arms. For every target and every
seed, single-donor 1, single-donor 2, primary mixture and parity
complement each get the same m events per training task as before.
The two mixture arms each receive half from each donor within every
task. Do not combine the two mixtures. Require exact equality to
previous fitted inputs, row counts, call counts and task rosters.
Use the previous public τ² archive and prior SGD/Q8 feature map, never
the earlier A feedback.

Train five penalized linear heads. Each has an intercept penalized
along with the other coordinates. Use penalty 4 and clip predictions
to [0,1]. No scaling or search over penalties. First three heads
use direct binary targets on the 64 prior structural bits, 256 hashed
word features, or both. The fourth uses direct binary targets on the
241-coordinate Q8 design including its intercept. Fifth reproduces
the earlier 241-coordinate correction to the Q8 prior. Use double
precision throughout the first four fits. Retain the original mixed
moment equation for the fifth, with a separate double-precision full
fit to report numerical sensitivity. Require its mixed full coefficients
to reproduce the previous four arms exactly.

## Training-only selection

Make five fixed folds by the existing sorted training task index modulo
five. All teachers and trials for each key stay together. No training
prediction may come from a fit including its own task. Form an out-of-fold
matrix P of the five clipped forecasts for each arm and seed. Give every
task equal total weight and every event in a task equal weight. Use
these forecasts to pick the head with smallest Brier (earlier index on
ties) and to fit a simplex mixture minimizing

$$
\sum_j w_j(P_j a-y_j)^2+10^{-4}\lVert a-\mathbf{1}/5\rVert^2,
\quad a\ge0,\quad \mathbf{1}^{\top}a=1.
$$

Enumerate all 31 nonempty supports. Check the full KKT conditions and
compare to individual vertices and the uniform mixture. Fit all five
heads on the full training part for deployment, keeping the selected
index and mixture fixed. Include the uniform mixture and training event
call rate as controls. Never use evaluation labels to adjust coefficients.

## Evaluation and costs

Aggregate single binary Brier and strict >.5 hits over all eligible
events per target task, then average tasks and seeds equally. Compare
the primary mixture stack with the first single teacher's stack, second
single teacher's stack, and the primary mixture's original residual head.
Use 10,000 paired task bootstrap draws and .025/18 per tail over these
18 comparisons. Report all panels and the complementary mixture. Test
improvement over both single teachers and the residual reference on
every panel, point and interval checks separately. Report changes of
sign with parity, selection and static uniform baselines. Include
training selection weights and possible failure of transfer.

Run identical searches and refits for every arm. Recompute projections
without sharing across arms and seeds. Within each arm share static
features for the folds and final fits. Account for common archive
processing separately from per-arm projections, five folds, constrained
combination, full refits, mixed-vs-double audit, and held-out scoring.
Report parameter counts, matrix solves, internal projection bytes,
selection overhead and individual model costs. A favorable comparison
with a prior single head alone does not establish a teacher mixture
effect. No generalization or adoption claim.
