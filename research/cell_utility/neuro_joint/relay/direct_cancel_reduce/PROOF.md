# Equal forecasts, unequal communication and effective sample size

## Exact summation

At each of eight logical parties the local model is a 3 by 3 table
of nonnegative counts. Restrict to inputs with each aggregate entry
fitting an unsigned 16-bit integer. In the predecessor all-to-all
method every receiver adds the eight tables, including its own once.
For a rooted binary tree, an upward message contains the sum over
one subtree. Induction from the leaves proves that each subtree
count is disjoint in sender identities. The root sees the exact
sender sum, which can be forwarded unchanged to every other party.
No sender is omitted or counted twice. Public observation keys may
nevertheless be present at different senders. A count aggregate
cannot deduplicate those. We verify every sender sum against the
direct arithmetic total at each receiver and rotate every possible
root. All tests use one in-memory simulation.

For an input-independent unicast schedule, with one data recipient
per delivery, first identify the earliest party able to determine
the exact sum on all inputs. Its causal past must contain a path
from each other input since changing any such input alone can
change the sum. This requires at least n−1 prior deliveries,
including the delivery completing the sum. At that point the
remaining n−1 parties have not all received enough information.
More precisely, in any fixed causal ordering, choose the earliest
time that one party's causal past first includes all parties.
At most one gains that property per delivery. There must be at
least n−1 additional deliveries to the remaining parties.
This gives 2(n−1), attained by reduction and broadcast. This
counts data deliveries in a logical linearization. It does not
bound compressed bits, bidirectional simultaneous exchanges,
multicast or timing channels. Controls in the simulator contain
only predetermined epoch numbers and carry no other information.

At n=8 this is 14 table transfers, 42 frames, 644 application bytes,
compared with 56 transfers and 2,576 bytes. The binary tree has
height three. With unlimited concurrency of independent edges,
a level-by-level implementation has three upward and three
downward steps per phase. The program serializes these steps for
accounting. The busiest internal party participates in six
transfers, i.e. 276 incident bytes. Summing sent and received bytes
across endpoints counts each application byte twice. Repeating
all eight root placements makes each party's incident traffic
identical. Actual scheduling, latency, discovery and fault recovery
are outside the arithmetic equivalence.

## Test the mechanism of benefit

For a period let a be local counts and b the all-party totals.
The raw signal at strength w>=0 is r=a+w(b−a). The normalized
ablation instead uses r times sum(a)/sum(r) when sum(a)>0, else
zero. Thus at w=0 both equal the local table. At w=1 the raw signal
equals dense aggregation, while normalization matches its class
proportions wherever local counts exist. When local mass is zero
the normalized rule intentionally discards remote information.
In particular that case changes more than confidence.

Applying one pseudocount per class to a count vector v of positive
mass t gives the convex combination

    [t/(t+3)] (v/t) + [3/(t+3)] (1/3,1/3,1/3).

The full effect of increasing mass while holding proportions fixed
is to reduce shrinkage toward the uniform prior. Multiplying local
counts by eight can therefore change predictions without any
communication or added information. A phase with proportional
receiver counts verifies this distinction exactly. For each leg
we use the preceding three probabilities and the identical
direct_cancel_cells task composition. Status estimates need not
be independent in reality.

Each receiver minimizes its own pilot validation loss separately
over six fixed weights for each style. The pilot aggregate is
computed once and reused for all candidates, then a second aggregate
uses the refitted inputs. A fixed raw or normalized nonzero weight
needs only the final aggregate. Weight zero or eight times the
local table needs neither. A learned zero on one receiver does not
avoid its cost of contributing to other receivers. The measured
experiment retains both reductions for both tuners together.
A hindsight optimum picks one strength after seeing the held labels,
so it bounds fixed-strength choices per receiver under that style
and cannot be deployed as a validation policy. The tree and families
are predetermined. Only the scalar strength is estimated here.

For any comparison with one-time pilot byte difference P and
per-refit byte difference B, let G be loss reduction summed over
the original evaluation tasks. Assuming the same effect repeats
for R refits, net value at byte rate b is R(G−bB)−bP before other
costs. Zero G cannot cover positive extra communication. The
arithmetic does not infer reuse or a monetary transfer.
