# Exact retrospective bounds for finite routing tables

The first bit uses the healthy common eight-round schedule.
Each receiver receives a contiguous prefix of requests starting
at round one and has no gaps before its last task. A receiver
with at least eight earlier requests has therefore had at least
one opportunity for the scheduled exchange. A dropped delivery
or a task gap would require a different bit. The norm comparison
uses the already delivered forecasts. Every loss comparison
uses only earlier outcomes actually bought by the receiver.
The control that rotates labels is a counterfactual
transformation of those same outcomes. Nothing depends on the
current unknown label or a remote receiver's feedback.

The current archive is immutable. Changing the endpoint used
for advice never changes the next case, paid observations,
forecast computation, or context. This is essential. An
interactive simulator with action-dependent outcomes would
require recomputing the path for each policy.

Let L[s,c,i] be the total integer loss in scenario s and
context c for endpoint i. A 16-bit word z encodes the policy
j(c) = (z >> (2c)) & 3. The scenario loss is the sum over
contexts of L[s,c,j(c)]. Every deterministic policy of this
form has a unique encoding, including its choices at unvisited
contexts. Counts of word ties therefore need not be counts
of distinct realized behaviors.

The integer loss denominator is Q² = 2^36. The least common
multiple with 100000 is U = 3125 Q². Multiplying each integer
loss by 3125 expresses it in units of 1/U. The byte price
is exactly U/100000 or zero. A scenario has at most 688 tasks
and each integer Brier loss is at most 2Q². The candidate
cost term has magnitude below 2^59. The verifier bounds the
comparator allowance after byte differences by 2^60 before
forming any signed vector. The final subtraction fits int64.
Enumeration compares the smallest margin over scenarios against
zero for each word. The maximum is exact, with smaller word
chosen on ties. In a single scenario picking the least-loss
endpoint in each context gives the same answer as maximizing
over all words. This provides a separate cross-check.

The matched singleton is charged the entire joint protocol and
table, so that the price difference cancels. The individually
priced singleton instead pays only for its prior and required
increments. The application protocol already broadcasts joint
totals from node 5 in seven downward transfers. A root that
knows the table can append two bytes to each transfer. The
serial order and existing confirmations suffice to propagate
a complete word. The verifier checks the route, packing and
received word. This requires a public feature family and the
earlier healthy reliable schedule. It excludes any expense of
discovering the table at the root. In particular the hindsight
calculation uses all archived outcomes. It cannot be executed
for future requests at this price without a separate method
to select the table in advance.
