# Candidate correction before refusal

This follows [one fixed proposal per step](SCREEN.md). All these public
development examples and their aggregate outcomes have been seen. Keep
the same disjoint training/calibration/assessment groups, the same input
projection and the same trained upstream score functions. Measure whether
a cheap alternative proposal set can close the observed 80 percent precision,
10 percent nonempty recall gap. No executing a proposed action.

For every original positive gate prediction, enumerate two providers,
four key sets and two value policies exactly as in [the original study](PLAN.md).
Drop incomplete proposals and deduplicate normalized objects within the
step. Retain all provenance bits. Do not use any teacher object in this
process. Rank by the original 55 features plus 16 provenance indicators,
reciprocals of total distinct proposals and fields, agreement counts, and
within-step peer support for the pair, key set, matching fields and values.
Include obvious bounded indicators of how much information was available
for matching optional keys. Freeze exact feature code before scoring the
assessment set. Train one shared ridge with value 4 including the bias,
the primary using upper triangular products, a control with original
features only, and one with all features and no products. Penalize
ambiguous steps no more than unambiguous steps in the loss, by giving
each of k distinct objects weight 1/k. Only one proposal can be offered.
Reject a tie at the top if the two normalized objects disagree.

Choose one global cutoff by the same largest complete calibration prefix
of at least 30 and precision at least .85. Report empirical precision
and recall on all assessment groups and lower .025 quantiles from the
same 10,000 dialogue resamples as the fixed screen. Pass only if both
bounds reach .80/.10. Check corrected proposal versus spoiled original,
remaining unattainable exact calls, exact answer ceiling on this set,
and max recall of the scored thresholds at .80. Include paired resampling
of net score (correct − 4 wrong) versus the previous frozen product
screen. Require a positive .025 paired lower quantile to claim incremental
utility. Do not change penalties or coverage after scoring.

As an independent sensitivity test apply the original ranking restricted
to originally complete objects including those for which a new candidate
is preferred. Do not take the best of conflicting methods using the label.
Do not publish examples, individual scores, weights or priors.
