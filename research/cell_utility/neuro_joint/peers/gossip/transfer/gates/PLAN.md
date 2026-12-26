# Can local cross-fitting decide when a learned group helps?

Retrospective extension of [statistics](../statistics/README.md). Use exactly
its three pinned public simulation archives and the same 92 fit, 93 validation
and 93 previously scored tasks. No new archives or independent confirmation.
Retain balanced and concentrated-fit ownership, balanced local validation,
48 receivers, one canonical plus three paired permuted tree layouts and
eight allocation seeds 2412410 through 2412417. Repeated assignments and
the four trials of a given task do not create independent tasks.

## Freeze clocks and predictors

Build all peer packets and groups from fit priors only. Never export local
validation inputs, labels, losses or decision weights. A receiver has at
least four distinct validation tasks and one of its own trials per task.
For each receiver hold out one entire local validation task at a time.
The baseline for this fold refits the unchanged hierarchical predictor
on that endpoint's fit rows and all its other validation tasks. Separately
fit each candidate on the same other validation tasks, using fixed fit
priors, unchanged local fit-prefix counts and the previous validation
objective. A candidate sees the held task's inputs only for forecasting.
Compute held losses only after predictions, averaging rows within each
task and assigning every held task equal weight. Other receivers never use
validation in the messages, even if they own another trial of that task.

The main candidate is Ward. Also fit the same costing random grouping
with the previously fixed 32 draws, the three-summary constrained mixture
and local-only per-slot calibration from [statistics](../statistics/PLAN.md).
The latter uses the number of remaining tasks inside each fold. Repeat all
methods with all local validation tasks for the final frozen prediction.
Keep unassisted fit-only, refit, all-peer full, pure Ward, pure random,
summary, local calibration and the 50-50 Ward/refit blend as controls.

## Local gates

For each candidate let p denote held refit predictions, d candidate minus
refit, y the corresponding response, v the number of validation tasks.
Expectation below is the task-balanced held average. Define A = E[d²]
and B = E[d (y - p)]. The task risk of weight a relative to refit is
A a² - 2 B a. Use these frozen choices, with no outer score selection.

* Hard gate uses weight one iff 2 B exceeds A.
* Loss-weighted gate uses logistic(8 v (2 B - A)).
* Primary continuous gate uses clip(B / A, 0, 1), zero if A <= 1e-14.

Combine final forecasts as refit plus weight times the final difference.
Charge the entire peer protocol even for zero gate weight. Report actual
serialized sizes, number of local folds and solves, weight distributions,
and why an offline feed does not establish production benefit. Use only
serialized protocol replays for the already pipe-tested transports.
Freeze all weights and predictors before projecting score rows.

## Decisions and paired checks

Score like the previous study, with equal tasks and receivers. Include
concentrated small, large and fit-trial-weighted strata. For both allocations'
equal endpoints and the concentrated small group (nine domain/stratum cells)
require continuous Ward to stay within +0.001 Brier and 0.5 percentage
points hit loss of refit, pure Ward and their fixed half blend in every cell.
Charge at most 14,523 peer bytes. Report every failure and sensitivity by
allocation and layout. Keep full selection and the other controls visible.

Separately flag evidence for selecting organized peers in a cell only
when continuous Ward beats refit and the matched continuous local-only,
random and three-summary gates on all four comparisons. Require negative
mean Brier differences, task bootstrap 95% upper endpoints below zero,
two-sided exact sign tests adjusted by Holm across all 36 comparisons
at 0.05, and no hit loss greater than 0.5 percentage points. Pair by
whole score task after averaging trials, assignments, layouts and receivers.
Use 4,000 bootstrap draws with seed 2412267, count absolute differences
within 1e-12 as ties in sign tests. Show wins, ties, intervals and adjusted
values. The sign test concerns directions under independent fair signs,
not magnitude, and shared historical tasks limit that interpretation.
These are descriptive stress tests on exposed simulations. Even positive
results cannot establish that any particular topology is necessary.
