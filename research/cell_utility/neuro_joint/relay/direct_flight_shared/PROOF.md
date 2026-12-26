# Joint allocation with one remaining action

For each endpoint i and date d, initialize an empty set of spent
tokens. An empty primary with nonzero support offers token type E.
A feasible transfer with nonzero support offers token type P. The
predicate and primary result are fixed before any additional
response. For a shared budget both map to token 0. For a doubled
budget E and P use two different tokens. A preallocated rule permits
exactly one type on each cell-day, fixed by the parity of i+d.
Spending precedes the observation and no rule returns a token on a
failed attempt. Thus single-right arms can never pay for more than
96 extra actions, and two-right arms never exceed 192.

If E succeeds, its new answer is the only valid one. Its hit
increment is exactly one. If P succeeds with a strict drop in price,
the new answer is cheapest and the original was not. Otherwise
retain the original, including ties. For two paths, use a common
query index and let e and f be the differences of immediate E and P
success counts. If d is the change in the sum of initial answer
hits, b the difference in transmitted bytes, c the extra query
difference and r the change in delayed batches, the net gain is

    e + f + d − pc − wb − tr.

A change in subsequent decisions induced by merging paid evidence
or using up the daily right is not an immediate gain. The measured
term d can have either sign. The simulator counts inventory sweeps
separately. If one sweep is charged s in addition to the call price,
subtract s times the difference in sweeps. No implied conversion to
currency or remote time is made.

A daily replay can be reused with identical starting support and
fixed event order if the other controller would issue exactly the
same purchases and merge choices on all its eligible events.
Induct on rounds. Given the same preceding updates, each primary
decision, its response and eligibility are the same. With identical
purchases the new responses are the same. The state update and
communication then coincide. A controller with different internal
rights can therefore reuse a trace only after replaying its own
token decisions. The cache contains no counterfactual prices.
No right, per-day suppression record or decision carries forward
across days apart from the public support state.

Equal query caps do not imply equal actual prices. All comparisons
use the full observed expense in each world. Repricing a frozen
policy is exact because all eligibility tests are price independent
in the billing currency. Date omission removes booked differences
only, holding future support fixed. Order permutations do not
supply independent replications.
