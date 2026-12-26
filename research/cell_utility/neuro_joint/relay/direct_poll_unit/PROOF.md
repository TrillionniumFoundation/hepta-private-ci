# All-price upper hull for public-prefix stopping

Keep the exact worlds, information sets, proposal and stopping actions
of direct_poll_tree. Each world has a nonnegative integer weight. Here
the only limits are the original protocol, mandatory guard if applicable
and five-override allowance. The extra per-world utility floor is removed.
Charge a common nonnegative p in milli-success units per extra byte or
serial poll. The gross gain includes switch costs relative to o4.

For a subtree each deterministic policy gives a point (C,G), the sums
over worlds reaching it of the weighted charge counts and gross gains.
Terminal points include all paid queries and final drain. Their summed
cost may depend on hidden permanent-loss status even on a shared path.
The score is G−pC. For nonnegative p keep only the increasing upper
concave chain, retaining the cheapest point at equal maximum gain.
Equal C needs only its greatest G. A point dominated in both coordinates
is never strictly preferable, and a point below or inside a line segment
is bounded by the better endpoint for every p. Cross products of integer
coordinate differences give the exact slope ordering.

## Combining observations

Continuing means choosing one policy in each possible response child.
The child histories are disjoint. Their weighted payoffs add, so at
a fixed price the best continuation is the sum of their individually
best scores. Moving from large p toward zero, each child changes
support at its strictly decreasing sequence of edge slopes. Begin with
the sum of the children's least-cost points, then append their edge
vectors in descending slope order. Equal slopes can be combined since
their interior points support only ties. This constructs the exact
continuation chain without enumerating products of policies. Merge the
terminal points at the parent and take its upper hull. Induction from
leaves proves completeness. Every retained vertex is achieved by an
actual deterministic tree. Randomizing independent of the world cannot
improve this linear expected score.

For one common fixed cutoff, sum each cutoff over worlds before taking
the hull. To reselect at every lag, take the hull within each world
and then add those chains. The latter is sharp by the announced-cut
property in direct_poll_tree. Check the ordering at the union of all
three sets of corners and at zero. Between them the differences are
linear and beyond the largest corner the immediate baseline wins.

## Exact critical price

On this airline prior the first possible assignment is o4. Until
a charged inquiry, no strictly better outcome can be obtained at zero
cost. The origin is therefore available and optimal at sufficiently
high prices. The first edge from (0,0) has slope

    max over policies with C>0 of G/C,

clipped below at zero. This is the supremum common unit price with
a strictly positive average improvement if that set is nonempty.
A chain containing only the origin has no such price, even at zero.
Ties at the boundary favor the no-feedback baseline.

Independently recompute the slope by optimizing G−pC on the raw tree
without any hull arithmetic. Start at p=0. If a maximizer earns strictly
positive net, update p to its G/C. Each update is a strict increase to
a ratio of an attainable policy. There are finitely many such ratios.
When the maximum is zero, no policy can earn more at that p and the
previous maximizer witnesses equality if the price is positive.
All computations use exact integers and rational prices. Replaying the
stored stop decisions at zero, half the critical price and the boundary
also checks actual per-world charges, the lowest individual gain and
the weighted mass with positive and negative gains.

The result optimizes on the already examined evaluation outcomes.
A supporting policy respects the timing of observations, but these
weights and gains do not come from independent future traffic.
