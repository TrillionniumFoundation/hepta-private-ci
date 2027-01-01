# Sensitivity to incomplete paired losses

`paired_bounds` computes what can be learned about a fixed, stratified
comparison when each loss belongs to [0, 1] and some arms time out or
never report. It uses the sibling `paired_budget` module and Python 3.11+
standard library. It neither fills missing values nor grants qualification.

## Freeze the design

Fix the endpoint, arm identities, complete roster, stratum weights, row
order, observation cutoff and handling of failures before collecting
outcomes. The caller must verify membership, ownership, timing, provenance
and immutability. Each pair needs two well-defined potential losses. When
a timeout already defines a measured endpoint under the protocol, supply
that loss. Use an unknown arm only when the endpoint remains unobserved.

`identify(weights, roster, reports, margin=0)` takes the following inputs.

* Use a list or tuple of positive stratum weights summing to one. Supply
  exact numbers as integers, fractions or rational strings.
* Each roster entry is a tuple of a unique nonempty cluster string, a
  zero-based stratum index, and a positive number of scheduled pairs.
  Include every cluster, even one that returns nothing. Each stratum
  needs at least one scheduled cluster.
* Each report contains a cluster string, zero-based pair index within
  that cluster, arm name (`baseline` or `candidate`) and loss. A numeric
  zero is an observed zero. Use `None` for a reported timeout. Omit the
  report for an absent arm. Submit each scheduled arm at most once.
* One-sided evidence favors the candidate when baseline loss minus
  candidate loss strictly exceeds the prespecified margin in [0, 1].

A synthetic example from this directory gives an interval of [-1/4, 1/4].

```python
from paired_bounds import identify

roster = [("a", 0, 1), ("b", 0, 1)]
reports = [
    ("a", 0, "baseline", "1/2"),
    ("a", 0, "candidate", None),
    ("b", 0, "baseline", "1/4"),
    ("b", 0, "candidate", "1/4"),
]
result = identify([1], roster, reports)
print(result["effect"], result["margin_relation"])
```

## Sharp bounds for the scheduled panel

For stratum h with weight w and n scheduled clusters, a row of a cluster
with r scheduled pairs receives weight w/(nr). These weights sum to one
for each arm. Let B and C be the sums of weighted observed baseline and
candidate losses. Let u and v be the total unobserved baseline and
candidate weights respectively. Then the two arm means lie in [B, B+u]
and [C, C+v]. The difference between the two full-panel means lies in

    [L, U] = [B - C - v, B - C + u].

Each endpoint is attainable by setting every unknown baseline loss to
one extreme and every unknown candidate loss to the other. Intermediate
values are attainable for continuous losses. For restricted supports the
bounds remain valid but the set of attainable values can have gaps.
The identification width W = u + v is in [0, 2]. A single observed arm
removes exactly one row weight of uncertainty. Losing an entire cluster
adds 2w/n when neither arm has any observation. The weights stay fixed
even when a whole stratum has no observations.

`all_above` means every completion clears a strict cutoff, `none_above`
means no completion clears it, and `unresolved` means both are possible.
Equality does not clear the cutoff. The finite-panel interval describes
missing information only. It requires no random-missingness or sampling
assumption. It is not a confidence interval for a population mean.

## Optional prospective analysis

Use `plan(weights, variance_caps, gap, width_cap=...)` before collecting
outcomes, then call `assess(design, roster, reports)`. The optional
`margin`, `alpha`, `beta` and `mode` follow [the budget assumptions](PAIRED_BUDGET.md).
The width cap c is a prespecified upper bound on the **total missing arm
weight**, with 0 <= c < gap. Losing both arms counts twice. It is not
the proportion of timed-out requests. The effective planning gap is
gap - c. Every loss, including each unobserved one, must satisfy the
full-data assumptions for that design.

The returned `margin_relation` compares completions with m alone.
`cutoff_relation` uses m + sqrt(a S) from the complete-data design.
The squared radius is exact. The tool rechecks the arithmetic and the
stratum counts. That check cannot authenticate the original roster.
`within_width_cap` summarizes the realized width separately.

Write T for the unobserved full-panel statistic. Since L <= T <= U,
the event that L clears the cutoff implies that T clears it. The original
single-look false-positive bound therefore still applies under its full-data
hypotheses, even when missingness depends on the outcomes. If W <= c for
every possible outcome, then L >= T - c. At the target mean m + gap,
the original power calculation with gap - c guarantees the requested
power for this conservative numerical rule. This is a sufficient design
bound. Observing W <= c on one run cannot establish the advance guarantee.
If the cap can fail, the stated power guarantee is unavailable without
further assumptions. Avoid conditioning inference on the observed mask.

Report these diagnostics separately from any requirement for complete
paired observations, independent approval, multiplicity control, retention,
cost or safety evidence. A positive numerical relation never authorizes
using an incomplete cohort in a procedure that requires complete pairs.

## Tests

The synthetic tests enumerate all endpoint completions for a small panel
with unequal cluster sizes. Run in this directory or at the repository root.

```sh
python3 -BO -m unittest -v test_paired_bounds
python3 -BO -m unittest -v tools.hcsn.pen_native_readout_20261228.test_paired_bounds
```
