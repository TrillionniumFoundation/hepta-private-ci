# Fixed axes with one large endpoint and little local validation

Exploratory stress test motivated by [the Ward reassignment result](../robust/README.md).
Use only the same three pinned simulations and the frozen 92 fit, 93
validation and 93 score task sets. No new corpus or independent test.
Never move validation trials to fit or score. Do not read score panels in
this run until all fitted models, cluster memberships and policies freeze.

## Allocation

Use eight new assignment seeds 2412394 to 2412401 and four tree layouts
per seed (canonical plus three independent permutations). Pair all
methods by layout. Keep each historical trial exactly once. Per domain
there are 16 receivers. Independently shuffle the fit and validation tasks
and choose a heavy logical owner independent of values. For a concentrated
split, give each of the other 15 owners one trial from a different one of
the first 15 tasks. Select the trial uniformly by seeded draw. Give all
remaining trials, including other trials of those identities, to the heavy
owner. It receives 49/64 or 137/152 fit trials. Validation weighting is
equal per distinct task and then per trial within the task.

* Balanced reference. Use the previous near-equal shared-task rule for
  fit and validation.
* Concentrate fit only, keeping balanced validation.
* Concentrate fit and validation on the same heavy endpoint.
* Missing validation. Start from concentrating both, move eight of the
  small owners' sole validation trials to the heavy owner. Keep fit fixed.

The same trial is never given to two owners. Distinct owners may see the
same task identity. Changing random seeds does not increase sample size.

## Fully specified policies

Primary comparison uses fixed-coordinate tree versus full with the same
nonnegative validation objective, ridge and costs as before. With no
validation, define both validation moment vectors to be zero, so both
optimizers return the local prior. Separately measure a zero-validation
fallback mixing half the mass into the mean of other reported centroids,
weighted by their remaining counts. Never infer transfer from two methods
that both return the local prior. Keep Ward, matched random merging, local,
local refit and both count-only policies.

Let v be the number of distinct local validation tasks. Freeze these
additional controls before reading outcomes. For v below two, one policy
disables assistance and returns local, a second uses local refit on both
splits. Otherwise both return the original fixed-axis forecast. A smooth
policy mixes the fixed-axis posterior with the no-help local prior using
axis mass v/(v+1). A second uses the same mass and local refit. These
rules use training-side counts only. Do not choose among them using
test labels. Always count the full tree traffic, even when a recipient
disables assistance. Do not equate refusing help with withholding data.

Score each endpoint on all prior exposed trials in its domain as in the
Ward robustness study. Report equal-endpoint and fit-trial-weighted
results, also separating heavy, small, single-validation and missing
validation cohorts where applicable. Use paired whole-task intervals,
4,000 draws and seed 2412267. Check live 48-process tree outputs for the
canonical first assignment of each regime and itemize conditional fallback.

Primary descriptive gate requires raw fixed-axis mean Brier increase at
most 0.001 and hit loss at most 0.005 versus full in every domain of all
four regimes, and no more than 14,850 peer bytes per deployment. Also
require the same tolerance on the active receivers alone in the missing
validation regime. Report deployment sensitivity, small-client outcomes
and all failures. No population equivalence, online utility or privacy claim.
