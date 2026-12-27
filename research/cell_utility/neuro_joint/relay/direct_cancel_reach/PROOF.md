# Exact prefix interval and a curvature-aware suffix cap

Continue the direct_cancel_suffix accounting. Before the current
event, a purchase subset of the previous events yields state

    H = 1 + sum c_i,      u = (h + sum g_i)/H,      x = clip(u).

Zero-curvature items have vanishing g_i and can be discarded.
The earlier envelope permitted every projected x in [0,1] and
H>=1. Most are unreachable from a short prefix.

## Exact extremes

For an orientation s in {−1,+1}, maximize s u. Each optional item
has positive mass c_i and ratio s g_i/c_i. Sort in decreasing ratio.
Start at mass 1, value s h. Add each item whose ratio exceeds the
current mean until no such item remains or the projected extreme
reaches the boundary of [0,1]. The retained sequence has increasing
oriented means. In the unsaturated case write z for the last mean.
Each included item has ratio at least z since the mean after a step
lies between the previous mean and the added ratio, and ratios
decrease. Every excluded item has ratio at most z. Thus including
exactly these items maximizes the numerator minus z times the mass,
with maximum zero. No subset can have a larger mean. Saturation
already attains the largest projected value. This argument handles
ties and also gives an attaining subset for each endpoint.
The interval between endpoints is still an outer relaxation.

## Minimum required mass to reach a threshold

Take an oriented level t above s h not exceeding the reachable
extreme. A fractional selection of weights v_i in [0,1] must satisfy

    sum_i c_i v_i (s g_i/c_i − t) >= t − s h.

For a fixed added mass the left-hand side is maximized by filling
largest ratios first. Shifting equal mass from a smaller to a larger
ratio cannot decrease it. Therefore the least mass reaching t
in the fractional relaxation is obtained at the first crossing in
the sorted sequence. From a prefix (H,v) of mass and oriented
numerator, let the next cumulative pair be (W,y). If v<t H and
y>=t W the crossing fraction equals

    (t H−v) / [(y−v)−t(W−H)].

It belongs to (0,1] and the resulting mass is a lower bound for
any discrete subset meeting that threshold. Equality at the starting
level needs no added mass.

## Apply the bound to all schedules

Divide each oriented interval from h to its extreme into four
equal parts. On a part, a feasible projected weight reaches at least
the oriented threshold at its nearer endpoint. A clipped weight
outside the unprojected range can only occur at the extreme in that
direction. Since the orientation points away from h, reaching the
projected threshold also reaches the unprojected one, except possibly
at the starting level, where we use the trivial H>=1.
Let M be the resulting lower bound on H.

The new weight after a current observation (c,g) lies between x
and clip((x+g/M)/(1+c/M)). This follows by dividing H,c,g by M
in the previous monotonicity argument. The same piecewise quadratic
maximization, restricted to this part and using the scaled coefficients,
bounds the contribution. Maximize over parts. We also compute an
intermediate bound using just the entire reachable interval with
M=1. For each index the original cap dominates the interval cap,
which dominates the partition cap. Reapply the earlier first-label
and priced suffix inequalities to each. This is a sequence of
outcome-aware relaxations. No future information is made available
to any online rule.

The JSON delta uses separately rounded total bounds and the previous
static-reference gain, each to 10^−12. An absolute gap larger than
10^−12 suffices for sign comparison there. The first, second and
third changed counts refer respectively to reductions under the
interval restriction, further reductions from curvature, and formerly
positive per-index upper bounds now equal to zero.
