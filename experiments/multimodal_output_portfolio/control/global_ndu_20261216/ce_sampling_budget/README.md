# Fixed sampling-error budget oracle

This is a local, standard-library engineering oracle for one separable error-bound
allocation problem. It does not run a neural model, change the frozen scientific
protocol, or establish better generated outputs.

## Contract and derivation

Predeclare rational or finite-decimal coefficients \(a_i\ge0\), costs \(c_i>0\),
integer minima \(m_i\ge d_i\ge1\), and budget \(B\). Minimize

\[
 F(M)=\sum_i a_i/\sqrt{M_i},\qquad
 M_i\ge m_i,\quad \sum_i c_i M_i\le B.
\]

The feasible set is empty when \(B<\sum_i c_i m_i\). For \(a_i>0\),
\(f_i''(M_i)=3a_i/(4M_i^{5/2})>0\). Stationarity and complementary slackness give

\[
 M_i=\max\!\left(m_i,\left(\frac{a_i}{2\lambda c_i}\right)^{2/3}\right).
\]

At a free coordinate, \(a_i/(2c_iM_i^{3/2})=\lambda\); at its lower bound,
\(a_i/(2c_im_i^{3/2})\le\lambda\). With positive slack above minimum cost and
at least one positive coefficient, a unique positive multiplier spends the
continuous budget. The zero-coefficient coordinates stay at their minima.

If the budget equals minimum cost, the only feasible vector is \(m\), and the
multiplier need not be unique. If every coefficient is zero, every feasible
allocation has the same objective: the oracle canonically returns \(m\) and
retains the unused budget.

The implementation bisects a numerically infeasible/feasible multiplier bracket
and returns its feasible high side. Initial high is twice the largest lower-bound
marginal per cost. It retains the bracket, allocation, budget slack, active set,
and numerical KKT residuals at both 80 and 120 Decimal digits. These are numerical
checks, not directed-rounding interval bounds or a symbolic square-root solver.

## Integer solutions and scope

The floor of a continuous allocation is feasible because the minima are integers.
For \(x\ge1\), \(\lfloor x\rfloor\ge x/2\), hence for the exact continuous optimum

\[
 F(M^*)\le F(M^{\mathrm{integer}*})
 \le F(\lfloor M^*\rfloor)\le\sqrt2\,F(M^*).
\]

The run checks these inequalities with explicit high-precision tolerances. Floor
cost and unused budget are computed with exact Fraction arithmetic.

For positive integer cost units and integer budget at most 512, the DP searches
the entire finite state space after fixing zero-coefficient dimensions at minima,
which preserves the optimal objective. Scores still use Decimal square roots.
It is therefore a complete discrete-search oracle with high-precision objective
evaluation, not a claim of exact real-number comparison. Objective ties choose
lower cost, then lexicographic counts. A separate Cartesian enumeration computes
objectives afresh and agrees with DP at both precisions. Its independent cap is
one million Cartesian candidates. Fractional costs are accepted by the continuous
solver and explicitly rejected by the integer oracle; no cost rounding occurs.

## Observed engineering results

On 2026-12-17 at 06:03:36 UTC, Python 3.12.16 completed the fixed 7-case suite
in 2.282 seconds wall time. Actual child profile was CPU affinity [0],
RLIMIT_CPU=(8,9) seconds, RLIMIT_AS=256 MiB, and nice=10; peak RSS was 11.25 MiB.
No dependency was installed; there was no GPU, cloud allocation, or training.

| Input | Continuous objective, rounded | Integer optimum | Integer objective, rounded | Floor / unused |
|---|---:|---|---:|---|
| a=(1,3,5), c=(1,2,4), m=(2,3,4), B=96 | 2.4239195792 | (12,16,13) | 2.4254256252 | (11,15,13) / 3 |
| Same input, B=26 | 4.6786941169 | (2,4,4) | 4.7071067812 | (2,3,4) / 2 |
| Same input, B=24 | 4.9391575888 | (2,3,4) | 4.9391575888 | (2,3,4) / 0 |
| All a=0, same costs/minima, B=96 | 0 | (2,3,4) | 0 | (2,3,4) / 72 |
| a=(1,0,5), same costs/minima, B=96 | 1.4124753968 | (18,3,18) | 1.4142135624 | (15,3,18) / 3 |

Budget 23 is rejected because minimum cost is 24. At each precision the seven
cases contain 9,858 feasible vectors after zero-coefficient canonicalization.
All DP choices agree with independent enumeration and across precisions.

Two additional rows in the same seven-case fixture show that unequal-cost
marginal-gain-per-cost greedy allocation need not be optimal:

- a=(1,4/3), c=(2,3), m=(1,1), B=8: greedy (2,1) costs 7, while optimum (1,2) costs 8.
- a=(1,4/3,1/10), c=(2,3,1), m=(1,1,1), B=9: greedy (2,1,2) and optimum (1,2,1) both cost 9; greedy still loses.

The independent reviewer's separate 10-point counterexample enumeration is
additional engineering evidence, not another scientific experiment.

## Connecting to a finite-horizon CE error bound

Only the sampling component \(\sum_i a_i/\sqrt{M_i}\) is optimized here.
Fix degree, stage amplification factors, query counts, and the failure-probability
split (including its total union-bound budget) before constructing \(a_i\).
Jointly choosing those quantities would change this optimization problem.

Each fixed per-replica cost must already include all charged queries, full-path
simulation and forward work, and the actual fixed-degree U-statistic computation.
A linear-in-M elementary-symmetric recurrence can support this accounting for a
fixed degree; enumerating all degree-d subsets generally cannot be represented by
a constant per-replica cost without a valid cost bound. Reserve any separate
initialization cost before passing B. The supplied toy costs are modeled units,
not measured hardware prices or MAC benchmarks.

A genuine nested simulation tree may cost products of child sample counts.
That cost must not be replaced by this additive contract without a derivation.
Critic error, transition-model error, control approximation error and real
generation quality are unchanged by this allocation calculation.

## Files and reproduction

The complete numerical values, both precisions, search counts, residuals and
rejections are in verification.json. execution_receipt.json binds exact source,
runner, output and logs by SHA256. stdout.log records the actual child limits.

Use a fresh copy of the directory for another engineering execution; the bounded
runner refuses to overwrite an existing result or receipt:

    python3 bounded_runner.py

The frozen oracle source SHA256 is
0aa1d8f9901d3bfb83d038c9833d130338a500e1c5953ce1da8fff2e1091dc76.

