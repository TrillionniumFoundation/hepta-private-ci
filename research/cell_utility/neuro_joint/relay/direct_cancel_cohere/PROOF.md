# Minimal inconsistency and a useful two-Cell correction

## What is known

Treat statuses at distinct flight/date keys as arbitrary elements
D, N or C. They agree on shared keys. The outcome on a list is
referral if any D, confirmation inquiry if no D and an exception or
a C, and decline otherwise. For lists A,B, split their union into
the common part and two private remainders. A nonempty part can
realize each of D, C or N by putting that status everywhere. An
empty part contributes N. The maximum with D > C > N of the
relevant parts, followed by the exception rule, yields all feasible
outcome pairs. Enumerate at most 27 cases. This construction uses
no observed status. It is deliberately more permissive than a
calendar-constrained environment.

## Sharp guaranteed sum gain

Concatenate the two three-class prior distributions to get p.
For each feasible outcome pair concatenate the corresponding unit
vectors to get a vertex y. Let K be their convex hull. Let q be
the unique point of K nearest to p under Euclidean distance.
For every feasible pair,

    L(p,y) − L(q,y) = ||p−q||² + 2(q−p)·(y−q) ≥ ||p−q||².

Here L is the sum of the two Brier losses. The inequality follows
from the directional derivative of distance to p at q toward y.
For any competing output r, average its improvement over a
distribution on feasible pairs whose mean is q. This average
is ||p−q||²−||r−q||². Consequently no output can guarantee
more, and equality of the guaranteed improvement forces r=q.
Equality in the first display holds for every vertex having
positive mass in any representation of q. This also proves that
the sharp guaranteed improvement is zero exactly when p is in K.

The common dense forecast is in K. Assign independent categorical
values to every distinct key using the common period table, sharing
the same value on both sides at any repeated key. Its two marginals
are exactly the two product forecasts. Distinct tables need not
be consistent with any such joint law. For example if both lists
consist of the same single key and neither has an exception, K is
the diagonal simplex and q is the average repeated twice.

For either receiver separately all labels allowed by its own
exception remain feasible because the other receiver has supplied
no outcome. Each original forecast has support on that individual
set. Its own distribution, extended by any compatible second label,
implies that a nontrivial change lowers its gain in expectation by
the squared magnitude of that change. Thus any nontrivial operation
that improves the pair's guaranteed sum must have a possible
individual loser. A sum guarantee cannot authorize a unilateral
charge or establish voluntary participation.

## Verification and scheduling

First test membership by transportation. For any subset of left
labels their total mass cannot exceed the mass on the union of
compatible right labels. These inequalities suffice by the
max-flow min-cut theorem applied to a source with left capacities,
unbounded compatible arcs and right sink capacities. A finite cut
keeping a subset on the left must also keep its neighbors there.
With unit total on both sides the inequalities give cut capacity
at least one. Rational capacities suffice.

For inconsistency enumerate affinely independent vertex subsets of
size at most five. The sums of coordinates in the two blocks are
fixed, so the affine dimension is at most four. A minimal support
representation has independent differences, since an affine
dependence would allow moving the weights until one vanishes.
The projection lies in the relative interior of such a simplex.
The normal equations for that affine space recover q. Check
nonnegative barycentric coefficients and the support inequality
against every feasible vertex, all in exact arithmetic.

For any order chosen without outcomes, applying a succession of
pair operations telescopes total loss. Hence the sum of their
certificates holds even for repeated participation. This sum need
not be sharp for the entire batch. No vertex optimizer for the full
joint problem is claimed. Greedy disjoint matching uses descending
initial gain with canonical index ties. Canonical sequential edges
follow ascending pairs of request indices. Both are evaluated on
identical starting predictions. No status calls are made while
forming a batch. A prior ready-set agreement, immutable clock,
and point-to-point channels to a separate coordinator are assumed.
Queues and synchronizing arrival times are not free in deployment.
The reported byte accounting covers only the stated application
records. Topology and destination identities are prearranged.
