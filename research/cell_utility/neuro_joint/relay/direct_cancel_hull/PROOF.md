# Whole-batch upper witnesses from the key incidence graph

Fix the list and exception bit of every request. The initial forecast
vector p is public to the hypothetical coordinator. Every assignment
of N (ordinary), C (cancelled) or D (departed) to distinct keys is
allowed, and occurrences of a key must agree. No other restrictions,
including ones deduced from training membership or calendars, are
imposed. This models a robust requirement at a frozen public prior.
It does not condition the hidden assignment law on having generated
these exact training tables.

## The two certificates

The prior disjoint pair corrections have squared-distance guarantees
adding to G. Each feasible global outcome restricts to a feasible pair
on every selected edge. Thus the total improvement is at least G.
Disjointness also makes the squared distance from p to the joint
corrected vector q exactly G.

If a probability law on whole assignments has marginal outcome
distributions q, an arbitrary other prediction vector r has expected
improvement under this law

    ||p−q||² − ||r−q||².

Its minimum improvement over assignments is at most that expectation.
The same upper holds after averaging any private randomness independent
of the law. The coordinator seeing all requests can output q, so G
is sharp whenever such a law is found. Even an online sequence using
no observed outcomes cannot improve this upper. The lower may need
to know future arrivals and need not be available online.

Unconnected key components factor. If no law for q is certified in
a component, substituting the old dense product-model marginals d
still gives an upper ||p−d||² there. A joint law realizes d by
independent status draws for all distinct keys with the common
period probabilities. A failed search for q is not a proof that
q is infeasible. All distances and comparisons precede rounding.

## Reducing the hidden assignments

Collapse all keys occurring in exactly the same set of requests to
one atom. Their maximum in order D > C > N is sufficient, and each
of the three maxima is attainable. An atom used in only one request
is private to that request. All others are shared. A request with no
private atom is constrained entirely by the shared assignment.
As a first witness search, set shared atoms not touching any such
request to N. This restriction can prevent an otherwise valid witness,
so a failure falls back to all shared atoms if within the limit.
If every request has a private atom, setting every shared atom to N
already leaves each request its whole individual outcome support.

For a shared assignment s let T_i(s) be the set of possible outcomes
at request i using its private atom, or its singleton known answer in
the absence of a private atom. For probabilities w_s and candidate
target q, the exact criterion is, for every i and every label subset U,

    q_i(U) ≤ sum of w_s over s for which T_i(s) intersects U.

Necessity follows by inclusion. Sufficiency follows by routing mass
from the labels with supplies q_i to compatible worlds with capacities
w_s. The displayed inequalities are exactly all finite cut conditions
in this bipartite transport problem. Condition each such transport on
its shared world. Draw each request's private atom independently to
realize its transported outcome. This gives a joint law. No product
assumption on shared atoms is required.

World columns with identical attainable sets are interchangeable.
Collapse repeated coverage rows to the largest required mass and
solve the inequalities by rational phase-one simplex, allowing
subprobabilities with total at most one. Any leftover mass can be
added to a world since every constraint is a lower bound. The solver
uses a pivot and size limit. Every proposed law is normalized and
checked against all original inequalities, including discarded rows.
Only the exact check is used for a tight upper claim.

## Why pairwise consistency does not suffice

Consider two keys and three lists consisting of the first key,
the second key and their union, all without exceptions. Assign
each singleton a 1/5 departure probability and otherwise ordinary,
while the union departs surely. Every pair admits a compatible law.
But under any common law the union departure probability is at most
2/5. Thus all pair corrections can be zero even if some larger
correction is guaranteed. The global upper witness rules out that
possibility only where it actually passes.
