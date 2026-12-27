# Stress the narrow ex-post fixed-weight incompatibility

[The local-gate study](../local_gate/README.md) found that the smallest
maximum excess was 0.001071649, only slightly above its +0.001 Brier
tolerance. Audit the scope of that finite-data statement. Do not claim
a fresh prediction test or update any estimator.

Use only the exact three simulation objects, tasks, eight allocations,
four physical layouts per allocation, and nine equal or small cells
from local_gate. Reconstruct the baseline and six-bit Ward component
from original fit-only packets and local validation. No new shared
statistics. Freeze before projecting score tasks. Check the reconstructed
mean Brier and hit at all five original fixed weights and the quadratic
risk coefficients and minimax values against the earlier results file.
Count the original full serialized peer bytes for Ward. Use no external
or private data.

## Sensitivity of the fixed-family Brier lower bound

Recompute every reference after a perturbation. The target for each cell
is the best Brier among pure refit, pure Ward and fixed half. Also repeat
with its own best continuous constant. Report intersection, minimax excess,
witness and binding cells for the original sample. Use a separate
vectorized interval calculation checked against the prior bisection.

* Remove one entire score identity at a time across every occurrence in
  its domain, keeping all other tasks. Do not identify individual tasks.
* Omit one matched assignment at a time and one layout index at a time.
  Also report per-assignment, per-layout and individual deployment results.
* Pair 4,000 whole-task bootstrap draws within domain, with independent
  domain draws from seed 2412267. Reuse the same drawn identities for
  balanced, concentrated, small, all layouts and assignments. Report
  descriptive quantiles and fraction of draws with no common constant.
  Do not equate this fraction with a posterior probability or a p-value.
* Repeat the task draws with paired assignment resampling as a layout
  sensitivity check, using assignment seed 2412434 and all four layouts
  of every sampled assignment. These are simulation assignments, not
  new independent participants.

## How much do hit constraints matter?

For the original aggregate and individual deployments compute the
fixed-weight Brier and hit constraints on the predeclared grid 0, .001,
..., 1. Preserve the tie-as-miss rule. Require every cell within 0.001
Brier and 0.5 percentage points hit of each of refit, Ward, half.
Use monotonic per-row threshold crossings, verify direct scoring at
fixed control values and report finite-grid limits separately from
continuous Brier statements. Do not label any grid value selected after
scoring a learned predictor or treat repeated assignments as new tasks.
