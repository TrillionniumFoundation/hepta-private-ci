# Can a few paid support tasks repair the exposed telecom shift?

These two ordinary telecom op streams are now exposed. Keep their teacher
prompt and shared-task caveats in [the overlap record](../direct_telecom/EXPOSURE.md).
No newly queried teacher or fresh holdout. Use the same 114 sorted task
keys and the same teacher-visible projection as the prior test. No reward
selection. Teacher labels, including out-of-domain ones, are used only
as described below. No external sends or storage of individual traces.

## Split

Reserve the middle 50 tasks as a common evaluation subset. For each
teacher independently use the first 8, 16, 32 sorted tasks, then in a
separate experiment the last 8, 16, 32 in reverse. An alternative route
is never selected based on the scores. Never cross teachers within a
fit. Keep the first 32 eligible support events per task at most, ordered
by position then trial. Evaluate **all** eligible events for each middle
task. Pool events within a task, then give tasks equal weights. Assign
each whole support task to one of eight owners by position modulo eight.
Use owner zero as root. Disclose actual support counts, endpoint sizes,
teacher call rates, and exact user token history overlap. No tuning.

## Models and controls

* Keep all 12 source configurations, including duplicate weights, of
  the previous tight solution frozen. Report the source/order split as
  well as the average of their losses. No merging of probabilities.
* Primary cheap adaptation. Shift that model's clipped probability by
  the task-mean residual of the support labels, then clip. Retain a
  same-price direction-free task prevalence prediction, a constant .5
  and a plain event-rate intercept. As a negative control flip support
  labels in the shift rule. Never invert evaluation labels.
* An affine least-squares calibration uses task weights, slope in [0,1],
  unpenalized intercept and final clipping. The slope-zero fallback is
  the task prevalence. Show why it cannot lose to the task prevalence
  or the shift on the **unclipped affine training objective**, and how
  this can still fail for clipped predictive loss.
* Compare fresh full ridge (penalty 4 including intercept), and the same
  on only the first 17 columns including intercept. Fit on the exact
  same support rows with the original event-weighted objective. Transmit
  the least expensive of the original four row packets per remote. Also
  try one cold distributed plain solve under the original price rule,
  reporting any unfunded attempt without spending it or adding credit.

Compare shift to frozen, equal-byte task rate and fresh full ridge for
each teacher, support size and direction. Average the 12 loss differences
within each of the 50 tasks. Use 20,000 paired task bootstrap draws with
seed 24123119 and tails .025/36, applying the same draws across panels.
Strict success requires negative upper endpoints for all 36 differences.
Retain failure counts, secondary variants, hits at strict >.5, and
cross-source spread. Conditional intervals only. The support sets for
the two orders differ, so this is not a pure test of order.

## Costs

In a trusted in-memory replay charge all seven framed uplinks, model
or calibration broadcasts and receipts. Each support count fits the
existing count field. Model calibration assumes a version already
resident, then separately price one full model pre-load and seven
confirmation frames. Charge no hidden remote statistics for the
scalar methods. Price the control ridge return in full binary64 using
its actual number of active columns. No evaluation labels or scores
enter adaptation. Separate CPU/wall for construction, fits and scoring.
Freeze the code before the study. Repeat non-clock comparisons exactly.
