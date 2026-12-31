"""Exact order analysis for bounded edits of one frozen quadratic objective.

This is a reference arithmetic helper, not a publication or reward authority.
It reuses the existing bounded, word-exact quadratic input validator/selector.
The order condition is quadratic in candidate count after interactions exist;
the reused reference selector still enumerates at most 256 subsets.
"""
from dataclasses import dataclass
from fractions import Fraction as F

from joint_edit_interference import MAX_EDITS, rational, select_joint_edits


@dataclass(frozen=True)
class PublicationOrderAnalysis:
    net_single_gains: tuple
    interaction_matrix: tuple
    worst_marginals: tuple
    worst_predecessor_masks: tuple
    algebraic_every_order_non_decreasing: bool
    algebraic_every_order_strictly_increasing: bool
    every_prefix_in_word_range: bool
    coordinate_minimum_words: tuple
    coordinate_maximum_words: tuple
    full_batch_words: tuple
    full_batch_quadratic_gain: F
    full_batch_incremental_lower_bound: F
    common_cost_upper_bound: F
    full_batch_total_lower_bound: F
    quadratic_order_gate: bool
    checked_subsets: int


def analyze_publication_order(matrix, linear, baseline_words, edit_words,
                              per_edit_cost_upper_bounds, *,
                              common_cost_upper_bound,
                              scale=1 << 24,
                              minimum_word=-(1 << 31),
                              maximum_word=(1 << 31) - 1):
    """Analyze every ordering of whole, baseline-relative edit deltas.

    J(w)=w.T A w/2-b.T w. Each cost is a supplied additive surrogate in
    J's units. The common cost is charged even for the empty published set.
    If actual costs are not exactly additive, order monotonicity refers to
    this conservative surrogate, not to actual successive cost differences.
    A valid global bound Cost(S) <= common + sum(cost_i for i in S), for
    every S, is an external premise. Inputs are not source-authenticated.

    Every candidate is applied once as a whole delta, without clipping,
    rebasing, reoptimization or coordinate changes. The output addresses
    this fixed quadratic objective only. It does not establish Circuit
    stability, deployment permissions, persistent atomicity or task quality.
    """
    baseline = tuple(baseline_words)
    edits = tuple(tuple(row) for row in edit_words)
    count = len(edits)
    if count > MAX_EDITS:
        raise ValueError("too many candidates")
    costs = tuple(rational(x) for x in per_edit_cost_upper_bounds)
    if len(costs) != count or any(x < 0 for x in costs):
        raise ValueError("one nonnegative additive cost per edit required")
    common = rational(common_cost_upper_bound)
    if common < 0:
        raise ValueError("common cost must be nonnegative")
    subset_costs = tuple(
        sum((costs[i] for i in range(count) if mask & (1 << i)), F(0))
        for mask in range(1 << count)
    )
    reference = select_joint_edits(
        matrix, linear, baseline, edits, subset_costs,
        common_cost_upper_bound=common, scale=scale,
        minimum_word=minimum_word, maximum_word=maximum_word,
    )
    cross = reference.interaction_matrix
    singles = tuple(reference.single_edit_gains[i] - costs[i]
                    for i in range(count))
    predecessors = tuple(
        sum(1 << j for j in range(count) if j != i and cross[i][j] > 0)
        for i in range(count)
    )
    worst = tuple(
        singles[i] - sum((max(F(0), cross[i][j]) for j in range(count)
                          if j != i), F(0))
        for i in range(count)
    )
    lower = tuple(baseline[j] + sum(min(0, row[j]) for row in edits)
                  for j in range(len(baseline)))
    upper = tuple(baseline[j] + sum(max(0, row[j]) for row in edits)
                  for j in range(len(baseline)))
    in_range = all(minimum_word <= lo <= hi <= maximum_word
                   for lo, hi in zip(lower, upper))
    if in_range != (reference.word_range_refusals == 0):
        raise ValueError("word-envelope and exact reference disagree")
    full_words = tuple(baseline[j] + sum(row[j] for row in edits)
                       for j in range(len(baseline)))
    raw_gain = sum(reference.single_edit_gains, F(0))
    raw_gain -= sum((cross[i][j] for i in range(count)
                     for j in range(i + 1, count)), F(0))
    incremental = raw_gain - sum(costs, F(0))
    total = incremental - common
    non_decreasing = all(x >= 0 for x in worst)
    strict = bool(count) and all(x > 0 for x in worst)
    return PublicationOrderAnalysis(
        singles, cross, worst, predecessors, non_decreasing, strict,
        in_range, lower, upper, full_words, raw_gain, incremental, common,
        total, bool(count) and non_decreasing and in_range and total > 0,
        reference.feasible_masks + reference.word_range_refusals,
    )

