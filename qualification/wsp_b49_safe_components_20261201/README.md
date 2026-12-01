# Fixed-B49 repair with safe decision components

This is a finite-domain calibration and exclusion experiment on the 128 previously disclosed synthetic endpoint worlds (59,256 complete charge-sensitive states). It uses the actual stored 85/48/4 checkpoint and retains its body, Q147, schema and selector. It does not use the new cloud512 confirmation, and it produces no new accepted checkpoint.

## Why this differs from the previous failed B49 transfer

The earlier 980-state edit preserved every other selected action. Here each state admits every action whose exact one-step KEEP advantage is nonnegative. For fixed Q scores, let `c` be the first maximal legal action among STOP and the three continuation actions, and let `m=score(c)`. When `0<=m<1`, the ideal real selector has three logit regions separated by `±t`, where `t=log1p(m)-log1p(-m)`: SUBMIT0, then `c`, then SUBMIT1. Adjacent safe regions are merged. For non-target states the proposal retains the connected safe component containing the old action. This permits additional safe changes while still reducing construction to linear constraints in B49.

The actual rounded sigmoid, clipping and ties remain outside this ideal partition proof. The proposal construction records inverse-boundary discrepancies and outward adjustments needed to contain the old exact dyadic affine dot product. Both counts were zero on this cohort. A future feasible proposal would still require serialized checkpoint readback, actual actions, exact radius and full Fraction DAG validation. A small LP residual is never an action or value certificate.

All reference Q values retain the source convention `sum p*(V(child)-edge_fee)`. The raw nonnegative binary64 branch weights are interpreted as exact rationals and are not normalized. For this finite acyclic positive recursion, nonnegative KEEP advantage at every state implies nonnegative value change by backward induction; it is a sufficient condition, not a necessary one.

## Frozen single target and result

The target was selected once as the largest exact product of old-policy occupancy and positive opposite-terminal advantage, with deterministic ordinal/state tie breaks. Among 38 eligible states, this selected OOD world80's root: occupancy1, old SUBMIT0, desired SUBMIT1, positive advantage about0.4593. The fixed desired-logit margin was `2^-20`.

The single 98-variable minimum-L1 proposal used 58,611 inequalities including displacement auxiliaries. It returned numerical infeasibility in4.445 solver CPU seconds; total construction and solve cost10.774 CPU seconds. No other target was tried, no model was trained, and no checkpoint was produced. Numerical infeasibility alone was initially recorded as unproven.

## Exact exclusion certificate and independent source reconstruction

A separate, frozen posthoc certificate procedure solved one phase-I feasibility problem for the unchanged proposal cells. Its support contained50 inequalities. Exact rational reconstruction produced nonnegative multipliers whose sum is exactly1, all49 weighted normal coordinates exactly0, and a weighted right-hand side of approximately−0.004344115819170137. Therefore the fixed inequalities imply `0 <= negative`.

Removing the target inequality from this certificate yields a stronger diagnostic: all other chosen cells imply the target's exact affine logit is at most−0.05749916639580525. This excludes crossing zero as well as the chosen positive margin, within these fixed proposal cells and without invoking any norm budget.

The independent verifier reconstructed50 distinct hidden rows from their original archived X85 inputs and the original checkpoint. Hidden and score words matched the captured baseline exactly. It recomputed the legal actions, exact KEEP values/Q values, cell construction and all50 bound coefficients. It then verified the rational contradiction independently of the solver status. The witnesses span41 worlds. The maximum-occupancy-advantage target rule was separately recomputed on all128 worlds. The certificate construction took7.421 CPU seconds; this source reconstruction took1.516 CPU seconds.

## What the certificate does and does not settle

The complete cohort has250 states with two safe terminal tails separated by an unsafe continuation region (pattern101). Eight of those states appear in the50-inequality conflict support. The other support patterns are14 right-terminal-only,15 left-terminal-only,12 middle-only, and the all-safe target before imposing its requested flip.

The certificate excludes the selected connected-component proposal. It does not exclude switching some of those disconnected safe components, repairing another target, changing the body, jointly changing B and Q, or making a globally beneficial change with negative one-step KEEP advantage at some states. It also does not establish a theorem for all floating-point sigmoid implementations or any market distribution. Exploring the eight support disjunctions requires a new explicitly bounded calibration protocol and rechecking the entire constraint set; success on the50 support rows alone would be insufficient.

Only source code, aggregate results and content hashes are public. The actual constraint matrix, exact multiplier certificate, witness provenance and original artifact identities are retained in the private evidence package. The new independent cloud512 confirmation remains reserved for its original frozen14 arms and its separately frozen old-B49 appendix.
