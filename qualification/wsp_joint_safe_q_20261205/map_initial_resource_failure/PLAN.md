# Prospective complete fixed-target feasibility map

This successor answers a new finite question after the first joint-safe
target was proved infeasible. It preserves that experiment and its proof.
It does not read fresh64 or blind256 quality, change the safe-action masks,
weaken either objective, lower the margin, or change the parameter budget.

## Complete menu and selection

Use all 25 eligible targets in the frozen 64-root menu
e63b5bd1a7da53c7070d308373106f5d21ce07f79874f2bbf854f57526dea9a8.
Their order is decreasing exact min(linear advantage lower,
NDU C=0 advantage lower), then increasing TRAIN ordinal, then action index.
The first target, ordinal 7 / action 2, is recorded as
CERTIFIED_INFEASIBLE_REUSED, binding the original 99-row exact certificate.
It is not solved again. Each of the remaining 24 targets receives exactly
one independent min-L1 LP from the original 608e parameterization, with no
warm start, no early success stopping and no target-dependent tuning.

Every LP uses the identical 31,795 preservation action halfspaces and
38,210 immutable comparisons, the frozen linear-and-all-closed-NDU-cost
safe sets, and its own target-beats-all-legal-actions comparisons. Final
delta is 2^-20; internal delta is twice that; per-Q rounding allowance is
2^-35. The 147 permitted Q words and bias, displacement L-infinity 16 and
L1 128, and 4,177 protected network words remain unchanged.

All 25 rows of the map must be complete before selecting a candidate.
Select the earliest target in that predeclared order whose serialized F64
candidate passes every ORIGINAL-delta exact comparison and budget. A solver
success alone is insufficient. Never use model quality to choose among
candidates. If no candidate passes, retain the entire negative map and
perform zero model calls. Numerical infeasibility is labeled separately
from the reused exact contradiction.

## Exact verification

Read the original native no-op feature messages once, verify model,
reference and source identities, and verify all hidden words against the
frozen HIDDEN.f64le cache. Rebuild the retained preservation matrix and
its internal RHS independently from hidden words, exact original affine
scores and immutable terminal scores; validate the safety-mask semantics.
The cost-closure DP is not repeated or changed.

For speed, use exact common-power-of-two integer coordinates. Each emitted
F64 is a dyadic rational. Choose a common denominator that represents all
hidden words exactly, then one for each candidate head. Integer dot
products, bias addition, terminal-score comparison and budget arithmetic
are mathematically the same rational operations; no floating summation is
used by the final gate. Store the full integer slack vector with its common
denominator, compressed, for every serialized candidate, even a failed one.
Store all full numerical solver outputs, complete candidate bytes and all
failures. No numerical retry or adaptive margin correction is permitted.

## Conditional native qualification

Only after all 25 results and deterministic selection are sealed, a separate
runner may evaluate the one selected candidate on every original 64 TRAIN
schedule: 32 fixed pairs on the unchanged linear reader and 32 fixed pairs
on the unchanged clipped-cost NDU reader. Compare against true trained608e,
keep all 29,215 native States and 199,931 closed cost contexts, use the same
reference law, and independently reconstruct both objectives. Native failure
or uncertainty is retained; it cannot select a different map candidate.
No active checkpoint or controller is modified. This is conditional finite
TRAIN/reference qualification, not a generalization or market claim.

## Bounded work

One ROG CPU, 2 GiB address-space/cgroup limit. Each of 24 LP calls uses the
same HiGHS dual-simplex configuration, presolve and 60-second solver cap.
Science CPU soft limit 1,600 seconds, hard 1,630 including final cleanup;
wall alarm 1,800 seconds, outer timeout 1,830. Initial free disk at least
256 MiB. New map evidence cap 128 MiB with 16 MiB final-result reserve.
The observed earlier single LP took 1.749 seconds; that is an observation,
not a promised runtime for the other targets. The old primary and its
additional 2.820-second dual certificate solve remain separately costed.
Native work has a separate future source seal and resource budget.

If resource, source or transport failure prevents all 25 rows from being
completed, mark the map incomplete and select no candidate. Do not restart
finished targets or present an incomplete prefix as the planned map.
