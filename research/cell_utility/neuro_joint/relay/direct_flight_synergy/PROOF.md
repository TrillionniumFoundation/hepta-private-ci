# The right is a monotone two-leg coverage game

Fix one direct primary, prior date-specific records, its buyer i,
route, required capacity and reference fare p. Let T(S) indicate
a feasible cheaper two-leg connection from the buyer's current
record together with the most recent public-boundary observations
of peers in S. A peer supplying a leg remains the owner of that
observation even if the same leg also appears elsewhere.

A direct witness uses one inbound and one outbound leg from a
common intermediate airport. Each leg can be assigned to one of
its providers. Keeping the buyer, removing every peer except the
providers leaves this specific witness. Thus every winning coalition
contains a winning set of size at most two. Monotonicity now gives

    T(S) = max over minimal winning R of [R is contained in S].

An empty R signifies a local solution. For positive incremental
value there is no empty R. One peer can supply both legs or one
leg complementary to the buyer. Two distinct peers can both be
necessary. There can be many minimal sets for the same opportunity.
Only one may receive the single award. The number of completions
is not a count of sales.

## Exact shares

For each peer j and each S excluding i and j, multiply the binary
marginal T(S plus j)−T(S) by |S|!(6−|S|)!. This counts exactly
the permutations in which S precedes j. For each permutation the
sum of marginals telescopes to T(all)−T(empty). The seven numerators
therefore sum to 5040 on a nonlocal opportunity and zero on a
local one. Recomputing every coalition from actual leg unions checks
the minimal sets independently. These are conditional shares of
one successful eligibility, without a claim to simultaneous payment
of multiple independent counterfactual contributions.

## Exact message projection

For the named route and profile retain only legs with sufficient
capacity. A first leg must start at the origin and a second leg
must end at the destination. Neither needs to loop back. A single
leg priced at or above the reference can be discarded because all
prices are nonnegative. Project each surviving leg to side, transfer
airport, arrival time for an incoming leg or departure time for an
outgoing leg, and party price. At a fixed airport and side a first
leg arriving earlier and no dearer can replace a later one. For
second legs a later departure and no greater price dominate. A
per-sender frontier thus preserves the existence of a strict
improvement and its minimum cost, including any tie, once combined
with an arbitrary set of other replies. The 2700-second minimum
layover includes equality. A day change discards all old legs.
The conclusion depends on fixed inventory and a two-leg search.

## Costs and access

The buyer contacts a fixed directed prefix of peers on an existing
star or a pre-arranged additional pair link. A link not already in
the star is charged 172 bytes for two 47-byte headers and two
39-byte receipts. Each request costs 8 bytes, its response costs
4+10n, its receipt costs 2. Each of n records contains one byte
each for side and airport plus two unsigned four-byte integers.
Every contacted link is charged, including empty or redundant
responses. Each successful supplier grant uses a 13-byte exchange
and a five-byte result pair. Headers, replies and acknowledgments
are application messages. Initial control and shutdown are charged
once per provisioned new link in a deployment. All links are
trusted and time is agreed. A peer's response uses no new data
from the current synchronization interval. The post hoc diagnostic
assumes foreknowledge of exactly which minimal set to contact
for each applicable order. It cannot be implemented at that cost
by a causal buyer merely by knowing that a set of size two exists.
