# Fixed versus assignment-dependent outages

## Exact mixed value

The game has seven columns, one for each possible failed uplink.
Let G[a,j] be the savings for tree a and outage j. For the coupled
unseen-panel bound an action is a pair of trees and G is the sum
of both savings under the same outage. The payer chooses p without
knowing the outage. If the outage is fixed before the draw, the
guaranteed expectation is

    v = max_p min_j sum_a p[a] G[a,j].

For any pair p,q of distributions on the actions and on the seven
columns, respectively,

    min_j E_p G <= v <= max_a E_q G.

The lower bound follows from feasibility. On the upper side, the
minimum cannot exceed the average against q, and that average is
at most the best pure action against q. Equal bounds certify the
global optimum without trusting the optimizer or requiring an
asymptotic convergence argument.

## Solver and verifier

Shift by M larger than every payoff and put C = M − G > 0. Solve
the finite packing problem maximizing sum x under x >= 0 and
sum_a C[a,j] x[a] <= 1 for every j. Normalizing a feasible positive
vector by z=sum x gives a strategy with maximum expected C at
most 1/z. Any strategy can be scaled by the reciprocal of its
maximum expected C. Thus v=M−1/z at optimality.

Start with one action. Solve each restricted problem by exact
simplex with a slack basis, choosing the smallest entering index
of positive reduced gain and smallest-index leaving variable
among minimum ratios. Normalize primal and dual variables by
the same objective, obtaining a strategy on at most seven actions
and a distribution on outages. Add the best violating action
against this distribution and repeat. The implementation has
explicit iteration limits and rejects an unconfirmed result.

For two directions and one common outage distribution the best
response separates exactly. The maximum of the sum over two
independent actions equals the sum of the two maxima. Checking
1,890 rows for each panel suffices even though there are 3,572,100
ordered pairs. A joint mixture can be replaced by its product of
marginals without changing expected sums in any fixed column.
Independent fitted strategies here solve each training panel in
isolation so that a deployment held out by flight number never
chooses its own tree with the other panel's statistics.

## What happens if the outage can see the chosen tree?

A policy that reveals the action before failure obtains at most

    sum_a p[a] min_j G[a,j] <= max_a min_j G[a,j].

The right side is achievable by a deterministic tree. The inequality
can be strict even when the mixed strategy attains its optimal
fixed-failure guarantee. Two rows paying (0,1) and (1,0) suffice.
The same two criteria are evaluated on paired differences, allowing
the same provider to fail in both the lottery and its comparator.

## Precision, tickets and costs

For each non-root receiver Q19 rounding of its mean training sum
costs at most half a unit in the last place, as it does at the root.
All entries of each aggregate training game thus differ from exact
sums by at most 4/2^19. Taking expectations, minima and maxima is
nonexpansive in the maximum norm. The value error is bounded by
4/2^19 and optimizing on the rounded matrix can cost up to twice
that on the unrounded one. A held payoff using committed sums
rounded to trillionths is within 0.5 trillionths per panel. For a
paired difference, double that entry bound.

Map the fitted distribution to 256 tickets by flooring 256 times
the weights, then assigning the unfilled slots to the largest
fractional remainders in codebook order. For any bounded payoff
the expectation changes by at most the payoff range times total
variation. This follows by separating positive and negative mass
differences, each of total mass equal to total variation. The
same bound holds after minimizing over columns.

One local uniform byte selects a ticket per deployment panel.
Only the index travels, so the two-byte assignment costs 98 bytes
including requests and receipts under the original reliable setup.
No shared random generator is necessary. Exact rational draws are
an analytic reference and may require unbounded worst-case random
bits. The ticket implementation charges a byte of local draw input,
not network payload. A choice revealed before a targeted outage
must be evaluated under the second criterion. No incentive, ledger
or failure-independence property is inferred.