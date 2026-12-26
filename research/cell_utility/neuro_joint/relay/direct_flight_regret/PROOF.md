# A certificate for the route lottery

## Information and ambiguity

Each slot is either a single price or a pair on the released
rows. R is two. One policy may use the visible times and another
drops them. Both use the ordered length history and only the
previously purchased statuses. Encode a symbol as

    6 t + 2 u + b

with t the current barrier or zero if time is hidden, b indicating
a pair and u=0 for no previous attempt, 1 for failure and 2 for
success. This symbol and the prefix determine both price lengths,
the observable history, and the available action set. Times do
not reveal future opportunities. Bits of a declined opportunity
are scored only by the retrospective evaluator.

Consider four finite distributions of status sequences, each
with identical one-window marginal 1/2. Use independent fair
status, all-up or all-down, a fixed mixture of five rates,
and a fixed sign determining whether a gross amount at or above
the threshold succeeds or fails. Each deployment is weighted
equally within each law. The law is not observable.

## Exact primal and dual

For a deterministic policy a write g(a) for the vector of
expected gains over the four laws. Let o be the vector of
componentwise optimal values. The matrix columns are o−g(a).
For a probability vector q over columns the worst regret is
the maximum component of their average. A probability vector
p over laws gives a lower bound by taking the minimum p-weighted
regret of any column. Independent public random choices made
later in the decision tree can be sampled before deployment
as one deterministic contingent policy. The finite tree has
perfect recall, and the selected law cannot respond to the
realized private draw. Thus a mixture covers online randomized
policies with these observations.

For a finite candidate set solve a square supported subgame in
exact fractions. Accept only if q is nonnegative, sums to one,
its largest regret is v and every restricted column has expected
regret at least v under p. These inequalities alone establish
equality for the restricted set. Given p, maximizing weighted
gain over all policies is the same finite-horizon information
partition recursion as in the [known-law proof](../direct_flight_belief/PROOF.md).
The continuation is split only after a purchased status. Compare
inner products after clearing positive denominators, with ties
declined. Keep each chosen policy's full gain vector, including
branches having zero weight in the current objective.

If this new policy has weighted regret less than v, append it
and resolve. Its gain vector must be new. There are finitely
many tables. If the weighted regret equals v, the lower bound
applies to all columns, while q certifies the matching upper
bound. Failure to find a candidate saddle aborts without a
claim. Output the nonzero probabilities, concrete routes,
expected gains, prior and regret. The lower and upper bounds
hold for this finite fitting population and these four laws.
They do not apply to selected-law changes within one deployment,
held placements or setup fees.

## Synchronization

A positive decision stores just its prefix. The absence of a
positive prefix means decline. A receiver verifies strict time
ordering, profile, canonical order, unique paths, and that
every prior status is present exactly after a positive decision.
For t<=143 all symbols fit ten bits. A timed symbol takes two
bytes, or one without t. The high two bits of the first symbol
encode the path length minus one. Each frame has a two-byte
monotone setup sequence, two-byte body size, one profile byte
and all positive paths concatenated. The reply echoes the
sequence in two bytes. No sequence wrap within a session.
A stale setup or missing echo aborts. A trusted ordered control
exchange and its session are prerequisites. There is no claim
about interrupted-session recovery or delivery under faults.

For a prearranged bank of n>1 candidates, draw one candidate
with the specified rational probabilities. Unbiased draws can
use rejection from a uniform integer source before any routing
outcome. Send its index in one byte on an existing setup and
echo it once on an existing reply. One deterministic policy
needs no index exchange. Dedicated messages add sixteen units
for two writes. Sending only the selected route to a fresh
receiver does not also require the index. Caching the entire
bank pays every table transfer once plus any later index
exchange. Predetermined table order, profile, identity and
endpoint roles are session context. The fit, user assignment
and distribution of a new calendar remain external costs.

The `sync` vector records notice, the alternative total price for
dedicated writes, expected selected-route transfer, all-bank
transfer, candidate count and positive prefix count. It is per
setup in fit and old and summed over the sixteen independent
refits in held. Each gain vector is a sum over deployments.
Only fit needs the per-deployment notice or fresh cost multiplied
by sixteen. A cached bank can amortize only if it is the same
bank. Dynamic changes of placement are not assumed to exchange
new policy tables for free. Negative realized net attempts enter
`negative`. Positive retrospective opportunities lost by declining
are `missed` and `missed_positive_gain`.
