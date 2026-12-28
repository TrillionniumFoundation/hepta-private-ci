# Where does the fixed mixture's apparent gain come from?

Use exactly [adapt](../adapt/PLAN.md) with its two reconstructed donor
frames, fifth-action histories, target fit selections, no retries, 16
paired calibration allocations and omitted-domain test rosters. This
is a post-result decomposition of the fixed rule's strongest observed
case, m=16. Also trace m=0,1,2,4,8. No new sources, validation, routing
hyperparameters or use of score labels to design groups.

## Matched comparisons

Every mixed arm receives identical donor bytes, local prefixes, local
three-action calibration labels and evaluation inputs. Hold fixed the
same target-only hierarchy L, donor weight w=4/(m+4), float64 arithmetic,
lexicographic path choice and Brier measure. Write every output as
(1-w)L + wQ. Only Q changes.

* No signal: Q is uniform over 585 paths. Compare unmixed L separately.
* Background: use donor empirical path frequencies with uniform prior
  mass one, donor position-only frequencies, pooled hierarchy root
  (add one per path), and the mean output of the full pooled predictor
  over the donor inputs weighted by training occurrence (B).
* Condition on the current rich prefix using one pooled donor
  hierarchy (P), then train two hierarchies separately and average them
  (E), then estimate the prefix-mixture weights from the very same
  unlabeled inputs and route by the same posterior as adapt (R).
  Include the prior-only weighting arm and the current-prefix posterior
  under equal priors. Check R and L against the preceding study.
* At m=16 generate 16 pre-fixed counterfactual donors (seeds 2412657
  through 2412672). Shuffle target triples **within each donor** to
  break conditional association, preserving donor-specific marginals.
  Separately shuffle whole (input,target) observations between donors
  while preserving the joint pool and group sizes. Use only already
  reconstructed donor rows, no new messages. Refit P, E and R with
  identical target inputs and weight. Verify exact preservation of
  required statistics. Score randomizations separately then average,
  never ensemble their probabilities.

## Attribution and decision

Report task-weighted path hit and Brier, full-denominator coverage,
per-domain results, unseen-combination outcomes, total charged bytes
and cheaper standalone background formats. Give exact paired Brier
increments along L to mixed B to mixed P to mixed E to mixed R,
including the linear and squared-difference terms. Distinguish the
effect of moving toward a background law, conditioning, training
separate models, and routing. These depend on this path of comparisons.
Use 4,000 task resamples with seed 2412673 after averaging allocations.
Disclose the non-independent nature of shuffles and deployments.

Require m=16 routed R to reduce aggregate Brier by >=.001 over every
nonadaptive background, pooled, and equal-source arm, no per-domain
increase >.005 or path hit loss >.02 relative to those controls, and
to beat the mean routed score of both shuffles. Check pure L too.
Do not claim an organization benefit from a gain over L alone.
