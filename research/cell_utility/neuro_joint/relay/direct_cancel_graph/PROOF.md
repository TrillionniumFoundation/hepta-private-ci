# What is learned by selecting one incoming neighbor?

Each of eight logical Cells has a disjoint account set assigned by
the same owner function as direct_cancel_match, and one of three
training conditions. The full condition allows every status event.
The other two conditions remove a whole hash partition of flight
numbers. Account assignment and flight partition are distinct.
The simulator is static. The collector reads one common training
archive and applies the filters before table or validation use. A
deployed predictor uses only the date of each listed leg and three
policy flags after reading its own reservation.

## Pilot and refit

First split the original training accounts into pilot and validation
by a separate account hash. For each receiver only its own validation
tasks enter incoming donor choice. Under flight restrictions require
all legs of a validation task to be on the training side. On the pilot
side a sender keeps every allowed key even from a mixed reservation,
once per sender. The final table refits on the same filter over all
training accounts, after the donor indices have been chosen.
Repeated public keys across accounts can overlap validation and pilot.
Count that overlap. It can distort validation despite separated accounts.

Each table stores three status counts (departed, normal, cancelled)
in each period (before, same day, after the policy clock). For a
receiver with donor set S use its own counts plus each donor's counts,
then one pseudocount per status. With combined counts d,n,c and
Z=d+n+c+3, the leg forecast is ((d+1)/Z,(n+1)/Z,(c+1)/Z).
The no-query task forecast uses direct_cancel_cells.evaluate.
This task assumes independent leg forecasts. The arithmetic identities
do not imply independence in the simulator.

Repeated observations of an identical key within a sender contribute
only once. Across senders the key can occur more than once. Write
a_j for its number of contributing senders, including the receiver.
Then the aggregated count of category z equals

    sum_j a_j 1[category(j)=z]

over distinct keys. The centralized deduplicated reference replaces
all positive a_j by one. Even identical multiplicity for each key can
change predictions because the smoothing prior is fixed. Computing
that reference requires information absent from the count transfer.
For example, two sites can each have one departed record in a period.
Their transmitted tables are identical whether the keys agree or differ,
but the deduplicated count can be one or two.

## Learning family and controls

For receiver i offset j denotes donor (i−j) modulo eight. Offset 0
uses only self. Score each candidate on the same pilot validation
tasks. Select one minimizer over offsets 1,...,7 and one over 0,...,7,
breaking ties by the smallest offset. This is exact empirical risk
minimization inside a prechosen family. Validation labels change the
winning edge in a two-label synthetic example. The partition, eligible
donors, number of layers, aggregation rule, dates and training objective
are specified by hand. Empirical selection need not improve deployment.
The fixed ring is offset 1. The largest-count rule compares the entire
pilot sample totals. Dense sums the eight tables once each.

For the randomized baseline choose a uniform single incoming donor
for each receiver, then use its forecast on every task of that receiver.
The matched baseline uses this random choice only at receivers activated
by the optional learner, staying local elsewhere. Report exact expected
per-task loss and hit counts before the random donor draw. We do not
average forecasts, which by convexity could reduce squared loss.
User comparisons evaluate expected losses, not expected signs of
individual draws. The matched arm inherits the screening cost of
learning which receivers to activate.

The lowest retrospective test loss over single donors, selected for
each receiver after outcomes, lower-bounds the loss of any one fixed
incoming edge for that receiver, including randomized mixtures. It
does not bound other estimators, dense networks or per-task gates.
If two flight panels are pooled, treat their receivers separately
but aggregate user-macro scores only once per account. Calculate
summaries from exact fractions before rounding.

## Cost model

Each remote table request on established point-to-point connections
uses a 4-byte epoch, a response carrying the same epoch plus 34 bytes
of fixed-size counts, and a 4-byte acknowledgement. Parse and verify
all three pieces in memory. No real network, transport, failure,
privacy or payment implementation is inferred. The offline experiment
exchanges all 56 directed pilot and all 56 final tables in each
training condition to reconstruct alternatives. This is 5,152 bytes
per condition. Deployed resource estimates use the same frame sizes
on the edges each policy would actually need. Largest-count uses
the same screening contract here, though a total alone would be cheaper.
No acquisition cost for the privileged central reference is assumed
or priced as a zero-byte deployable strategy.

If one fixed selected topology is used for R statistically identical
refits without rescreening, costs are P + R B for pilot P and refit
B. For a hypothetical repeated total task gain G per refit versus
a fixed no-pilot alternative using A bytes, ignoring compute, a
positive net improvement at byte rate b requires

    R (G − b(B−A)) > bP.

If the left coefficient is nonpositive, repetition cannot rescue it.
For a positive coefficient the smallest integer R is one plus the
floor of the right-hand side divided by that coefficient. When
the same pilot is required by both arms, subtract the pilot costs.
These reuse calculations condition on unchanged gains. Repeating
the fixture cannot validate an assumption of constant future gains.
