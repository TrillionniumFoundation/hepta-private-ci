# Planning a paired comparison with independent clusters

`paired_budget.minimum` plans a single, fixed comparison of two frozen
systems. It reads design parameters only and returns a JSON-compatible
dictionary. It makes no evaluation, qualification or deployment decision.
Python 3.11 or later is sufficient. The module uses the standard library.

## Example

Run in this directory. All numbers in this example are hypothetical.

```python
from paired_budget import minimum

plan = minimum(
    weights=["1/2", "1/2"],
    variance_caps=["1/400", "1/100"],
    gap="1/50",
    margin="1/100",
    alpha="1/20",
    beta="1/5",
)
print(plan["min_total"], plan["counts"])
```

This design targets a mean improvement of 0.03, including a required
margin of 0.01. The independent cluster counts by stratum are 190 and
379, for a total of 569. Both variance caps are assumptions about the
paired difference **after** averaging within a cluster. They correspond
to standard deviation bounds of 0.05 and 0.10. They require independent
justification before use. The default single-look risk of a false claim
is at most 0.05. Power is at least 0.80 at the target under the stated
assumptions. For a comparison using only bounded arm losses, use
`minimum(["1/2", "1/2"], None, "1/50", mode="separate", margin="1/100")`.

## Observation unit and inputs

Freeze the two arms, eligible population, assignment of whole clusters
to strata, cluster membership, pair denominator, endpoint and decision
rule in advance. Use the same tasks for both arms. For example, several
tasks by the same participant can belong to one cluster. Merge linked
units before planning if they share dependencies. Repeated measurements
within a cluster are allowed. Clusters must be independent across and
within strata and representative of their specified populations.

Use losses in [0, 1] for each arm. If a raw loss is unbounded, a fixed
clipping and normalization rule changes the estimand. State that change
before collecting outcomes. Compute the mean of baseline loss minus
candidate loss within each cluster, then the equal-cluster average in
each stratum. The statistic T is the weighted sum of these averages.
Positive values favor the candidate. When a transformation preserves all
top-class choices, a top-class accuracy gain cannot identify its effect.

Pass weights and variance caps as lists or tuples in frozen stratum order.
Use integers, rational strings including decimal strings, or
`fractions.Fraction`. All weights must be positive and sum to one.
They define the target population, independently of the sample allocation.
The paired mode requires one variance upper bound in (0, 1] per stratum,
valid under both hypotheses. Never substitute a row variance or estimate
the bounds from the comparison being tested. Set a nonnegative margin m
and a positive gap d with m + d at most one. Choose positive alpha and
beta with sum below one.

## One-sided guarantees

Write S = sum(q_h / n_h) over strata with counts n_h and weights w_h.
For the null mean E[T] <= m, the rule is strict, T > m + sqrt(a S).
At E[T] >= m + d the sufficient condition for power at least 1 - beta is

    d >= sqrt(a S) + sqrt(b S).

* In paired mode, q_h = w_h squared times the paired cluster variance
  bound in that stratum. Independence gives Var(T) <= S. Cantelli's
  one-sided inequality bounds either tail at distance t by S/(S+t²).
  Use a = (1-alpha)/alpha and b = (1-beta)/beta.
* In separate mode, q_h = w_h squared. For each arm, Hoeffding's
  inequality bounds a one-sided tail by exp(-2 t²/S). The candidate
  upper loss bound must lie below the baseline lower loss bound by more
  than m. Spend alpha/2 on each bound and add the two radii. For power,
  the paired difference lies in [-1, 1], giving exp(-t²/(2 S)).
  Thus a = 2 L(alpha/2) and b = 2 L(beta). L(p) is the smallest
  nonnegative hundredth whose exponential Taylor sum through degree 40
  exceeds 1/p. The positive omitted terms make this a conservative
  upper bound on -log(p), potentially loose for very small p.

Within-cluster arm dependence is allowed in both modes. The guarantees
assume complete on-time pairs with the frozen cluster counts. Keep absent
and late observations in the original denominator. Any attrition requires
its own prespecified analysis. The tool never replaces missing clusters.
Allocate error across comparisons and interim looks in advance. Group
safeguards, retention, resource limits, independent authorization and
single-use holdout controls remain separate requirements.

## Minimality and replay

The result minimizes total independent clusters of equal cost under the
chosen sufficient condition. Each stratum receives at least one cluster.
Adding a cluster decreases S by q_h / (n_h (n_h + 1)), a decreasing
sequence. The allocator exchanges a selected increment for a better
unselected one until no such pair remains. At that point the selected
increments have maximal total benefit. The initial square-root estimate
affects only the starting point. Ties follow input order.

The best S decreases with the total, so binary search locates the first
sufficient total. Exact rational arithmetic checks that d² - (a+b)S
is nonnegative and its square is at least 4abS². The output records
`a`, `b`, `scale` (S), `counts`, and the optimal `previous_counts` and
`previous_scale` for one fewer cluster, or null when that total cannot
cover all strata. The same total in another allocation can fall short.
Other valid statistical procedures can require different budgets.

Run the synthetic checks from this directory.

```sh
python3 -BO -m unittest -v test_paired_budget
```

From the repository root use the package name.

```sh
python3 -BO -m unittest -v tools.hcsn.pen_native_readout_20261228.test_paired_budget
```
