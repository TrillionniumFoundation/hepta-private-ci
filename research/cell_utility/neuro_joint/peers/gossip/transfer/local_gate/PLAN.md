# Does a local signal justify moving away from a fixed half mixture?

After the [workflow proxy failure](../shared_gate/README.md), restore the
original six-bit Ward protocol. Export **no validation information**,
including derived statistics, gate weights or permission flags. Every
receiver pays for the complete fit-only tree. No process length, number of
actions, ownership size, domain, trial identity, endpoint identity, raw text,
system flags or source label may be used as gate features. The gate sees
only a sequence of held-task quadratic terms (A_t, G_t), invariant to task
order. The count v is used only for statistical averaging, the established
exponential-weighted comparator and variance of the mean, never as a
threshold or bucket. Repeat the same gate on an equal-price random
grouping, fixed 32 indexed seeds from directions. Use the already
pipe-tested transports via serial byte replay. No new data.

Use the exact pinned three public simulations and previously exposed split,
same 48 receivers, balanced or concentrated fit with balanced validation.
Freeze on eight assignment seeds 2412426 to 2412433, each with the canonical
and three permuted layouts. Compute the same local whole-task leave-one-out
refit and Ward or random forecasts as [gates](../gates/PLAN.md). All weights
and final local models must be frozen before projecting any score panels.

## Precommitted estimators

For a held task, p is refit, d candidate minus refit, y the label.
A_t = mean d². G_t = mean ((p-y)² - (p+d-y)²). Let A,G be their unweighted
task means. Use the original continuous weight c = clip(1/2 + G/(2A),0,1)
with c=0 if A <= 1e-14. The primary is a positive-part variance shrinkage
rule. Set U = sample_variance(G_t)/v and rho = max(0,1-U/G²) for
G² > 1e-14, zero otherwise. Use a = 1/2 + rho (c - 1/2). This is a
heuristic reliability score: overlapping training folds need not be
independent. No confidence or optimality claim for U.

Compare fixed weights 0, 1/4, 1/2, 3/4 and 1, hard (G>0), prior
logistic(8 v G), raw c, (c + 1/2)/2, and the primary. For a comparator
that never uses v except through means, include logistic(64 G). Repeat on
the random grouped candidates. Reuse the identical gate and released
fit-only messages for all comparisons. No test-side estimator selection.

## Net value and fixed-weight certificate

On each score task decompose the Brier change against the fixed half as
A_score (a-1/2)² - G_score (a-1/2) before averaging receiver, assignment
and layout. Record the quadratic cost and signed alignment term separately,
including the difference between estimated held benefit and realized
score benefit. Audit the identity against direct scoring. A positive signal
alone need not imply positive net value.

For each of the nine primary cells compute the entire real interval of
fixed Ward weights satisfying the Brier tolerance below using its quadratic
risk, and their intersection. Certify the minimax excess over the strongest
of 0, 1/2 and 1 per cell by bracketed convex feasibility. Repeat against
the best continuous constant per cell. This score-only diagnostic must not
enter any gate. An empty intersection already rules out joint Brier and hit
feasibility. If nonempty, make no claim for all hit thresholds without a
separate argument. Never label a post-score constant as deployable.

## Decisions

Use the earlier task averages, paired whole-task intervals (4,000 draws,
seed 2412267), equal endpoints plus fit-trial-weighted, small and heavy.
The nine cells are the three domains in balanced/equal, concentrated/equal
and concentrated/small. Require primary Ward at most +0.001 mean Brier and
0.5 percentage points hit loss versus local refit, pure Ward and fixed half
in every cell, at most 14,523 peer bytes. Report joint deployment sensitivity.
Separately require negative paired Brier difference, 95% upper endpoint below
zero, hit loss at most 0.5 percentage points and two-sided whole-task sign
tests with Holm adjustment <= 0.05 against **all** of fixed half, refit and
the primary random grouping within a cell. Adjust together across all 27
contrasts. Explicitly report when a gate wins against a weak comparator yet
loses to a fixed blend. Use the same tasks across repeats and retain the
limitations on generalization and information disclosure.
