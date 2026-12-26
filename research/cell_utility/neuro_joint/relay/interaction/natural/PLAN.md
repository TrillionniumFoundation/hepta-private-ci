# Can natural task labels choose a reusable topology?

The [four-corner study](../PLAN.md) selects pairs by missing contrast on a
synthetic distribution. Here use unmodified SGD conversations throughout.
This is an exploratory comparison on the same exposed data, with the
selection rule fixed before the new score. Do not use test, dev, future
fields or identities to construct an inference feature. Split A and B and
eight blocks as in [the first relay](../../PLAN.md).

## Selection on A

Divide A conversations into two roughly equal folds by a permutation of
the ordered dialogue indices, NumPy default RNG 2412850, alternating
fold assignment. For each direction, use only the fitting fold to
fit the four scalar local projections per endpoint and to center and scale
them. As before, each local model is ridge with penalty 4, including
intercept. Fit a global ridge at penalty 4 on the original 320 inputs
and intercept and on 16 pairwise products per enabled edge. Fit by steps
but on the opposite fold score **unclipped squared error averaged equally
by dialogue** so the exact scores can be calculated from second moments.
Pool by count of validation dialogues. Evaluate three graph families.

* One edge at a time, subtract its validation loss from the additive
  baseline, and rank all 28 gains, lexicographic ties. Use top 4, 8 or
  16 unrestricted edges. The main unrestricted candidate is top 16.
* Score 2,520 undirected rings by the sum of the gains on the 16 pairs
  of circular distance at most two, reversing the sign for loss ranking.
* Refit and score all 2,520 ring masks on both directions. Compute by
  exact block elimination, checking direct refits. Choose the minimum
  pooled risk as main candidate, resolving ties by ring index. Keep
  the worst as a diagnostic. Examine stability between fold directions,
  regret of the marginal rule, and all masks' risk range.

## Refit on B and held-out scoring

Freeze topology on A, refit all projections and score coefficients from
scratch on B. Include the additive and full 28-pair references. At each
budget use 12 random edge subsets sampled without replacement within a
subset. At 16 add the numeric ring, the ring selected by synthetic
contrasts in the previous study, and 12 uniform random rings. Use RNG
2412851 for controls. Report training effort, state and cross-endpoint
payload. To realize the product score, each endpoint transmits four
little-endian float32 local scores once per oriented incident output
edge. Orient to minimize maximum send or receive degree and report the
maximum. Aggregate eight partial scalar scores centrally as float64.
Compare the decoded predictions against a centralized float64 calculation.
Simulate communication in memory. Do not claim network timing or security.

Use clipped probabilities for test, the previous dialogue Brier, hit,
step balanced accuracy, half-panel Brier, and paired dialogue bootstrap
(4,000 draws, RNG 2412852). Average losses across random controls. Report
both directional variable-cost and equal-cost comparisons. At 16 pairs
a selected exact ring must reduce mean Brier by .001 versus each of
numeric, synthetic, mean random ring, mean random subset, additive and
top 16, with all corresponding two-sided 95% Brier upper bounds below
zero. Independently, the top 16 must beat numeric, synthetic, both random
families and additive by .001 with upper bounds below zero. Treat these
as conjunctive exploratory gates. Both require maximum absolute probability
change due to the chosen wire below 1e-5. Report 4 and 8 comparisons
against their equal-size random subsets, and comparisons against the more
expensive all-pair probe without turning them into retrospective targets.
No extrapolation to actual user adoption or emergent specialization.
