# Does randomizing the trained tree reduce exposure to one persistent uplink failure?

Use direct_cancel_branch's complete catalogue of degree-three,
depth-two trees, fixed root and eight-round deployments. Preserve
the separate pilot and validation sets for all three panels. For
the dynamic and static selection rules recover exactly the rounded
Q19 per-cut gains available at the coordinator. Train each panel
separately with no sharing of pilot outcomes, including across the
two unseen-number directions. Only these training gains determine
a deployable lottery. Check deterministic choices against their
earlier fit. Use only previous observations.

Before deployment the coordinator draws a tree once per panel and
sends the original two-byte index. Charge the same setup and
communication as deterministic selection. In addition to the exact
rational strategy, round each fitted distribution to 256 equally
likely tickets by largest remainder with ties in catalogue order.
No assumption is made that a real participant is bound to this
randomization, or that a provider can be stopped from observing
the assignment.

First consider an unknown fixed failed provider chosen before the
draw, shared across the two unseen panels. Compute the worst
expected Brier savings. Also let the provider be picked after the
draw and compute expected worst savings. For the unseen pair use
independent panel draws. Include both uniform-random diagnostics,
deterministic static and dynamic training, the structural and volume
rules. For each learned lottery compare the two worst cases and
the same-provider difference against each control. A per-instance
guarantee does not follow from an expectation.

Derive independently verifiable exact primal and dual witnesses
for the trained games and for the outcome-informed held bounds.
In the held bound consider each order and panel separately and
also each two-panel sum. Use the previous direct_cancel_cuts
trillionth-valued gains for these held games and give the propagated
rounding error versus exact Brier sums. Report how far the lottery
ceiling exceeds the deterministic ceiling, retaining adverse and
zero differences. No held game may influence training or deployment.
Freeze plans, formulas and fitted distributions before the
evaluation. No fresh data or executed transactions.