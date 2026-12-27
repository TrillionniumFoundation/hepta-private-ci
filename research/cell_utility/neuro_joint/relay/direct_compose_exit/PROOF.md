# Exact forcing and the cost of ordering

Let the desired output be one of the three already frozen teacher
indices. Interrogate one sender at a time. Its entire simulated episode
must be activated before observing write count, changed rows and the
two error flags. State policies additionally learn exact equality
among the activated candidates. The selection policy receives no
identifiers, future labels or hidden state content. The dispatch
order may use the first sender's metadata but may not distinguish
otherwise identical first observations. The code materializes prior
archive features to audit counterfactual orders. The decision function
itself receives only an activated-prefix provider. No real credentials,
user activity or business system are involved.

For the frozen policies it suffices to consider 65 abstract metadata
profiles. Zero writes have the sole all-zero profile. Positive counts
have representatives 1, 2, 3 and 4, preserving both saturation at 3
and parity. Row count buckets are 0, 1, 2 and at least 3, with four
error-flag combinations. This intentionally admits some physically
impossible responses. Any real unseen metadata maps to a representative.
A completion's equivalence relation is one of the five partitions of
three slots. Equal states imply identical row counts, all empty states
agree, and previously observed pairs retain their known relation.
For saturated buckets an unseen state can be assigned the row count
of a known equal state, or a fresh positive-row state. This describes
the chosen abstract model exactly. In the actual simulator this
relaxation can delay an exit. Scores use exact integer multiples of
the previously frozen rational readouts, preserving the order and
the declared prior tie break.

Stop only if every compatible completion outputs the same activated
index. A unique but unactivated winner still requires a call to obtain
its trajectory. Any differing output is an explicit counterexample
to stopping at that prefix. For example, given two unequal positive
states of equal size, the third sender can agree with either and
change the majority. Equal observed states force their state class to
have a majority. If the third sender has higher priority than both
observed senders and also agrees, it wins the three-way tie,
so equality of the first pair alone is insufficient. The exhaustive
completion check includes this possibility. Independent tests compare
the compressed enumeration with concrete states on a small alphabet.

Given a fixed order, stopping at the first forced prefix minimizes
activated calls under this abstract model. Each strictly earlier
prefix has either a divergent completion or an absent winner. Let
c_g(i,j) be the earliest forcing cost on cohort member g for first
sender i and second j. Three senders leave no order choice after
the second. Three offline limits in nondecreasing order are

* Sum over g of min over i,j of c_g(i,j). This is a per-instance
  certificate and can choose a different first sender for every g.
* Minimum over i of the cohort size plus, for every nonterminal
  first metadata class m, min over j of the sum over g in that
  class of (c_g(i,j)−1). Since one second choice applies to all
  members of the same class, summing class minima is both necessary
  and achieved by storing those choices in a table.
* Minimum over i,j of the sum over g of c_g(i,j). This is the best
  common fixed order in hindsight.

These optimize calls for zero disagreement over all abstract
completions given the stated observations. They need not bound
algorithms exploiting narrower physical invariants, side channels,
additional first-sender information, decision errors or a different
task distribution. Fit the second and third forms on the training
cohort alone. On unfamiliar metadata choose the first remaining
candidate in training-prior order. The conceptual table stores one
byte for first sender and four bytes per entry, three for the key
and one for the next sender. This excludes indexing, generic model
code and installation. The emitted JSON is a human-auditable
representation, not this binary footprint.

Communication is a trusted in-memory framing account with no timed
or physical network claim. Each activation sends a one-byte dispatch,
gets three metadata bytes and receives a final decision byte.
For positive equal row counts fetch each involved delta only once
with a one-byte request, four-byte length and canonical payload.
Empty states and mismatched row counts need no query. A 32-byte
digest proxy omits the length and is checked against exact partition
membership wherever requested. The eager control asks all three
sources using the same framing. Headers assume shared episode order
and slot identity. A preinstalled one-call leader can omit all
coordination. With success difference D, extra activations A and
exact bytes B, additional costs p per call and r per byte require
Ap+Br < D to beat that leader before unpriced processing expenses.
A zero A gives no call-only threshold. For a nonpositive D no
nonnegative price can produce a strictly positive net advantage.
