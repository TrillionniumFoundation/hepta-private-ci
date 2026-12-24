# Can the same 54 bytes recover cold-start utility?

This is exploratory follow-up to [the position release](../position/PLAN.md).
With no target labels, its four-bin five-bit noisy snapshot (b=6) lost
.02533 exact hit relative to the raw position control. Arithmetic mean hit
under 64 noise draws was .10908. The same issue was much smaller with 16
local tasks. We have seen these archives before and will not open new ones.

Use the identical snapshots, salt keys, donor rotations, calibration
allocations, eligible fifth-action cuts, three-action targets and tie rule.
No new training or validation labels. Never choose a transformation using
the identity of the receiver, labels or cross-arm scores. Use m=0 as
primary and m=8,16 as downstream checks. No transmission or privacy
increment for these alternative deterministic postprocessings of one
realized snapshot. Reporting public test scores is outside this boundary.

## Frozen operations

* Decode each of two donor messages as three rows of four counts. The row
  total after the first must equal the preceding non-END mass, before
  any smoothing. Project each donor separately onto this closed convex
  cone in Euclidean norm with a numerical optimality check. Sum donors.
* For each row retain its total and END mass. Replace half of its three
  nonterminal counts by its own nonterminal mass times the pooled
  nonterminal frequencies of all three rows. Leave all-zero rows empty.
  Then unpack the third group uniformly over six classes, add .5 per
  class and form an absorbing position prior. Use the previous local mix.
* Compare all six combinations of projection on/off and sharing 0, .5 or
  1, with projection and .5 sharing primary. Include b=0 (unprotected),
  3,6,12,24 matched comparisons. Retain local, uniform, pooled and raw
  146-byte control findings. Include final snapshots after withdrawing
  three fixed fit slots, at b=6R and R=1,2,4. Bill each release as before.

## Evaluation

At m=0 and b=6 require the primary to recover at least half the observed
hit gap relative to the original 146-byte signal, to reduce mean Brier
versus the unchanged 54-byte b=6 input, and to lose at most .02 hit and
increase Brier by at most .005 versus that same noisy input in each domain.
At m=16 also require at most .005 Brier and .02 hit degradation relative
to raw 146 bytes overall and per domain. Check point estimates jointly.
Report negative results. Include task means, all-trial hit, draw quantiles,
and paired 4,000 task bootstrap intervals after averaging deployments
(seed 2412801). Include the original two unseen-combination cohorts,
top-path stability across draws, delivered bytes and privacy assumptions.

Test projection feasibility, identity on clean inputs, objective gap,
constant nonterminal proportions, and a counterexample where early
and late nonterminal categories differ. Ties and clipping can obstruct
any implication from count loss to path accuracy. This is structural
imitation on reused archives, with no task-success or privacy deployment
claim.
