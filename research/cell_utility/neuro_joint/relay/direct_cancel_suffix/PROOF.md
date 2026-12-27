# A posteriori value of a purchased label for all possible subsets

Fix a finite receiver stream of the exact ridge forecasts from
direct_cancel_online, initial weight h, fixed exogenous outcomes,
and a fixed status fee p >= 0. Each label must be bought after
predicting its request. The label has no effect on the current task.
Selected labels produce the prescribed ridge updates, and all other
forecasts remain fixed. No labels or updates move between receivers.
All bounds use the specific static fixture and the given prediction
family. A different update algorithm could yield different bounds.

## Total value as a sum of suffix improvements

For event i write f_i(x)=c_i x²−2g_i x for its known audit-time
Brier loss relative to the local prediction. At any fixed selected
subset S let x_i and z_i be the prediction weights immediately
before and after event i. They agree when i is not in S.
Let B_i(x) be the sum of f_j(x) for j strictly later than i.
Then the gain from S relative to no labels satisfies

    sum_j [f_j(h)−f_j(x_j)] = sum_{i in S} [B_i(x_i)−B_i(z_i)].

For each j telescope along all the prior updates and interchange
the sums. This is a path identity. It holds for realized subsets
generated adaptively, with private randomization or even by a
clairvoyant. No claim is made that deleting an individual read
would keep all other policy decisions fixed.

## Relax a step to one continuous interval

Before an update the unprojected coefficient is u and the past
regularized curvature is H>=1. Its actual transition is

    x=clip(u), z=clip((H u+g)/(H+c)).

Write t(x)=clip((x+g)/(1+c)). Then z is between x and t(x).
For 0<=u<=1 the unprojected update is a convex combination of x
and (x+g)/(1+c) with latter weight (1+c)/(H+c). Projection is
monotone and fixes x. For u<0 the largest possible projected update
is at most clip(g/(1+c)). This follows by bounding H u by zero,
then using g's sign. For u>1 the smallest possible projected
update is at least clip((1+g)/(1+c)), since one may replace u by
one before applying the in-range argument. Thus the interval
remains valid when the stored state is outside the simplex.

For the suffix quadratic B(x)=C x²−2G x the best new value in
this interval is the projection of s=clip(G/C) onto the interval.
If C=0 then G=0 and the update cannot help. If c=0 then g=0 and
the state is unchanged. Otherwise partition [0,1] at applicable

    0, 1, −g, 1+c−g, g/c, s, (1+c)s−g.

These include every transition between clipping regions, t(x)=x,
x=s, and t(x)=s. When an equality holds on a whole clipped interval
its boundaries are already included. Within each piece the optimal
new value is affine in x, of slope 0, 1 or 1/(1+c). The improvement
B(x)−B(z) therefore has nonnegative quadratic coefficient
C(1−slope²). It is convex on that piece and its maximum is attained
at an endpoint. The largest endpoint improvement is an exact
rational upper bound U_i on each contribution over all past states.
This relaxation drops discrete reachability and does not restore
independence between the choices of different updates.

## Priced upper and lower witnesses

Let n_i be the number of required early-stop status reads.
For each receiver and price, the empty set gives zero. The best
singleton net witness is the largest of zero and

    W_i−p n_i,   W_i=B_i(h)−B_i(clip((h+g_i)/(1+c_i))).

In a nonempty selected subset the first update contributes exactly
W_i. All subsequent net contributions are at most U_j−p n_j.
Thus an upper bound is the larger of zero and the maximum over i of

    W_i−p n_i + sum_{j>i} max(0,U_j−p n_j).

Take its minimum with the cost-free gain from freely selecting
the best blend at every individual request. This upper bound never
exceeds sum_i max(0,U_i−p n_i). At prices at or above max_i U_i/n_i
all schedules fail to give strictly positive net gain. For a price
strictly below a positive max_i W_i/n_i at least one hindsight
singleton has positive gain. Report both thresholds to 10^−12.
For panels sum the separate receiver bounds. The singleton witness
then means at most one per receiver. The difference to the strongest
aggregate fixed choice subtracts the hindsight gain of the best of
0, 1/2, and 1 on that panel.

## Causal information differs from a suffix certificate

Before observing a potential label, one can compute c and the three
possible g values from the current forecasts. The learner knows its
own H and u. Let delta be the largest absolute projected weight change
over the three possible labels. If the receiver has a known upper
horizon R and will make no subsequent update, the gross benefit of
one read is at most 4 R delta. Indeed the magnitude of any future
loss derivative is bounded by 2 ||d|| ||p(x)−y|| <= 4. One required
status is a lower bound on the fee. If p>=4 R delta, buying cannot
be strictly worthwhile as the final update. When the horizon is
unknown this visible bound can be vacuous. It does not justify
using the actual future g values to screen labels online. The
suffix bounds use the dedicated full audit and are retrospective.
