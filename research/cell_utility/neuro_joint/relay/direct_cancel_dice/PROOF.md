# Coordination without sending unselected keys

A buyer must choose one uniform key from its own visible list. A
single request cannot inspect the other requests or their selections
before choosing. A public draw independent of the sets and statuses
may already exist or be distributed first. The root can subsequently
deduplicate equal selected keys. This restriction matters even when
everyone could use the same public answer. The goal is to reduce
physical queries while preserving every individual expected score.

## An optimal worst-pair limit with arbitrary shared randomness

Take two request roles with set sizes m and n and one common key.
For an arbitrary universe of N >= m+n-1 keys, condition on all shared
and private randomness. Each role is now a function choosing one
element per input set. Write a_x for the number of m-subsets on
which the first function outputs x. For any k keys the total of their
counts is at most

    C(N,m) - C(N−k,m),

since all these sets must meet the k keys. The decreasingly sorted
vector a is therefore majorized by the sorted counts C(N−j,m−1) for
j=1,...,N, corresponding to choosing the first element in one total
order. Their sums agree. The second function has the analogous bound
for its counts b_x with size n. The total number of collisions over
all ordered pairs of subsets is sum_x a_x b_x. Sorting the vectors
in the same order can only increase this sum, by adjacent swaps.
Replacing either sorted count vector by its majorizer can only
increase the sum further, by summation by parts against the other
decreasing nonnegative vector. This argument requires neither equal
roles nor a common rule.

We can only decrease the number of collisions by restricting attention
to pairs sharing exactly one key. Divide the unrestricted upper count
by the number of such pairs to get

    U_N = sum_{i=0}^{N−1} C(i,m−1) C(i,n−1)
          / [N C(N−1,m−1) C(N−m,n−1)].

This holds for each fixed realization of all random coins. Averaging
proves there is some one-key-overlap pair whose random collision
probability is at most U_N. Uniform marginals also give the informed
bound 1/max(m,n). Taking the smaller gives the finite bound in law.py.
For fixed sizes the numerator has leading term

    N^(m+n−1) / [(m+n−1)(m−1)!(n−1)!]

by summing its polynomial, and the denominator has leading term
N^(m+n−1) / [(m−1)!(n−1)!]. So the limit is 1/(m+n−1).
The independently prioritized common order in direct_cancel_match
attains exactly this probability on every such pair by choosing the
minimum in the union. This pins the asymptotic minimax value for
unrestricted universes, with no bound on the size of the public coin.
A structured set family may do better. We do not use this worst-pair
theorem to infer average savings on a simulator.

## Finite-state limits for an identical deterministic local rule

A uniform die with d equally likely outcomes as its only randomness
can implement every uniform choice for m=1,2,3,4 only when each m
divides d. The minimum is 12. Assign d/m successive slots per element
in any predetermined order. For a common draw, a key at opposite
positions in two size-two lists may have disjoint slots, leaving zero
collision. Sharing a compatible uniform draw need not improve on
independent choices. Conditional on the sets, the order must be fixed
before the die is seen, and the key must be chosen without consulting
its status.

The following limitations use the additional assumption that every
role uses the same function on the same set, with a canonical
presentation of each two-key input. For a triangle of such sets,
condition on a die result. At most one of the three pairs can collide,
since two collisions would require a common key in all three sets.
Worst-pair collision cannot exceed 1/3 and informed pair optima of
1/2 cannot all be achieved. Any rule guaranteeing 1/3 everywhere
must attain equality in every triangle, and each pair in it has
collision probability exactly 1/3. For each fixed x let S_xy be the
slots selecting x on the set {x,y}. Each has size d/2 and every
pair of these sets for this x intersects in d/3 slots. Center their
incidence vectors by subtracting 1/2 in every coordinate. Their Gram
matrix has diagonal d/4 and off-diagonal d/12, hence is positive
definite. The vectors lie in the (d−1)-dimensional zero-sum
subspace. Thus N−1<=d−1. In particular a 12-slot rule cannot guarantee
1/3 for every two-key pair over more than 12 keys. A bad pair then
has collision probability at most 3/12 by integrality.

There is also an exact finite ceiling for a strictly positive guarantee
on every two-key pair. For even d there are K=C(d,d/2)/2 complementary
pairs of balanced slot sets. At fixed x, two complementary members
cannot both occur among the S_xy, since they are disjoint. Extend the
sets used at x to one member of each of K pairs. Distinct x,y require
different extensions since S_xy is the complement of S_yx. Hence
N<=2^K. Conversely give the keys distinct K-bit codes. For any two
keys take the first differing bit. Use that bit's complementary pair
of slot sets, assigning the appropriate member to each endpoint.
All sets at x are balanced and no two are complementary, so they
intersect. This construction attains the ceiling with at least 1/d
collision per edge. This is a capacity result, separate from the
three inexpensive slot rules tested here.

## Measurement contract

We retain direct_cancel_match's stable public statuses and seven
pre-existing connections. Remote Cells receive a four-byte batch
number and one-byte draw before sending the same selected-key frames
as in the independent control. Each buyer knows the ordering rule.
The independent per-Cell variant has no network traffic. Empty batches
still pay for the control messages under global sharing. The twelve
columns can be enumerated locally or globally. For each fixed column
the union of selected keys across Cells cannot be larger than the sum
of within-Cell unique counts. Averaging shows the global version
weakly reduces expected calls relative to the corresponding per-Cell
rule. It need not dominate independent choices or the optimum local
schedule, and waiting or messaging can exceed the gain.

Even requests with disjoint keys can now have dependent payoffs.
Within each group using one die compute total gains and the number
of unordered losing pairs for each slot. Aggregate variances and
minima across independent groups, and add independent cross-group
pair counts as in direct_cancel_joint. The reported minimum is the
smallest aggregate net gain over draws at fixed simulated statuses,
with ordinary buyer pricing. The worst-case single-buyer guarantee
still concerns expectation over the die and assumes inputs fixed
before the draw. A fixed replay seed gives only one sample. Neither
the uniform die nor the common public channel is assured outside
this experiment. No connection establishment or task metadata beyond
the agreed frames is measured.
