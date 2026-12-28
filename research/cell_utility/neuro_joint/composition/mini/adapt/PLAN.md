# What can an unlabeled target prefix buy?

Keep the [omitted domains](../suffix/README.md), fifth-action cut,
previously exposed simulation archives and scoring identities. No new
source or production access. In each rotation use all fit episodes of
the other two domains as separate donors. No use of validation or score
labels to choose features, learners or thresholds.

## Target cost

Select m = 0, 1, 2, 4, 8 or 16 target fit identities, in nested order
within each deployment, with one randomly assigned trial per identity.
Use seeds 2412640 through 2412655 paired across policies. No rejection
sampling for availability. Charge the same cut inputs to both unlabeled
and labeled arms. The former receives only the first five structural
symbols. The latter additionally receives the next three categories
with archive END padding. Use no simulated reward, raw text, tool
arguments or task metadata as predictors. Score the remaining original
evaluation split, disjoint from calibration, once per deployment. Treat
these repetitions as allocations, not new independent tasks.

## Frozen policies

* From each donor learn a conditional 585-path law given the rich five
  symbols. Use [the previous hierarchy](../horizon/predict.py) with
  alpha=16. Also learn a smoothed prefix density as a product of five
  position-specific categorical distributions on 64 symbols, with
  half a count per symbol. Include equal donor output, current-prefix
  posterior with equal source weights, and the pooled no-input
  path and position-only baselines.
* Primary unlabeled arm estimates a mixture weight w from target
  calibration prefixes by maximizing the sum of log mixture densities
  minus (w-1/2)^2. Then combine donor predictions by posterior donor
  probability conditional on the current prefix. Compare the equal
  prior posterior on the very same prefixes and an arm using w directly.
  Prove uniqueness for this criterion and give a counterexample to
  recovery under conditional shift.
* With labels, fit the same target-only hierarchy, a simple target
  empirical path law (uniform Dirichlet total mass 1) and equal
  interpolation between target-only and the unlabeled arm. Also use
  fixed donor weight 4/(m+4). Primary labeled rule estimates a single
  donor weight by minimizing leave-one-target-task-out Brier over the
  interval [0,1], recomputing the unlabeled weight without the omitted
  task and fitting local frequencies without that task. Ties choose
  zero donor weight. With fewer than two calibration tasks use 4/(m+4).
  Repeat the rule with the equal-output donors to isolate the unlabeled
  contribution. Include copy-last and no-training uniform baselines.
* Transmit sufficient donor counts only, serializing the 30-bit input,
  10-bit target and 16-bit count plus priced headers. Verify exact
  reconstruction, report costs and disclosure of rare support.
  Target calibration remains local. Separate the cost of obtaining
  labels from wire size. No anonymity, network or execution claim.

Report task means of path hit and Brier, full-denominator hit and
coverage by omitted domain, exact m and the original omitted-domain
unseen combinations. Average deployment replicates before paired
task resampling (4,000 percentile draws, seed 2412656). Report the
smallest measured m with continued mean Brier improvement at all
larger measured m over the zero-target posterior, separately by
domain. At m=8 the unlabeled rule must reduce overall Brier by
>=.001 over current-prefix posterior and equal outputs, no domain
increase >.005 or hit loss >.02. The labeled rule must separately
meet the same criteria over local-only and the unlabeled rule. Report
all failures, stronger controls and cost tradeoffs.
