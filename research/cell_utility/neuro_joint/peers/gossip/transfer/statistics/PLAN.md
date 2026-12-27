# Do selected peers add value over one merged table?

Exploratory comparison on exactly the three exposed simulation objects in
[policy.py](../policy.py). Reuse its fixed task split and assistant-visible
feature projection. No unopened files or new users. Score labels stay out of
prediction and optimization. Freeze all policies before projecting score rows.

## Allocations and causal boundary

Use the [scarce](../scarce/PLAN.md) balanced and concentrated-fit allocations
with fresh seeds 2412402 through 2412409. Both leave validation balanced,
with at least four local validation tasks per receiver. Keep 16 receivers per
domain and use the canonical plus three paired permuted tree layouts. In the
blind comparison all methods have only local fit statistics and received fit
summaries. The informed comparison additionally gives each receiver its own
validation moments. No validation data selects groups or enters the messages.
The same disjoint fit, validation and score sets and archived trials recur
across all allocations. Seeds and layouts do not multiply the sample size.

## Summaries and bytes

On the 48-node heap, use the same conditional 16-of-32 slot contract, 19-byte
header and one upward and downward pass. Sum four integers per slot exactly.
They are the uint8 prior, that prior times the sender's total fit action count,
and the slot's action and positive counts. Encode these in 14, 22, 14 and 14
bits respectively with a hard epoch bound of 16,383 total actions. Reject
overflow. Fall back to 32 slots when the support check fails. Also cost and
serialize the three standalone reductions (equal, action-weighted, slot counts),
including an explicit two-byte action denominator for the weighted-only case.
Compare integer results with direct summation and validate a real POSIX pipe
tree on the first assignment of each allocation. Physical processes may be
reused across disjoint logical subtrees if resources require it. Itemize fixture
traffic separately. The trusted harness reads the same pinned source archives.

## Frozen estimators

Each receiver subtracts its exact contribution before interpreting any summary.
Let E and W denote equal and action-weighted mean peer priors, P the prior
from pooled peer n,k using the previous hierarchical smoothing. Keep local,
each raw mean, half local plus half each mean, and a local count calibration
C(m) = (k_local + 4m)/(n_local + 4) for each m in E, W, P. The blind primary
is C(E). Include the inclusive pooled prior and equal-mean quantization checks.
A blind organized comparator chooses the closest Ward centroid after removing
self by squared Euclidean distance on the 16 retained coordinates. Tie break
by group position. Apply C to that centroid and to the same tree's mass mean.

With local validation retain full constrained selection, Ward and fixed axis,
plus a common-traffic random grouping. For each single merged summary fit
a scalar peer mass with the same quadratic objective and penalty lambda/47.
The informed primary fits a convex mixture of E,W,P and local, with penalty
3 lambda/47 on each of the three remote coefficients squared. This keeps
the minimum penalty for a given total mass equal to the scalar case.
Keep a slotwise alternative centered on C(E), and a purely local version
centered on the local prior. For validation moments u,b and local prior p,
use clip((b p + u + t center)/(b+t),0,1), t = 4/(16 v), v local validation
tasks. Also compare local refit and 50-50 blends of local refit with the
primary, full and Ward forecasts. All priors enter the unchanged local prefix
readout. Record task Brier, hit and paired whole-task intervals (4,000 draws,
seed 2412267), equal receivers and separate heavy/small and fit-trial weighting.

## Tests and decision

Prove sufficient conditions for averaging under Brier loss and an explicit
asymmetric two-world counterexample where these marginal summaries erase
information available to a selector. Check both numerically. This concerns
a restricted message family, not a necessity for one particular topology.

Use the prior tolerances of at most +0.001 mean task Brier and 0.5 percentage
points hit loss, and at most 14,523 peer bytes. The blind primary must meet
both tolerances against local and the calibrated nearest Ward centroid.
The informed primary must meet both against direct full and Ward. Report
the two gates separately. Each requires every domain in each allocation,
including concentrated small receivers separately. Compare selection to
simple calibration and local refit even when a gate passes. Report all failed
checks, subgroup sensitivity, and routing and privacy limitations. No
population equivalence or claim of general autonomous organization.
