# Service, marginal utility and growing the supplier roster

Participating in auxiliary supply does not change the fixed primary
support schedule, tool observations, identities or buyer rights.
Let S be the active subset. Let E(S) be the set of fulfilled external
events, B(S) the incremental price and control bytes and W(S) extra
writes on the seven enrolled links. All must be recomputed from day
one, including unsuccessful directed attempts. The measured games
are the count |E(S)| and

    v_c(S) = 1000 |E(S)| - B(S) - c W(S),   c in {0,8,32}.

Occurrences across subsets are not jointly payable. The unit reward
and charges are the earlier simulation assumptions. No bargaining or
incentive compatibility is established.

## Complete bids

The per-slot active price is the minimum over the earlier gated
complete offers of active cells. Filtering a bid that fails to
strictly improve the public minimum cannot change that minimum.
A buyer whose local inventory is already cheaper does not request.
Otherwise a qualifying earlier local quote cannot be the buyer's
own since local legs only accumulate on that date. With the original
tape's unique eligible event per buyer-day, E(S) is therefore the
union of the singleton fulfillment sets. This proves monotonicity
and diminishing marginal hit counts for gate. It does not extend to
traffic, owner-dependent control costs or net utility.

## Partial completion

Two participants can each lack a sufficient local route. One has
a historically screened first leg and a direct upper price, the
other has the matching second leg. With neither the root's own
private complement nor a third provider, each singleton yields zero
purchases. When both join, the first participant's unanswered quote
can reach the second, whose subsequent answer enables a sale. This
is a positive second difference. Conversely two independently
sufficient suppliers are substitutes and give a negative second
difference. A finite top-two selection and strict improvement
filters can change future publications or attempts. One cannot
evaluate this game by unioning the final receipts of singleton runs.
The program enumerates every intermediate state trajectory rather
than assuming that adding suppliers helps.

## All orderings

For provider i and predecessor set S of size k excluding i, precisely
k! (7-k)! of the 8! permutations have exactly S before i. The sum
over these weights times v(S+i)-v(S), divided by 40320, is its
uniform permutation marginal (Shapley value). Summing over i gives
v(all)-v(empty) by telescoping on each ordering. We check equality
in integers before division. The total is independent of award
masks. In particular a provider can incur more publication cost than
its contributions are worth in this game.

For each of the 1024 directed addition edges we count the sign of
the first difference. Each of 28 unordered pairs has 64 predecessor
sets outside the pair. The 1792 squares test the sign of

    v(S+i+j) - v(S+i) - v(S+j) + v(S).

To count orderings with any temporary decline, initialize one path
at the empty set. Process masks in increasing integer order. Every
successor is greater, so propagating only on nondecreasing edges
counts each order with no decline exactly once. Subtract the final
count from 40320. A separate test compares against literal
enumeration of all permutations on a game containing both signs.

## Robust coverage

A roster protects the full-roster events if it covers those same
event identities and still covers them after every single active
member is separately removed. Enumerate the smallest such roster,
with the least mask breaking ties, or return -1. Also give the least
k such that every subset of size at least k reproduces all full-set
events. A target with zero events is vacuous and must be reported
separately. The unrestricted union can contain events absent at full
participation, so count distinct possible events and the largest
simultaneous count as separate quantities. All such searches are
offline, with no implication that the broker can identify the best
subset in advance.
