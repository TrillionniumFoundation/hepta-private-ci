# Paying for a route to recover

All results are conditional on the [registered deployment model](PLAN.md).
A candidate is a deployment with a double quote and a later
singleton. A fair successful response to the double opens the
gate, independently for every candidate. An open gate makes
a singleton opportunity eligible. Only purchased singleton
responses update a controller. Its realized gross amount is
unavailable to that controller. The ordinary double charge and
opening fee are common. The 30-unit service budget covers both
11-unit purchases even before the first saving is released.

The law-aware comparator never buys eligible singletons under
independence, since a 12 to 15 unit saving with success probability
one half has negative net at 11. It buys every eligible singleton
under within-deployment persistence, with conditional success
one. Regret counts expected loss relative to this comparator.
One independent purchase costs between 3.5 and 5 in expectation.
One missed persistent success costs between 1 and 4.
The comparator does not know future gate bits.

## Eligibility is the clock

A failed purchase can leave the inherited count rule or one-bit
latch permanently closed. Immediately following a first failure,
keep the double outcomes identical in two worlds. One remains
independent and the other switches to persistence. While the
policy buys no singleton, the observations in the two worlds
are identical, even though every eligible future singleton would
succeed in the latter. Repeating a previously received failure
adds no diagnostic information. The same argument applies for
any duration of a planned pause. There is no physical-time or
deployment-count deadline, since any finite run of failed gates
has positive probability. The archive may also have no later
candidate.

If a controller must make a new paid attempt within every d
eligible positions, then after a failure each complete block
of d eligible positions requires a payment. With no further
constraints a regular probe every d-th eligible position exactly
achieves floor(L/d) attempts in L future positions. If the very
first position must be purchased, add the first purchase and
apply the count to L−1. The renewal rule tested here must also
buy immediately after success. It waits the full d−1 skipped
positions after failure. Couple all rules on the same sequence
of answers indexed by purchase number. Induct on purchases:
the first is compulsory, the next gap after success is one, and
the maximum following a failure is d. Therefore this rule makes
the latest possible n-th purchase and minimizes purchase count
on every such coupled history. This gives an expectation lower
bound when the resulting purchase-indexed answers are independently
fair. Weighted losses can depend on order when price varies.

For an independent segment beginning ready with L eligible
positions, let A be purchases, F failures and R the number of
trailing skipped positions still pending. Then

    L = A + (d−1)F − R,   0 <= R <= d−1.

Conditioning on L, each paid answer is fair and the decision to
pay precedes it. E[F]=E[A]/2. Hence expected purchases are in
[2L/(d+1), 2L/(d+1)+2). A switch from persistence starts ready,
and one in the opposite direction misses at most d−1 persistent
opportunities before the first paid success. The same limits
cover both stationary laws. This proves the conservative upper
bound 5(2+2N/(d+1))+4(d−1), with N known deployments, and also
with N replaced by any valid upper bound on L. The finite list
of intervals is an implementation constraint in the experiment.
With unrestricted d growing as the square root of N the analytic
bound scales as the square root of N.

## A lower bound for arbitrary causal policies

Consider K candidate positions in fixed order, with K >= b l.
Choose b disjoint blocks of l candidates. Let a be the expected
number of singleton purchases if the entire horizon remains
independent. Stationary regret is at least 7a/2. Some block has
at most a/b expected purchases. Couple the stationary world with
a world which becomes persistent just before that block. Until
the first paid singleton in that block, every gate and paid
observation can be the same. The probability of any purchase
in the block is thus the same, and at most a/b. This statement
also holds for randomized policies by sharing their random draws.
Assume the mandatory double policy, no unpaid feedback and no
other side channel about the change.

The expected number of eligible opportunities in the block is
l/2. Its total purchases in the persistent world are at most
l times the indicator that a first purchase occurred. Missed
successes alone therefore cost at least l/2−la/b. Worst regret
over the stationary and the chosen single-change world is at
least the maximum of 7a/2 and l/2−la/b. Minimizing over a gives

    7 b l / (14 b + 4 l).

The implementation maximizes this bound over integer b and
l=floor(K/b), using monotonicity in l. Setting both equal to
floor(sqrt(K)) already gives 7 floor(sqrt(K))/18, and therefore
at least floor(sqrt(K))/4. The candidate-based lower bound and
the deployment-based upper bound imply the same asymptotic order
if K is a positive fixed fraction of N and unrestricted intervals
are allowed. These claims require neither the candidate clock
nor advance knowledge of the change at the experimental controller.

## Exact numerical checks

The state recursion allocates half its mass to a closed gate.
At an open gate it either skips without seeing a response or
pays before updating. If w eligible slots remain to skip at a
switch to persistence, the probability of first recovery at
candidate j (one-based) is binomial(j−1,w)/2^j. A frozen state
has zero such mass. A suffix of k candidates has probability
2^(−k) of no eligibility at all. The remaining non-recovery
mass had at least one open gate. Conditional delays are computed
only from recovered paths. The uniform boundary summary averages
over interior deployment cuts only, then conditions on recovery.
The no-change endpoints remain in the worst regret comparison.

For d finite, the d states record eligible skips still required.
Distinct counters have different next purchase times under all
open gates, so an autonomous receiver must distinguish all d
in an unrestricted history. All tested periods fit alongside
the spending bit inside the [ordinary appendix](../direct_flight_margin/README.md).
The simulation verifies the serialized index and echo for every
level and counter. No extra writes or extra application bytes
are assumed. Switching to a different policy, table distribution,
lost common stages or other telemetry may cost more. The inherited
count control uses continuing endpoints. Its autonomous handoff
cost is reported separately in the previous study.
